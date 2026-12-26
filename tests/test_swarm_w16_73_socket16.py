import copy, json, re, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "lab/swarm/w16-73-socket16"
sys.path.insert(0, str(LAB))
import socket16_model as m
import socket16_check as chk


def load(p):
    raw = Path(p).read_text(encoding="utf-8")
    return json.loads(raw), raw


class TestSocket16(unittest.TestCase):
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

    def test_presenca_toda_null(self):
        inv, _ = load(LAB / "inventario.json")
        for s in inv["superficies"]:
            self.assertIsNone(s["presenca"])
            self.assertIsNone(s["utilizavel"])
            self.assertIsNone(s["semantica_confirmada"])
            self.assertIsNone(s["endereco"])
            self.assertIsNone(s["porta"])
        for x in inv["opcoes"]:
            self.assertIsNone(x["suportada"])
            self.assertIsNone(x["efeito_confirmado"])
        for x in inv["consumidores"]:
            self.assertIsNone(x["presenca"])
            self.assertIsNone(x["usa_socket"])
        self.assertTrue(all(v is None for v in
                            inv["configuracao"]["celulas"].values()))

    def test_nenhuma_conexao_alegada(self):
        inv, _ = load(LAB / "inventario.json")
        for s in inv["superficies"]:
            self.assertEqual(s["conexao"], "NAO-ALEGADO")
        for x in inv["opcoes"]:
            self.assertEqual(x["conexao"], "NAO-ALEGADO")
        for x in inv["operacoes"]:
            self.assertEqual(x["executada"], "NAO-ALEGADO")
        chk.scan_numbers(inv)  # nenhum numero (porta) fora da allowlist

    def test_presenca_false_tambem_reprova(self):
        inv = copy.deepcopy(m.build_inventory())
        inv["superficies"][0]["presenca"] = False
        with self.assertRaises(chk.Fail):
            chk.check(inv, "")

    def test_conexao_false_tambem_reprova(self):
        inv = copy.deepcopy(m.build_inventory())
        inv["opcoes"][0]["conexao"] = False
        with self.assertRaises(chk.Fail):
            chk.check(inv, "")

    def test_porta_preenchida_reprova(self):
        inv = copy.deepcopy(m.build_inventory())
        inv["superficies"][2]["porta"] = "preenchida"
        with self.assertRaises(chk.Fail):
            chk.check(inv, "")

    def test_conjuntos_canonicos_ordenados(self):
        inv, _ = load(LAB / "inventario.json")
        self.assertEqual([s["nome"] for s in inv["superficies"]],
                         [n for n, _ in m.SUPERFICIES])
        self.assertEqual([x["nome"] for x in inv["opcoes"]], m.OPCOES)
        self.assertEqual([x["nome"] for x in inv["operacoes"]], m.OPERACOES)
        self.assertEqual([x["nome"] for x in inv["consumidores"]],
                         m.CONSUMIDORES)

    def test_cobertura_recomputada(self):
        inv, _ = load(LAB / "inventario.json")
        self.assertEqual(inv["cobertura"], 59)
        self.assertEqual(inv["cobertura"], m.cobertura(inv))
        inv["cobertura"] += 1
        with self.assertRaises(chk.Fail):
            chk.check(inv, "")

    def test_travamento_sem_ok_forjado(self):
        inv = copy.deepcopy(m.build_inventory())
        inv["travamento"]["acao_nomeada"] = "conectar"
        with self.assertRaises(chk.Fail):
            chk.check(inv, "")

    def run_cli(self, arg):
        return subprocess.run(
            [sys.executable, "-B", str(LAB / "socket16_check.py"), str(arg)],
            capture_output=True, text=True)

    def test_cli_pass(self):
        r = self.run_cli(LAB / "inventario.json")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("PASS BLOCKED", r.stdout)

    def test_cli_fail_rc1(self):
        r = self.run_cli(LAB / "fixtures/fail_conexao_true.json")
        self.assertEqual(r.returncode, 1)

    def test_cli_ausente_fail_closed(self):
        self.assertEqual(self.run_cli(LAB / "nao-existe.json").returncode, 1)

    def test_cli_vazio_e_invalido(self):
        with tempfile.TemporaryDirectory() as td:
            for nome, conteudo in [("vazio.json", ""), ("ruim.json", "{oops"),
                                   ("lista.json", "[]")]:
                p = Path(td) / nome
                p.write_text(conteudo)
                with self.subTest(nome=nome):
                    self.assertEqual(self.run_cli(p).returncode, 1)

    def test_cli_chave_duplicada(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "dup.json"
            p.write_text('{"verdict": "BLOCKED", "verdict": "PASS"}')
            self.assertEqual(self.run_cli(p).returncode, 1)

    def test_scan_so_lane_sem_vazamento_sem_pyc(self):
        ip = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b")
        home = "/" + "home" + "/"
        cache = "__pyc" + "ache__"
        arquivos = sorted(p for p in LAB.rglob("*") if p.is_file())
        arquivos += [ROOT / "docs/swarm/w16-73-socket16.md", Path(__file__)]
        self.assertGreaterEqual(len(arquivos), 12)
        for p in arquivos:
            self.assertNotIn(cache, str(p))
            self.assertNotEqual(p.suffix, ".pyc")
            texto = p.read_text(encoding="utf-8", errors="strict")
            self.assertIsNone(ip.search(texto), f"IP em {p}")
            self.assertNotIn(home, texto, f"caminho-home em {p}")

    def test_doc_e_readme_travas(self):
        for p in [ROOT / "docs/swarm/w16-73-socket16.md", LAB / "README.md"]:
            texto = p.read_text(encoding="utf-8")
            for termo in ["NAO-FLASHABLE", "HW=0", "authorizes=false",
                          "54/190"]:
                self.assertIn(termo, texto, f"{termo} ausente em {p.name}")


if __name__ == "__main__":
    unittest.main()
