import json, subprocess, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "lab/swarm/w9-73-pwm9"
sys.path.insert(0, str(LAB))
from pwm9_check import pwm9_apply_mutation, pwm9_check, pwm9_load_bundle
from pwm9_modelo import (pwm9_conflito_possivel, pwm9_decisao_compartilhar,
                         pwm9_duty_pct, pwm9_estado_valido,
                         pwm9_periodo_ns_de_frequencia)


class TestPwm9(unittest.TestCase):
    def test_bundle_pass_no_go(self):
        self.assertEqual(pwm9_check(pwm9_load_bundle()), [])

    def test_cli_pass(self):
        r = subprocess.run([sys.executable, "-B", str(LAB / "pwm9_check.py")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("PASS_NO_GO_PWM9_SHARING_HW", r.stdout)
        self.assertIn("authorizes=false", r.stdout)
        self.assertIn("prova_hw=0", r.stdout)

    def test_fixtures_negativas_todas_fail(self):
        fxs = sorted((LAB / "fixtures").glob("*.json"))
        self.assertGreaterEqual(len(fxs), 12)
        for fx in fxs:
            with self.subTest(fixture=fx.name):
                doc = json.loads(fx.read_text())
                self.assertEqual(doc["esperado"], "FAIL")
                mut = pwm9_apply_mutation(pwm9_load_bundle(), doc["mutacao"])
                self.assertNotEqual(pwm9_check(mut), [])

    def test_cli_fixture_rc1(self):
        r = subprocess.run([sys.executable, "-B", str(LAB / "pwm9_check.py"),
                            "--fixture", "fixtures/autoriza-vibrator-write.json"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)

    def test_cli_erro_rc2_nunca_pass(self):
        r = subprocess.run([sys.executable, "-B", str(LAB / "pwm9_check.py"),
                            "--fixture", "fixtures/nao-existe.json"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)

    def test_periodo_duty_null(self):
        comp = pwm9_load_bundle()["compartilhamento"]
        est = comp["estado_atual"]
        for k in ("canal", "periodo_ns", "duty_ns", "duty_pct", "frequencia_hz"):
            self.assertIsNone(est[k], k)
        self.assertTrue(pwm9_estado_valido(est))
        for c in comp["consumidores"]:
            self.assertIsNone(c["periodo_ns"]); self.assertIsNone(c["duty_ns"])
            self.assertIsNone(c["canal_73"]); self.assertIs(c["authorizes_write"], False)

    def test_duty_pct_matematica(self):
        self.assertEqual(pwm9_duty_pct(1000, 0), 0.0)
        self.assertEqual(pwm9_duty_pct(1000, 250), 25.0)
        self.assertEqual(pwm9_duty_pct(1000, 1000), 100.0)

    def test_duty_pct_rejeita_null(self):
        with self.assertRaises(ValueError):
            pwm9_duty_pct(None, 0)
        with self.assertRaises(ValueError):
            pwm9_duty_pct(1000, None)

    def test_duty_pct_rejeita_bool_str(self):
        for bad in (True, "1000"):
            with self.assertRaises(TypeError):
                pwm9_duty_pct(bad, 0)

    def test_duty_pct_rejeita_fora_da_faixa(self):
        for p, d in ((0, 0), (-1, 0), (1000, -1), (1000, 1001)):
            with self.assertRaises(ValueError):
                pwm9_duty_pct(p, d)

    def test_periodo_de_frequencia(self):
        self.assertEqual(pwm9_periodo_ns_de_frequencia(1000), 1_000_000.0)
        with self.assertRaises(ValueError):
            pwm9_periodo_ns_de_frequencia(None)
        with self.assertRaises(TypeError):
            pwm9_periodo_ns_de_frequencia(False)
        with self.assertRaises(ValueError):
            pwm9_periodo_ns_de_frequencia(0)

    def test_conflito_desconhecido_e_possivel(self):
        cons = {c["id"]: c for c in
                pwm9_load_bundle()["compartilhamento"]["consumidores"]}
        self.assertTrue(pwm9_conflito_possivel(cons["backlight_disp"],
                                               cons["vibrator_haptics"]))

    def test_conflito_mesmo_controller(self):
        a = {"controller_73": "ctrl-a", "canal_73": 0}
        b = {"controller_73": "ctrl-a", "canal_73": 1}
        self.assertTrue(pwm9_conflito_possivel(a, b))

    def test_sem_conflito_so_controllers_distintos_conhecidos(self):
        a = {"controller_73": "ctrl-a", "canal_73": 0}
        b = {"controller_73": "ctrl-b", "canal_73": 0}
        self.assertFalse(pwm9_conflito_possivel(a, b))

    def test_decisao_nunca_autoriza(self):
        for a, b in (({"controller_73": "desconhecido"}, {"controller_73": "desconhecido"}),
                     ({"controller_73": "a"}, {"controller_73": "b"})):
            d = pwm9_decisao_compartilhar(a, b)
            self.assertIs(d["authorizes"], False)
            self.assertIs(d["authorizes_pwm_write"], False)
            self.assertEqual(d["prova_hw"], 0)

    def test_cenarios_todos_nao_provados(self):
        for c in pwm9_load_bundle()["compartilhamento"]["cenarios"]:
            self.assertEqual(c["status"], "nao_provado_73")
            self.assertIs(c["conflito_possivel"], True)
            self.assertIs(c["fecha_gate"], False)

    def test_authorizes_todos_false(self):
        for doc in pwm9_load_bundle().values():
            for k in ("authorizes_load", "authorizes_flash",
                      "authorizes_pwm_write", "authorizes_sysfs_write",
                      "authorizes_backlight_write",
                      "authorizes_vibrator_write", "flashable"):
                self.assertIs(doc[k], False, k)
            self.assertEqual(doc["prova_hw"], 0)
            self.assertNotIsInstance(doc["prova_hw"], bool)
            self.assertEqual(doc["rotulo"], "NAO-FLASHABLE")

    def test_sem_escrita_sysfs_no_codigo(self):
        for py in LAB.glob("pwm9_*.py"):
            src = py.read_text()
            for proibido in ("/sy" + "s/", "open(", ".write_text",
                             "os.system", "subprocess"):
                self.assertNotIn(proibido, src, f"{py.name}: {proibido}")


if __name__ == "__main__":
    unittest.main()
