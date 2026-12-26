import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "lab/swarm/w11-73-ledtrig11"
sys.path.insert(0, str(LAB))
from ledtrig11_check import (ledtrig11_apply_mutation, ledtrig11_check,
                            ledtrig11_load_bundle)
from ledtrig11_modelo import (ledtrig11_arbitrar, ledtrig11_pattern_estrutural,
                              ledtrig11_pode_dirigir_torch_flash,
                              ledtrig11_razao_ref, ledtrig11_timer_estrutural,
                              ledtrig11_transicao_valida)


class TestLedtrig11(unittest.TestCase):
    def test_bundle_pass_no_go(self):
        self.assertEqual(ledtrig11_check(ledtrig11_load_bundle()), [])

    def test_cli_pass(self):
        r = subprocess.run([sys.executable, "-B", str(LAB / "ledtrig11_check.py")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("PASS_NO_GO", r.stdout)
        self.assertIn("authorizes=false", r.stdout)
        self.assertIn("NAO-FLASHABLE", r.stdout)

    def test_fixtures_negativas_todas_fail(self):
        fxs = sorted((LAB / "fixtures").glob("*.json"))
        self.assertGreaterEqual(len(fxs), 12)
        for fx in fxs:
            with self.subTest(fixture=fx.name):
                doc = json.loads(fx.read_text())
                self.assertEqual(doc["esperado"], "FAIL")
                mut = ledtrig11_apply_mutation(ledtrig11_load_bundle(),
                                               doc["mutacao"])
                self.assertNotEqual(ledtrig11_check(mut), [])

    def test_cli_fixture_rc1(self):
        r = subprocess.run([sys.executable, "-B", str(LAB / "ledtrig11_check.py"),
                            "--fixture", "fixtures/autoriza-trigger-write.json"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)

    def test_cli_erro_rc2_nunca_pass(self):
        r = subprocess.run([sys.executable, "-B", str(LAB / "ledtrig11_check.py"),
                            "--fixture", "fixtures/nao-existe.json"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
        self.assertNotIn("PASS", r.stdout)

    def test_razao_referencia_66_so_referencia(self):
        self.assertEqual(ledtrig11_razao_ref(6000, 16383), 0.366233)
        ref = ledtrig11_load_bundle()["triggers"]["referencia_escala_66"]
        self.assertIs(ref["prova_73"], False)
        self.assertIsNone(ref["max_brightness_73"])
        self.assertIsNone(ref["brightness_73"])

    def test_razao_rejeita_bool_e_excesso(self):
        with self.assertRaises(TypeError):
            ledtrig11_razao_ref(True, 16383)
        with self.assertRaises(ValueError):
            ledtrig11_razao_ref(16384, 16383)
        with self.assertRaises(ValueError):
            ledtrig11_razao_ref(1, 0)

    def test_transicoes_ciclo_de_vida(self):
        self.assertTrue(ledtrig11_transicao_valida("unbound", "bound_inactive"))
        self.assertTrue(ledtrig11_transicao_valida("active", "suspended"))
        self.assertTrue(ledtrig11_transicao_valida("suspended", "active"))
        self.assertFalse(ledtrig11_transicao_valida("removed", "active"))
        self.assertFalse(ledtrig11_transicao_valida("unbound", "active"))
        with self.assertRaises(TypeError):
            ledtrig11_transicao_valida(True, "active")

    def test_timer_estrutural(self):
        self.assertTrue(ledtrig11_timer_estrutural(500, 500))
        self.assertFalse(ledtrig11_timer_estrutural(0, 500))
        self.assertFalse(ledtrig11_timer_estrutural(500, -1))
        with self.assertRaises(TypeError):
            ledtrig11_timer_estrutural(True, 500)

    def test_pattern_estrutural(self):
        self.assertTrue(ledtrig11_pattern_estrutural([[100, 200], [0, 800]]))
        self.assertFalse(ledtrig11_pattern_estrutural([[100, 200]]))
        self.assertFalse(ledtrig11_pattern_estrutural([[101, 200], [0, 1]]))
        self.assertFalse(ledtrig11_pattern_estrutural([[True, 200], [0, 1]]))
        self.assertFalse(ledtrig11_pattern_estrutural("100,200"))

    def test_arbitragem_desenho_nao_autoriza(self):
        d = ledtrig11_arbitrar(["timer", "charging", "heartbeat"])
        self.assertEqual(d["vencedor_desenho"], "charging")
        self.assertIs(d["authorizes"], False)
        self.assertIs(d["ativa_73"], False)
        self.assertEqual(ledtrig11_arbitrar(["panic", "charging"])
                         ["vencedor_desenho"], "panic")

    def test_arbitragem_rejeita_desconhecido_e_vazio(self):
        with self.assertRaises(ValueError):
            ledtrig11_arbitrar([])
        with self.assertRaises(ValueError):
            ledtrig11_arbitrar(["torch"])
        with self.assertRaises(ValueError):
            ledtrig11_arbitrar(["timer", "timer"])

    def test_torch_flash_fora_do_desenho(self):
        for nome in ("timer", "pattern", "panic", "torch", "flash"):
            self.assertIs(ledtrig11_pode_dirigir_torch_flash(nome), False)
        cat = ledtrig11_load_bundle()["triggers"]["catalogo"]
        self.assertTrue(all(c["pode_dirigir_torch_flash"] is False
                            for c in cat))

    def test_nenhum_trigger_ativo_ou_default(self):
        b = ledtrig11_load_bundle()
        self.assertIsNone(b["triggers"]["trigger_atual_73"])
        self.assertIsNone(b["triggers"]["default_trigger_73"])
        for c in b["triggers"]["catalogo"]:
            self.assertIs(c["ativa_73"], False)
            self.assertEqual(c["presenca_73"], "nao_provada")
            self.assertEqual(c["canal_73"], "desconhecido")

    def test_authorizes_todos_false_hw0(self):
        for doc in ledtrig11_load_bundle().values():
            for k in ("authorizes_load", "authorizes_flash",
                      "authorizes_led_write", "authorizes_sysfs_write",
                      "authorizes_trigger_write", "flashable"):
                self.assertIs(doc[k], False)
            self.assertEqual(doc["prova_hw"], 0)
            self.assertNotIsInstance(doc["prova_hw"], bool)
            self.assertEqual(doc["rotulo"], "NAO-FLASHABLE")

    def test_gates_nenhum_fecha(self):
        gates = ledtrig11_load_bundle()["gates"]["gates"]
        self.assertGreaterEqual(len(gates), 12)
        self.assertTrue(all(g["fecha_gate"] is False
                            and g["estado"] == "nao_provado_73"
                            for g in gates))

    def test_sem_escrita_hw_no_codigo(self):
        for py in LAB.glob("ledtrig11_*.py"):
            src = py.read_text()
            for proibido in ("/sy" + "s/", "open(", ".write_text",
                             "os.system", "subprocess"):
                self.assertNotIn(proibido, src, f"{py.name}: {proibido}")


if __name__ == "__main__":
    unittest.main()
