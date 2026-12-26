import json, pathlib, subprocess, sys, unittest
ROOT = pathlib.Path(__file__).resolve().parents[1]
LAB = ROOT / "lab/swarm/w12-73-suspend12"
sys.path.insert(0, str(LAB))
import suspend12_checker as ck

def load(p): return json.loads(pathlib.Path(p).read_text(encoding="utf-8"))

class TestSuspend12(unittest.TestCase):
    def test_pass_spec(self):
        self.assertEqual(ck.check(load(LAB / "spec.json")), [])
    def test_pass_fixture_cli(self):
        r = subprocess.run([sys.executable, str(LAB / "suspend12_checker.py"),
                            str(LAB / "fixtures/pass-spec.json")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0); self.assertIn("PEDIR_REVISAO", r.stdout)
    def test_fail_fixtures_todas(self):
        fails = sorted((LAB / "fixtures").glob("fail-*.json"))
        self.assertGreaterEqual(len(fails), 12)
        for f in fails:
            with self.subTest(f=f.name):
                self.assertNotEqual(ck.check(load(f)), [])
    def test_fail_cli_exit1(self):
        r = subprocess.run([sys.executable, str(LAB / "suspend12_checker.py"),
                            str(LAB / "fixtures/fail-authorizes-true.json")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 1); self.assertIn("BLOQUEADO_SUSPEND12", r.stdout)
    def test_ilegivel_exit1(self):
        r = subprocess.run([sys.executable, str(LAB / "suspend12_checker.py"), "/nonexistent.json"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
    def test_matriz_24_e_contagens(self):
        cels = load(LAB / "spec.json")["celulas"]
        self.assertEqual(len(cels), 24)
        from collections import Counter
        self.assertEqual(Counter(c["veredito"] for c in cels),
                         {"desenho-s2idle-sem-autorizacao": 8,
                          "bloqueado-sem-deep-provado": 8,
                          "bloqueado-disk-sem-resume-provado": 8})
    def test_parser_vazio_none(self):
        self.assertIsNone(ck.parse_mitigacoes("  \n"))
    def test_parser_ok(self):
        self.assertEqual(ck.parse_mitigacoes("log-resume-vazamento:redigir"),
                         {"log-resume-vazamento": "redigir"})
    def test_parser_desconhecida(self):
        with self.assertRaises(ValueError): ck.parse_mitigacoes("gps:ok")
    def test_parser_duplicata(self):
        with self.assertRaises(ValueError):
            ck.parse_mitigacoes("log-resume-vazamento:a\nlog-resume-vazamento:b")
    def test_parser_sem_separador(self):
        with self.assertRaises(ValueError): ck.parse_mitigacoes("log-resume-vazamento")
    def test_parser_nao_str(self):
        with self.assertRaises(ValueError): ck.parse_mitigacoes(None)
    def test_medicoes_null(self):
        self.assertTrue(all(v is None for v in load(LAB / "spec.json")["medicoes"].values()))
    def test_flags_estritas(self):
        spec = load(LAB / "spec.json")
        for bad in (0, "false", None):
            s = dict(spec, authorizes=bad)
            self.assertIn("flag-authorizes", ck.check(s))

if __name__ == "__main__":
    unittest.main()
