"""Testes w12-73-touch12: quarentena IRQ storm + compatible null (HW=0)."""
import copy
import glob
import json
import os
import sys
import unittest

RAIZ = os.path.join(os.path.dirname(__file__), "..", "lab", "swarm",
                    "w12-73-touch12")
sys.path.insert(0, os.path.abspath(RAIZ))

from touch12_compatible import checar_nulo, scan_texto  # noqa: E402
from touch12_core import (MATRIZ, PARAMETROS_NULOS, SEQUENCIA,  # noqa: E402
                          plano_valido_base)
from touch12_gate import validar  # noqa: E402
from touch12_scan import scan_lane  # noqa: E402
from touch12_storm import StormQuarentena  # noqa: E402


def sim():
    return StormQuarentena(limiar_sintetico=5, janela_sintetica=1.0,
                           silencio_sintetico=2.0)


def storm(s, t0=0.0):
    for i in range(5):
        s.irq_sintetica(t0 + i * 0.1)
    return s


class TestGate(unittest.TestCase):
    def test_pass_base(self):
        self.assertEqual(validar(plano_valido_base()), [])

    def test_fixture_pass(self):
        with open(os.path.join(RAIZ, "fixtures", "pass-desenho.json")) as fh:
            self.assertEqual(validar(json.load(fh)), [])

    def test_todas_fixtures_fail_rejeitadas(self):
        fails = sorted(glob.glob(os.path.join(RAIZ, "fixtures", "fail-*.json")))
        self.assertGreaterEqual(len(fails), 12)
        for caminho in fails:
            with self.subTest(fixture=os.path.basename(caminho)):
                with open(caminho) as fh:
                    self.assertNotEqual(validar(json.load(fh)), [])

    def test_compatible_qualquer_valor_rejeitado(self):
        for valor in ("goodix,x", "", [], 0, False):
            p = plano_valido_base()
            p["parametros"]["compatible"] = valor
            self.assertNotEqual(validar(p), [], repr(valor))

    def test_limiar_135_rejeitado_sintoma_nao_limiar(self):
        p = plano_valido_base()
        p["parametros"]["limiar_storm_por_s"] = 135
        self.assertTrue(any("limiar" in e for e in validar(p)))

    def test_todos_parametros_nulos(self):
        p = plano_valido_base()
        for k in PARAMETROS_NULOS:
            self.assertIsNone(p["parametros"][k], k)

    def test_plano_nao_dict_e_campo_extra(self):
        self.assertNotEqual(validar([]), [])
        p = plano_valido_base(); p["surpresa"] = 1
        self.assertNotEqual(validar(p), [])

    def test_sequencia_topologica(self):
        pos = {i: n for n, i in enumerate(SEQUENCIA)}
        for item, (_e, deps) in MATRIZ.items():
            for d in deps:
                self.assertLess(pos[d], pos[item])


class TestStormSintetica(unittest.TestCase):
    def test_storm_entra_quarentena(self):
        self.assertEqual(storm(sim()).estado, "QUARENTENA")

    def test_abaixo_limiar_nao_quarentena(self):
        s = sim()
        for i in range(4):
            s.irq_sintetica(i * 0.1)
        self.assertEqual(s.estado, "SUSPEITO")

    def test_eventos_fora_janela_expiram(self):
        s = sim()
        for i in range(4):
            s.irq_sintetica(i * 2.0)  # espacados > janela sintetica
        self.assertNotEqual(s.estado, "QUARENTENA")

    def test_saida_so_apos_silencio_mais_backoff(self):
        s = storm(sim())  # ultima IRQ t=0.4, espera 2+1=3
        self.assertEqual(s.tick_sintetico(3.0), "QUARENTENA")
        self.assertEqual(s.tick_sintetico(3.4), "PROBATORIO")
        self.assertEqual(s.tick_sintetico(3.5), "NORMAL")

    def test_irq_na_quarentena_zera_relogio(self):
        s = storm(sim())
        s.irq_sintetica(3.0)  # storm continua
        self.assertEqual(s.tick_sintetico(5.9), "QUARENTENA")
        self.assertIn("ack_sob_storm", s.diagnosticos)

    def test_reentrada_dobra_backoff(self):
        s = storm(sim())
        s.tick_sintetico(3.4)  # PROBATORIO
        storm(s, t0=4.0)
        self.assertEqual(s.estado, "QUARENTENA")
        self.assertEqual(s.reentradas, 1)
        self.assertEqual(s.backoff_atual, 2.0)
        self.assertIn("reentrada_storm", s.diagnosticos)

    def test_backoff_respeita_teto_sintetico(self):
        s = sim(); s.reentradas = 99
        self.assertEqual(s.backoff_atual, s.backoff_teto_sintetico)

    def test_frame_zero_sob_storm_diagnosticado(self):
        s = storm(sim())
        s.irq_sintetica(1.0, frame_zero=True)
        self.assertIn("frame_zero_sob_storm", s.diagnosticos)

    def test_entradas_invalidas_fail_closed(self):
        with self.assertRaises(ValueError):
            StormQuarentena(limiar_sintetico=0, janela_sintetica=1,
                            silencio_sintetico=1)
        with self.assertRaises(ValueError):
            StormQuarentena(limiar_sintetico=True, janela_sintetica=1,
                            silencio_sintetico=1)
        s = sim(); s.irq_sintetica(1.0)
        with self.assertRaises(ValueError):
            s.irq_sintetica(0.5)  # nao-monotonico
        with self.assertRaises(ValueError):
            s.tick_sintetico(-1)


class TestCompatibleNullEScan(unittest.TestCase):
    def test_checar_nulo(self):
        self.assertIsNone(checar_nulo("compatible", None))
        self.assertIsNotNone(checar_nulo("compatible", ""))
        self.assertIsNotNone(checar_nulo("chip", "x"))

    def test_scan_texto_detecta_assertiva(self):
        self.assertNotEqual(scan_texto('compatible = "goodix,foo";'), [])
        self.assertEqual(scan_texto("compatible null, chip null"), [])
        self.assertNotEqual(scan_texto(None), [])

    def test_scan_so_lane_limpo(self):
        self.assertEqual(scan_lane(os.path.abspath(RAIZ)), [])


if __name__ == "__main__":
    unittest.main()
