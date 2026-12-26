import copy, json, subprocess, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w9-73-binder9"
sys.path.insert(0, str(LANE))
from binder9_checker import check  # noqa: E402
M = json.loads((LANE / "matriz.json").read_text(encoding="utf-8"))

class Binder9(unittest.TestCase):
    def test_matriz_passa_no_teto(self): self.assertEqual(check(M), [])
    def test_teto_e_travas(self):
        self.assertIs(M["flashable"], False); self.assertIs(M["authorizes"], False)
        self.assertEqual((type(M["hw"]), M["hw"]), (int, 0))
        self.assertIn("nao-flashable", M["veredito"])
    def test_necessidade_nenhuma(self):
        self.assertEqual(M["necessidade_real"], "nenhuma-no-arch-puro")
    def test_tres_contextos_sem_manager(self):
        self.assertEqual([c["nome"] for c in M["contextos"]],
                         ["binder", "hwbinder", "vndbinder"])
        for c in M["contextos"]:
            self.assertIs(c["manager_presente"], False)
            self.assertIs(c["servico_vivo"], False)
            self.assertTrue(c["lacuna"].strip())
    def test_nenhum_servico_vivo(self):
        self.assertEqual(M["servicos_vivos"], []); self.assertEqual(M["acoes_agora"], [])
    def test_config_nao_medida(self):
        self.assertEqual(len(M["config"]), 4)
        for c in M["config"]:
            self.assertEqual(c["estado"], "nao-medido"); self.assertIs(c["medido"], False)
    def test_cenarios_ausentes(self):
        self.assertEqual([c["id"] for c in M["cenarios"]],
                         ["arch-puro", "waydroid-futuro", "hal-vendor-reaproveitada"])
        for c in M["cenarios"]: self.assertIs(c["presente"], False)
    def test_fixtures_fail_reprovam(self):
        fails = sorted((LANE / "fixtures").glob("fail-*.json"))
        self.assertGreaterEqual(len(fails), 12)
        for f in fails:
            with self.subTest(f=f.name):
                self.assertNotEqual(check(json.loads(f.read_text(encoding="utf-8"))), [])
    def test_fixture_pass_aprova(self):
        d = json.loads((LANE / "fixtures/pass-matriz.json").read_text(encoding="utf-8"))
        self.assertEqual(check(d), [])
    def test_authorizes_string_reprova(self):
        d = copy.deepcopy(M); d["authorizes"] = "false"; self.assertTrue(check(d))
    def test_hw_bool_reprova(self):
        d = copy.deepcopy(M); d["hw"] = False; self.assertTrue(check(d))
    def test_contrabando_acentuado_reprova(self):
        d = copy.deepcopy(M); d["contextos"][0]["lacuna"] = "serviço vivo"
        self.assertTrue(check(d))
    def test_campo_extra_reprova(self):
        d = copy.deepcopy(M); d["extra"] = 1; self.assertTrue(check(d))
    def test_raiz_nao_objeto_reprova(self): self.assertTrue(check([]))
    def test_cli_matriz_exit0(self):
        r = subprocess.run([sys.executable, str(LANE / "binder9_checker.py")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
    def test_cli_fixture_fail_exit1(self):
        r = subprocess.run([sys.executable, str(LANE / "binder9_checker.py"),
                            str(LANE / "fixtures/fail-servico-vivo.json")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)

if __name__ == "__main__":
    unittest.main()
