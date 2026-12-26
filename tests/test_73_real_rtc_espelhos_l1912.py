"""RTC pin sem espelho / checker orfao (lane1912, NAO-FLASHABLE, HW=0).

Furo: defconfig/seed-off pinam 28 CONFIG_RTC_* off, mas o fragmento
power-failclosed e o HARD_OFF do checker watchdog so espelham 5 e o
canon do checker fonte-unica so 1 (RTC_DRV_MT6397, unico RTC na
family()). RTC_LIB_KUNIT_TEST nao tinha espelho nenhum e todo outro
RTC_* era "nao-power": ligar estrangeiro/KUnit num fragmento ou no
seed-off virava WARN no fonte-unica e PASS no watchdog (que nem le
seed-off/outros fragmentos). Distinto de 1776 (fiacao mini-build),
1816 (externo em fragmento/DTS) e 1851 (.config resolvido): aqui e o
espelho entre os 3 auditores. Nome test_73_real_* = entra no glob do
CI (anti-orfao); os testes test_rodin_* ficam fora dele.
"""
import importlib.util
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONFIGS = ROOT / "arch/arm64/configs"
RTC_OFF = ("RTC_CLASS", "RTC_DRV_MT6397", "RTC_DRV_MT6685",
           "RTC_HCTOSYS", "RTC_SYSTOHC", "RTC_LIB_KUNIT_TEST")


def load(name, rel):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestRtcEspelhos(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fonte = load("fonte_unica",
                         "scripts/check-rodin-power-fonte-unica.py")
        cls.wdt = load("wdt_rtc",
                       "scripts/check-rodin-watchdog-rtc-suspend.py")

    def test_family_rtc_nao_e_mais_nao_power(self):
        for sym in RTC_OFF + ("RTC_DRV_PCF8563", "RTC_DRV_OPTEE",
                              "RTC_INTF_DEV"):
            self.assertIsNotNone(self.fonte.family(sym), sym)
        self.assertEqual(self.fonte.family("RTC_DRV_PCF8563"), "rtc")
        # Lib pura nao registra device: tolerada (mesma regra da 1851).
        self.assertIsNone(self.fonte.family("RTC_LIB"))
        self.assertIsNone(self.fonte.family("RTC_MC146818_LIB"))

    def test_canon_e_hard_off_espelham_os_6(self):
        for sym in RTC_OFF:
            self.assertEqual(self.fonte.CANON.get(sym), "n", sym)
            self.assertIn(sym, self.wdt.HARD_OFF, sym)

    def test_pin_kunit_nos_3_espelhos_de_config(self):
        for name in ("rodin_defconfig", "seed-off.config",
                     "rodin-73-power-failclosed.config"):
            self.assertIn("# CONFIG_RTC_LIB_KUNIT_TEST is not set",
                          (CONFIGS / name).read_text(), name)
        frag = (CONFIGS / "rodin-73-power-failclosed.config").read_text()
        pins = set(re.findall(r"# CONFIG_(RTC_[A-Z0-9_]+) is not set",
                              frag))
        self.assertTrue(set(RTC_OFF) <= pins, pins)

    def test_mutacao_estrangeiro_ligado_falha_no_canon(self):
        cfg = dict(self.fonte.CANON)
        cfg["RTC_DRV_PCF8563"] = "y"
        errors = []
        self.fonte.check_canon(cfg, "mutante", errors,
                               implicit_ok=False)
        self.assertTrue(any("RTC_DRV_PCF8563" in e for e in errors),
                        errors)
        cfg = dict(self.fonte.CANON)
        cfg["RTC_LIB_KUNIT_TEST"] = "y"
        errors = []
        self.fonte.check_canon(cfg, "mutante", errors,
                               implicit_ok=False)
        self.assertTrue(any("RTC_LIB_KUNIT_TEST" in e for e in errors),
                        errors)

    def test_anti_orfao_glob_ci(self):
        self.assertTrue(pathlib.Path(__file__).name.startswith(
            "test_73_real_"))
        wf = (ROOT / ".github/workflows/mini-build.yml").read_text()
        self.assertIn("tests/test_73_real_*.py", wf)


if __name__ == "__main__":
    unittest.main()
