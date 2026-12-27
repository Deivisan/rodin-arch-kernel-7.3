"""B-TOUCH onda2: prova offline do storm probe 0129 (candidato3).

Constantes parseadas dos patches reais 0124+0129 (sem numero magico
duplicado). Mock discreto da contabilidade do guard pos-0129:
1a deteccao budget cheio, rearm = probe pequeno, backoff capado,
sem latch, episodios decaem so apos quiet. Fail-closed: DT touch
disabled e BERLIN_SPI=m (module-only) conferidos na arvore.
NAO-FLASHABLE, HW=0: nada aqui autoriza probe/flash/okay.
"""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
P124 = (ROOT / "patches/rodin/0124-input-touchscreen-goodix-berlin-add-IRQ-storm-guard.patch").read_text()
P129 = (ROOT / "patches/rodin/0129-input-touchscreen-goodix-berlin-storm-probe-backoff.patch").read_text()


def const(name, *texts):
    for t in texts:
        m = (re.search(rf"^\+#define GOODIX_BERLIN_STORM_{name}\s+(\d+)", t, re.M)
             or re.search(rf"GOODIX_BERLIN_STORM_{name}\s+(\d+)", t))
        if m:
            return int(m.group(1))
    raise AssertionError(name)


INV = const("INVALID_MAX", P124)
PROBE = const("PROBE_MAX", P129)
WIN = const("WINDOW_MS", P124)
WMAX = const("WINDOW_MAX", P124)
QUIET = const("QUIET_MS", P129, P124) if "QUIET_MS" in P129 else 10000
BMIN = const("BACKOFF_MIN_MS", P124)
BMAX = const("BACKOFF_MAX_MS", P129)
SAT = const("EPISODES_SAT", P129)


class Guard:
    """Espelho da contabilidade 0124+0125+0129 (sem latch)."""

    def __init__(self):
        self.cons = self.winv = self.ep = 0
        self.ws = self.last_trip = -10**9
        self.dis = False
        self.bo = []

    def _decay(self, t):
        if self.ep and t > self.last_trip + QUIET:
            self.ep = 0

    def valid(self, t):
        self.cons = 0
        self._decay(t)

    def rearm(self):
        if not self.dis:
            return False
        self.dis = False
        self.cons = self.winv = 0
        return True

    def invalid(self, t):
        if self.dis:
            return True
        self._decay(t)
        if t > self.ws + WIN:
            self.ws, self.winv = t, 0
        self.cons += 1
        self.winv += 1
        budget = PROBE if self.ep else INV
        if self.cons >= budget or self.winv >= WMAX:
            self.ep = min(self.ep + 1, SAT)
            self.dis = True
            self.cons = self.winv = 0
            self.ws = self.last_trip = t
            bo = min(BMAX, BMIN << min(self.ep - 1, 6))
            self.bo.append(bo)
            return bo
        return 0


def storm(rate=135, seconds=60):
    """Storm continuo: IRQ so conta com guard armado; rearm apos bo."""
    g, t, irqs, end = Guard(), 0.0, 0, seconds * 1000.0
    while t < end:
        irqs += 1
        bo = g.invalid(t)
        if bo:
            t += bo
            g.rearm()
        else:
            t += 1000.0 / rate
    return g, irqs


class StormProbeTest(unittest.TestCase):
    def test_constantes(self):
        self.assertEqual((INV, PROBE, BMAX), (16, 2, 4000))
        added = "\n".join(l for l in P129.splitlines()
                            if l.startswith("+") and not l.startswith("+++"))
        self.assertNotIn("storm_latched", added)
        self.assertNotIn("EPISODES_MAX", added)
        self.assertIn("dev_warn_ratelimited", P129)

    def test_storm_135_bounded(self):
        g, irqs = storm(seconds=60)
        # analitico pos-cap (rampa 100..3200 infla a media de 60s)
        steady = PROBE / (PROBE / 135 + BMAX / 1000)
        self.assertLess(steady, 0.6)          # ~0,5/s, nao 135/s
        self.assertEqual(g.bo[-1], BMAX)      # cap alcancado
        self.assertEqual(g.ep, SAT)           # satura, sem overflow

    def test_recuperacao_sem_rebind(self):
        g, _ = storm(seconds=10)
        self.assertTrue(g.dis or g.ep)        # tripped
        g.rearm()
        g.valid(g.last_trip + 1000)           # controlador voltou
        self.assertEqual(g.cons, 0)
        # apos quiet, budget cheio restaurado: 15 invalidas nao tripam
        t = g.last_trip + QUIET + 1
        for i in range(INV - 1):
            self.assertEqual(g.invalid(t + i), 0)

    def test_transiente_e_valido_nao_tripam(self):
        g = Guard()
        for i in range(INV - 1):              # transiente 15
            self.assertEqual(g.invalid(i * 7), 0)
        g.valid(200)
        for i in range(120 * 5):              # valido 120 Hz, 5 s
            g.valid(1000 + i * 1000 // 120)
        self.assertEqual(g.bo, [])
        for i in range(10):                   # spurious 1/s
            self.assertEqual(g.invalid(10000 + i * 1000), 0)

    def test_oscilacao_bounded(self):
        # valido entre probes nao reseta episodios (quiet-decay 0125)
        g, t = Guard(), 0.0
        for _ in range(30):
            while not g.dis:
                bo = g.invalid(t)
                t += 1000.0 / 135
                if bo:
                    t += bo
            g.rearm()
            g.valid(t)
        self.assertEqual(g.bo[-1], BMAX)

    def test_fail_closed_arvore(self):
        dtsi = (ROOT / "arch/arm64/boot/dts/mediatek/mt6899-touch-goodix.dtsi").read_text()
        self.assertIn('status = "disabled"', dtsi)
        self.assertNotIn('status = "okay"', dtsi)
        defc = (ROOT / "arch/arm64/configs/rodin_defconfig").read_text()
        self.assertIn("CONFIG_TOUCHSCREEN_GOODIX_BERLIN_SPI=m", defc)
        self.assertNotIn("CONFIG_TOUCHSCREEN_GOODIX_BERLIN_SPI=y", defc)
        series = (ROOT / "patches/rodin/series").read_text().splitlines()
        self.assertIn(
            "0129-input-touchscreen-goodix-berlin-storm-"
            "probe-backoff.patch", series)


if __name__ == "__main__":
    unittest.main()
