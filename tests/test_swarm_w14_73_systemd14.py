import json, re, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "lab/swarm/w14-73-systemd14"
sys.path.insert(0, str(LAB))
import systemd14_model as m
import systemd14_check as chk

def load(p):
    raw = Path(p).read_text(encoding="utf-8")
    return json.loads(raw), raw

class TestSystemd14(unittest.TestCase):
    def test_pass_bloqueado(self):
        inv, raw = load(LAB / "fixtures/pass_bloqueado.json")
        self.assertEqual(chk.check(inv, raw), m.cobertura(inv))

    def test_inventario_igual_ao_modelo(self):
        inv, _ = load(LAB / "inventario.json")
        self.assertEqual(inv, m.build_inventory())

    def test_fixtures_negativas_todas_reprovam(self):
        fails = sorted((LAB / "fixtures").glob("fail_*.json"))
        self.assertGreaterEqual(len(fails), 12)
        for f in fails:
            with self.subTest(fixture=f.name):
                inv, raw = load(f)
                with self.assertRaises(chk.Fail):
                    chk.check(inv, raw)

    def test_travas_pinadas(self):
        inv, _ = load(LAB / "inventario.json")
        self.assertEqual(inv["flashable"], "NAO-FLASHABLE")
        self.assertIs(inv["authorizes"], False)
        self.assertEqual(inv["hw_percent"], 0)
        self.assertEqual(inv["placar"], {"provados": 54, "total": 190})
        self.assertEqual(inv["verdict"], "BLOCKED")

    def test_units_desenho_sem_enable_alegado(self):
        inv, _ = load(LAB / "inventario.json")
        self.assertEqual([u["nome"] for u in inv["units_desenho"]],
                         [n for n, _, _ in m.UNITS])
        for u in inv["units_desenho"]:
            self.assertEqual(u["enable"], "NAO-ALEGADO")
            self.assertIsNone(u["instalado"])
            self.assertIsNone(u["exec_start"])

    def test_profile_setpriv_referencia_nao_transferida(self):
        inv, _ = load(LAB / "inventario.json")
        p = inv["rodin_profile_setpriv"]
        self.assertIs(p["transferencia_6_6_para_7_3_permitida"], False)
        self.assertTrue(all(v is None for v in p["celulas"].values()))

    def test_boot_e_enable_nunca_alegados(self):
        inv, _ = load(LAB / "inventario.json")
        self.assertEqual(inv["boot"]["boot"], "NAO-ALEGADO")
        self.assertTrue(all(v == "NAO-ALEGADO"
                            for v in inv["enable_instalacao"]["alegacoes"].values()))
        self.assertTrue(all(t["alcancado"] == "NAO-ALEGADO"
                            for t in inv["targets_desenho"]))

    def test_sem_numeros_inventados(self):
        inv, _ = load(LAB / "inventario.json")
        chk.scan_numbers(inv)  # nenhum numero fora da allowlist

    def test_cobertura_recomputada(self):
        inv, _ = load(LAB / "inventario.json")
        self.assertEqual(inv["cobertura"], m.cobertura(inv))
        inv["cobertura"] += 1
        with self.assertRaises(chk.Fail):
            chk.check(inv, "")

    def run_cli(self, arg):
        return subprocess.run([sys.executable, "-B", str(LAB / "systemd14_check.py"), str(arg)],
                              capture_output=True, text=True)

    def test_cli_pass(self):
        r = self.run_cli(LAB / "inventario.json")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("PASS BLOCKED", r.stdout)

    def test_cli_fail_rc1(self):
        r = self.run_cli(LAB / "fixtures/fail_boot_alegado.json")
        self.assertEqual(r.returncode, 1)

    def test_cli_ausente_fail_closed(self):
        self.assertEqual(self.run_cli(LAB / "nao-existe.json").returncode, 1)

    def test_cli_vazio_e_invalido(self):
        with tempfile.TemporaryDirectory() as td:
            for nome, conteudo in [("vazio.json", ""), ("ruim.json", "{oops"),
                                   ("lista.json", "[]")]:
                p = Path(td) / nome; p.write_text(conteudo)
                with self.subTest(nome=nome):
                    self.assertEqual(self.run_cli(p).returncode, 1)

    def test_cli_chave_duplicada(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "dup.json"
            p.write_text('{"verdict": "BLOCKED", "verdict": "PASS"}')
            self.assertEqual(self.run_cli(p).returncode, 1)

    def test_scan_lane_sem_vazamento(self):
        ip = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b")
        home = "/" + "home" + "/"
        cache = "__pyc" + "ache__"
        arquivos = sorted(p for p in LAB.rglob("*") if p.is_file())
        arquivos += [ROOT / "docs/swarm/w14-73-systemd14.md",
                     ROOT / "tests/test_swarm_w14_73_systemd14.py"]
        self.assertGreaterEqual(len(arquivos), 10)
        for p in arquivos:
            self.assertNotIn(cache, str(p))
            self.assertNotEqual(p.suffix, ".pyc")
            texto = p.read_text(encoding="utf-8", errors="strict")
            self.assertIsNone(ip.search(texto), f"IP em {p}")
            self.assertNotIn(home, texto, f"caminho-home em {p}")

    def test_doc_e_readme_travas(self):
        for p in [ROOT / "docs/swarm/w14-73-systemd14.md", LAB / "README.md"]:
            texto = p.read_text(encoding="utf-8")
            for termo in ["NAO-FLASHABLE", "HW=0", "authorizes=false", "54/190"]:
                self.assertIn(termo, texto, f"{termo} ausente em {p.name}")

if __name__ == "__main__":
    unittest.main()
