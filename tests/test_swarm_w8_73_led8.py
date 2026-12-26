import json, subprocess, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "lab/swarm/w8-73-led8"
sys.path.insert(0, str(LAB))
from led8_check import led8_apply_mutation, led8_check, led8_load_bundle
from led8_escala_modelo import led8_clamp, led8_pontos_validos, led8_razao


class TestLed8(unittest.TestCase):
    def test_bundle_pass_no_go(self):
        self.assertEqual(led8_check(led8_load_bundle()), [])

    def test_cli_pass(self):
        r = subprocess.run([sys.executable, "-B", str(LAB / "led8_check.py")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("PASS_NO_GO", r.stdout)
        self.assertIn("authorizes=false", r.stdout)

    def test_fixtures_negativas_todas_fail(self):
        fxs = sorted((LAB / "fixtures").glob("*.json"))
        self.assertGreaterEqual(len(fxs), 12)
        for fx in fxs:
            with self.subTest(fixture=fx.name):
                doc = json.loads(fx.read_text())
                self.assertEqual(doc["esperado"], "FAIL")
                mut = led8_apply_mutation(led8_load_bundle(), doc["mutacao"])
                self.assertNotEqual(led8_check(mut), [])

    def test_cli_fixture_rc1(self):
        r = subprocess.run([sys.executable, "-B", str(LAB / "led8_check.py"),
                            "--fixture", "fixtures/autoriza-sysfs-write.json"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)

    def test_razao_referencia_66(self):
        self.assertAlmostEqual(led8_razao(6000, 16383), 0.366233, places=6)

    def test_razao_rejeita_bool(self):
        with self.assertRaises(TypeError):
            led8_razao(True, 16383)

    def test_razao_rejeita_acima_do_teto(self):
        with self.assertRaises(ValueError):
            led8_razao(16384, 16383)

    def test_razao_zero_e_teto(self):
        self.assertEqual(led8_razao(0, 16383), 0.0)
        self.assertEqual(led8_razao(16383, 16383), 1.0)

    def test_clamp_satura(self):
        self.assertEqual(led8_clamp(-5, 0, 100), 0)
        self.assertEqual(led8_clamp(150, 0, 100), 100)
        self.assertEqual(led8_clamp(36.62, 0, 100), 36.62)

    def test_clamp_rejeita_bool_e_faixa(self):
        with self.assertRaises(TypeError):
            led8_clamp(True, 0, 100)
        with self.assertRaises(ValueError):
            led8_clamp(1, 100, 0)

    def test_pontos_modelo_validos(self):
        pts = led8_load_bundle()["escala"]["modelo"]["pontos"]
        self.assertTrue(led8_pontos_validos(pts))

    def test_pontos_nao_monotonicos_invalidos(self):
        pts = [{"entrada_pct": p, "saida_pct": s, "provado_73": False}
               for p, s in [(0, 0), (50, 80), (100, 100)]]
        pts[1]["saida_pct"] = 101
        self.assertFalse(led8_pontos_validos(pts))

    def test_referencia_nao_e_prova_73(self):
        ref = led8_load_bundle()["escala"]["referencia_66"]
        self.assertIs(ref["prova_73"], False)
        self.assertIsNone(ref["max_brightness_73"])
        self.assertEqual(ref["canal_73"], "desconhecido")

    def test_authorizes_todos_false(self):
        for doc in led8_load_bundle().values():
            for k in ("authorizes_load", "authorizes_flash",
                      "authorizes_led_write", "authorizes_sysfs_write",
                      "flashable"):
                self.assertIs(doc[k], False)
            self.assertEqual(doc["prova_hw"], 0)
            self.assertNotIsInstance(doc["prova_hw"], bool)

    def test_sem_escrita_sysfs_no_codigo(self):
        for py in LAB.glob("led8_*.py"):
            src = py.read_text()
            for proibido in ("/sy" + "s/", "open(", ".write_text", "os.system",
                             "subprocess"):
                self.assertNotIn(proibido, src, f"{py.name}: {proibido}")


if __name__ == "__main__":
    unittest.main()
