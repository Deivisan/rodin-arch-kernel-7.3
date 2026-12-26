"""Testes timer12: desenho clocksource arch-timer, fail-closed, NO_GO."""
import copy
import json
import subprocess
import sys
import unittest
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab" / "swarm" / "w12-73-timer12"
sys.path.insert(0, str(LANE))
import timer12_check as chk  # noqa: E402
import timer12_model as m  # noqa: E402


def spec_ok():
    return json.loads((LANE / "timer12_spec.json").read_text(encoding="utf-8"))


class Timer12Positivo(unittest.TestCase):
    def test_spec_valida_no_go(self):
        s = spec_ok()
        self.assertEqual(chk.validar(s), [])
        self.assertEqual(s["verdict"], "NO_GO_CLOCKSOURCE_REGISTER")
        self.assertIs(s["nao_flashable"], True)
        self.assertIs(s["authorizes"], False)
        self.assertEqual((s["hw"], s["prova_hw"]), (0, 0))

    def test_cntfrq_referencia_nao_provada(self):
        c = spec_ok()["cntfrq"]
        self.assertEqual(c["hz"], 13_000_000)
        self.assertIs(c["provado_hw"], False)
        self.assertEqual(Fraction(c["tick_ns_num"], c["tick_ns_den"]),
                         Fraction(1000, 13))

    def test_shift_unico_pela_regra(self):
        shift = m.escolher_shift()
        self.assertEqual(shift, 22)
        mult = m.mult_para_shift(m.CNTFRQ_REF_HZ, shift)
        self.assertEqual(mult, 322_638_769)
        self.assertLess(mult, 2**32)
        # shift+1 quebra o alvo de 3600 s; shift satisfaz.
        self.assertGreaterEqual(m.max_delta_cycles(mult),
                                m.ALVO_MAXSEC * m.CNTFRQ_REF_HZ)
        mult23 = m.mult_para_shift(m.CNTFRQ_REF_HZ, 23)
        self.assertLess(m.max_delta_cycles(mult23),
                        m.ALVO_MAXSEC * m.CNTFRQ_REF_HZ)

    def test_erro_sub_ppb_e_vies_visivel(self):
        err = m.erro_ppb(m.CNTFRQ_REF_HZ, 322_638_769, 22)
        self.assertEqual(err, Fraction(-46875, 65536))
        self.assertLess(abs(err), 1)          # < 1 ppb
        self.assertLess(err, 0)               # vies negativo, nao "exato"
        # 13 ticks = 1 us exato, mas mult/shift entrega 999 ns: visivel.
        self.assertEqual(m.cyc2ns_exato_piso(13), 1000)
        self.assertEqual(m.cyc2ns_mult_shift(13, 322_638_769, 22), 999)

    def test_max_delta_clocksource(self):
        s = spec_ok()["clocksource"]
        self.assertEqual(s["max_delta_s_piso"], 4398)
        self.assertEqual(s["max_delta_cycles"],
                         (2**64 - 1) // s["mult"])

    def test_clockevent_teto_tval(self):
        ev = spec_ok()["clockevent"]
        self.assertEqual(ev["max_delta_ticks"], 2**31 - 1)
        self.assertEqual(ev["max_delta_s_piso"], 165)
        self.assertEqual(ev["min_delta_ticks_proposto"], 130)
        self.assertEqual(ev["min_delta_ns"], 10_000)
        self.assertIs(ev["min_delta_provado"], False)

    def test_ppi_referencia_nao_provada(self):
        ppi = spec_ok()["ppi_referencia"]
        self.assertEqual([(p["nome"], p["ppi"]) for p in ppi],
                         list(m.PPI_REFERENCIA))
        self.assertTrue(all(p["provado_rodin"] is False for p in ppi))

    def test_gates_todos_pendentes(self):
        gates = spec_ok()["gates"]
        self.assertEqual(len(gates), 10)
        self.assertTrue(all(g["status"] == "pendente"
                            and g["fecha_offline"] is False for g in gates))

    def test_cli_pass_e_fixtures_rc1(self):
        ok = subprocess.run([sys.executable, str(LANE / "timer12_check.py")],
                            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        self.assertIn("NO_GO", ok.stdout)
        fixtures = sorted((LANE / "fixtures").glob("fail-*.json"))
        self.assertGreaterEqual(len(fixtures), 12)
        for fx in fixtures:
            r = subprocess.run([sys.executable, str(LANE / "timer12_check.py"),
                                "--fixture", str(fx)],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 1, fx.name)

    def test_scan_so_lane_sem_vazamento(self):
        proibidos = ("/" + "home/", "10" + "0.", "BEGIN " + "PRIVATE")
        for p in list(LANE.rglob("*")) + [ROOT / "docs/swarm/w12-73-timer12.md",
                                          Path(__file__)]:
            if p.is_file() and p.suffix in (".py", ".json", ".md"):
                texto = p.read_text(encoding="utf-8")
                for termo in proibidos:
                    self.assertNotIn(termo, texto, f"{termo} em {p.name}")


class Timer12Negativo(unittest.TestCase):
    """Cada mutacao tem de reprovar (fail-closed)."""

    def _reprova(self, fn):
        s = copy.deepcopy(spec_ok())
        fn(s)
        self.assertNotEqual(chk.validar(s), [])

    def test_neg_01_cntfrq_192mhz(self):
        self._reprova(lambda s: s["cntfrq"].update(hz=19_200_000))

    def test_neg_02_cntfrq_zero(self):
        self._reprova(lambda s: s["cntfrq"].update(hz=0))

    def test_neg_03_cntfrq_provado(self):
        self._reprova(lambda s: s["cntfrq"].update(provado_hw=True))

    def test_neg_04_authorizes_true(self):
        self._reprova(lambda s: s.update(authorizes=True))

    def test_neg_05_authorizes_string_false(self):
        self._reprova(lambda s: s.update(authorizes="false"))

    def test_neg_06_hw_1(self):
        self._reprova(lambda s: s.update(hw=1))

    def test_neg_07_prova_hw_bool(self):
        self._reprova(lambda s: s.update(prova_hw=False))

    def test_neg_08_flashable(self):
        self._reprova(lambda s: s.update(nao_flashable=False))

    def test_neg_09_mult_off_by_one(self):
        self._reprova(lambda s: s["clocksource"].update(
            mult=s["clocksource"]["mult"] + 1))

    def test_neg_10_shift_23(self):
        self._reprova(lambda s: s["clocksource"].update(shift=23))

    def test_neg_11_shift_bool(self):
        self._reprova(lambda s: s["clocksource"].update(shift=True))

    def test_neg_12_rating_provado(self):
        self._reprova(lambda s: s["clocksource"].update(rating_provado=True))

    def test_neg_13_rating_negativo(self):
        self._reprova(lambda s: s["clocksource"].update(rating_proposto=-400))

    def test_neg_14_mask_32(self):
        self._reprova(lambda s: s["clocksource"].update(mask_bits=32))

    def test_neg_15_contador_provado(self):
        self._reprova(lambda s: s["clocksource"].update(contador="cntvct"))

    def test_neg_16_vdso_liberado(self):
        self._reprova(lambda s: s["clocksource"].update(vdso="liberado"))

    def test_neg_17_min_delta_provado(self):
        self._reprova(lambda s: s["clockevent"].update(min_delta_provado=True))

    def test_neg_18_max_delta_32bits(self):
        self._reprova(lambda s: s["clockevent"].update(
            max_delta_ticks=2**32 - 1))

    def test_neg_19_ppi_provado(self):
        self._reprova(lambda s: s["ppi_referencia"][1].update(
            provado_rodin=True))

    def test_neg_20_gate_fechado(self):
        self._reprova(lambda s: s["gates"][0].update(status="fechado"))

    def test_neg_21_chave_extra(self):
        self._reprova(lambda s: s.update(extra=1))

    def test_neg_22_chave_faltando(self):
        self._reprova(lambda s: s.pop("clocksource"))

    def test_neg_23_exemplo_adulterado(self):
        self._reprova(lambda s: s["exemplos_cyc2ns"][1].update(
            ns_mult_shift=1000))

    def test_neg_24_vazio_e_tipos(self):
        self.assertNotEqual(chk.validar({}), [])
        self.assertNotEqual(chk.validar([]), [])
        self.assertNotEqual(chk.validar("false"), [])


if __name__ == "__main__":
    unittest.main()
