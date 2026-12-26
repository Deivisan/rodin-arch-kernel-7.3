#!/usr/bin/env python3
"""Testes w9-73-haptics9: fail-closed, NAO-FLASHABLE, prova_hw=0."""
import json, math, subprocess, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w9-73-haptics9"
sys.path.insert(0, str(LANE))
from haptics9_check import haptics9_check, haptics9_load_bundle
from haptics9_modelo import (haptics9_clamp_amplitude,
                             haptics9_efeito_valido)


def run(*args):
    return subprocess.run([sys.executable, "-B", str(LANE / "haptics9_check.py"),
                           *args], capture_output=True, text=True)


class TestHaptics9(unittest.TestCase):
    def test_bundle_pass_no_go(self):
        self.assertEqual(haptics9_check(haptics9_load_bundle()), [])
        r = run()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("PASS_NO_GO_HAPTICS9_VIBRATOR_HW", r.stdout)
        self.assertIn("NAO-FLASHABLE", r.stdout)
        self.assertIn("authorizes=false", r.stdout)
        self.assertIn("prova_hw=0", r.stdout)

    def test_chip_null_honesto(self):
        chip = haptics9_load_bundle()["contrato"]["chip"]
        for k in ("nome", "vendor", "barramento", "endereco", "atuador"):
            self.assertIsNone(chip[k])
        self.assertEqual(chip["status"], "desconhecido_null_honesto")

    def test_interfaces_desconhecidas_sem_escrita(self):
        ifs = haptics9_load_bundle()["contrato"]["interfaces"]
        self.assertEqual({i["id"] for i in ifs},
                         {"input_force_feedback", "led_class_vibrator"})
        for i in ifs:
            self.assertIsNone(i["presente_73"])
            self.assertIs(i["escrita_autorizada"], False)

    def test_limites_sao_quarentena_nao_datasheet(self):
        lim = haptics9_load_bundle()["contrato"]["limites_quarentena"]
        self.assertEqual(lim["natureza"], "quarentena_politica_nao_datasheet")
        self.assertIs(lim["provado_73"], False)
        self.assertEqual((lim["amplitude_normalizada_max"],
                          lim["duracao_ms_max"]), (0.5, 200))

    def test_fixtures_negativas_todas_falham(self):
        fx = sorted((LANE / "fixtures").glob("*.json"))
        self.assertGreaterEqual(len(fx), 12)
        for f in fx:
            with self.subTest(fixture=f.name):
                r = run("--fixture", f"fixtures/{f.name}")
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                self.assertIn("FAIL", r.stdout)

    def test_modelo_dentro_quarentena(self):
        self.assertTrue(haptics9_efeito_valido(0, 0))
        self.assertTrue(haptics9_efeito_valido(0.25, 50))
        self.assertTrue(haptics9_efeito_valido(0.5, 200))

    def test_modelo_acima_quarentena(self):
        self.assertFalse(haptics9_efeito_valido(0.51, 50))
        self.assertFalse(haptics9_efeito_valido(1.0, 50))
        self.assertFalse(haptics9_efeito_valido(0.25, 201))
        self.assertFalse(haptics9_efeito_valido(0.25, 5000))

    def test_modelo_zero_nao_off_rejeitado(self):
        self.assertFalse(haptics9_efeito_valido(0, 50))
        self.assertFalse(haptics9_efeito_valido(0.25, 0))

    def test_modelo_tipos_invalidos(self):
        for amp, dur in [(True, 50), ("0.5", 50), (None, 50),
                         (math.nan, 50), (math.inf, 50), (-0.1, 50),
                         (0.25, True), (0.25, "50"), (0.25, 50.5),
                         (0.25, -1)]:
            self.assertFalse(haptics9_efeito_valido(amp, dur), (amp, dur))
        self.assertFalse(haptics9_efeito_valido(0.25, 50, repeticoes=0))
        self.assertFalse(haptics9_efeito_valido(0.25, 50, repeticoes=999))
        self.assertFalse(haptics9_efeito_valido(0.25, 50, repeticoes=True))

    def test_clamp(self):
        self.assertEqual(haptics9_clamp_amplitude(0.25), 0.25)
        self.assertEqual(haptics9_clamp_amplitude(1.0), 0.5)
        for bad in (True, "x", None, math.nan, -1, 1.1):
            with self.assertRaises(ValueError):
                haptics9_clamp_amplitude(bad)

    def test_bundle_vazio_e_tipos(self):
        for bad in ({}, [], None, "", {"contrato": {}}):
            self.assertTrue(haptics9_check(bad))

    def test_authorizes_false_string_nao_passa(self):
        b = haptics9_load_bundle()
        b["contrato"]["authorizes_vibrator_write"] = "false"
        self.assertTrue(haptics9_check(b))

    def test_chave_duplicada_erro_rc2(self):
        p = LANE / "fixtures" / "_dup_tmp.json"
        p.write_text('{"esperado":"FAIL","esperado":"FAIL","mutacao":{}}')
        try:
            self.assertEqual(run("--fixture", "fixtures/_dup_tmp.json")
                             .returncode, 2)
        finally:
            p.unlink()

    def test_argumento_invalido_rc2(self):
        self.assertEqual(run("--desconhecido").returncode, 2)
        self.assertEqual(run("--fixture", "fixtures/nao-existe.json")
                         .returncode, 2)

    def test_doc_lane_coerente(self):
        doc = (ROOT / "docs/swarm/w9-73-haptics9.md").read_text()
        for s in ("NAO-FLASHABLE", "NO_GO_HAPTICS9_VIBRATOR_HW",
                  "prova_hw=0", "authorizes=false", "chip", "null",
                  "quarentena"):
            self.assertIn(s, doc)


if __name__ == "__main__":
    unittest.main()
