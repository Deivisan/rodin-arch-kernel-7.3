import copy, json, re, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "lab/swarm/w16-73-net16"
sys.path.insert(0, str(LAB))
import net16_matriz as mz
import net16_model as m
import net16_check as chk


def load(p):
    raw = Path(p).read_text(encoding="utf-8")
    return json.loads(raw), raw


class TestNet16(unittest.TestCase):
    def test_pass_bloqueado(self):
        inv, raw = load(LAB / "fixtures/pass_bloqueado.json")
        self.assertEqual(chk.check(inv, raw), m.cobertura(inv))

    def test_inventario_igual_ao_modelo(self):
        inv, _ = load(LAB / "inventario.json")
        self.assertEqual(inv, m.build_inventory())

    def test_matriz_espelho_modelo(self):
        self.assertEqual(m.SUPERFICIES, mz.SUPERFICIES)
        self.assertEqual(m.SUBSISTEMAS, mz.SUBSISTEMAS)
        self.assertEqual(m.FILAS, mz.FILAS)
        self.assertEqual(m.METRICAS, mz.METRICAS)
        self.assertEqual(m.CONFIG_CELULAS, mz.CONFIG_CELULAS)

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
            self.assertIsNone(s["legivel"])
            self.assertIsNone(s["formato_confirmado"])
        for v in inv["subsistemas"]:
            self.assertIsNone(v["presenca"])
            self.assertIsNone(v["instancias"])
        for t in inv["filas"]:
            self.assertIsNone(t["presenca"])
            self.assertIsNone(t["pendente"])
        self.assertTrue(all(v is None for v in
                            inv["configuracao"]["celulas"].values()))

    def test_nenhum_trafego_alegado(self):
        inv, _ = load(LAB / "inventario.json")
        for x in inv["metricas"]:
            self.assertIsNone(x["valor"])
            self.assertIsNone(x["unidade_confirmada"])
            self.assertEqual(x["medido"], "NAO-ALEGADO")
        thr = [x for x in inv["metricas"]
               if x["nome"].startswith("throughput_")]
        self.assertEqual(len(thr), 2)
        for s in inv["superficies"] + inv["subsistemas"] + inv["filas"]:
            self.assertEqual(s["medido"], "NAO-ALEGADO")
        self.assertEqual(inv["operacoes"]["executado"], "NAO-ALEGADO")
        chk.scan_numbers(inv)  # nenhum numero fora da allowlist

    def test_presenca_false_tambem_reprova(self):
        # ausencia alegada sem fonte e tao proibida quanto presenca
        inv = copy.deepcopy(m.build_inventory())
        inv["subsistemas"][0]["presenca"] = False
        with self.assertRaises(chk.Fail):
            chk.check(inv, "")

    def test_medido_false_tambem_reprova(self):
        inv = copy.deepcopy(m.build_inventory())
        inv["metricas"][0]["medido"] = False
        with self.assertRaises(chk.Fail):
            chk.check(inv, "")

    def test_trafego_numero_reprova(self):
        inv = copy.deepcopy(m.build_inventory())
        inv["metricas"][0]["valor"] = 1
        with self.assertRaises(chk.Fail):
            chk.check(inv, "")

    def test_conjuntos_canonicos_ordenados(self):
        inv, _ = load(LAB / "inventario.json")
        self.assertEqual([s["nome"] for s in inv["superficies"]],
                         [n for n, _ in m.SUPERFICIES])
        self.assertEqual([v["nome"] for v in inv["subsistemas"]],
                         m.SUBSISTEMAS)
        self.assertEqual([t["nome"] for t in inv["filas"]], m.FILAS)
        self.assertEqual([x["nome"] for x in inv["metricas"]], m.METRICAS)

    def test_cobertura_recomputada(self):
        inv, _ = load(LAB / "inventario.json")
        self.assertEqual(inv["cobertura"], 76)
        self.assertEqual(inv["cobertura"], m.cobertura(inv))
        inv["cobertura"] += 1
        with self.assertRaises(chk.Fail):
            chk.check(inv, "")

    def test_travamento_sem_ok_forjado(self):
        inv = copy.deepcopy(m.build_inventory())
        inv["travamento"]["acao_nomeada"] = "ler_rede"
        with self.assertRaises(chk.Fail):
            chk.check(inv, "")

    def run_cli(self, arg):
        return subprocess.run(
            [sys.executable, "-B", str(LAB / "net16_check.py"), str(arg)],
            capture_output=True, text=True)

    def test_cli_pass(self):
        r = self.run_cli(LAB / "inventario.json")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("PASS BLOCKED", r.stdout)

    def test_cli_fail_rc1(self):
        r = self.run_cli(LAB / "fixtures/fail_trafego_numero.json")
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
        # escopo estreito: somente arquivos desta lane, nada de varrer repo
        ip = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b")
        mac = re.compile(r"\b(?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}\b")
        home = "/" + "home" + "/"
        cache = "__pyc" + "ache__"
        arquivos = sorted(p for p in LAB.rglob("*") if p.is_file())
        arquivos += [ROOT / "docs/swarm/w16-73-net16.md", Path(__file__)]
        self.assertGreaterEqual(len(arquivos), 12)
        for p in arquivos:
            self.assertNotIn(cache, str(p))
            self.assertNotEqual(p.suffix, ".pyc")
            texto = p.read_text(encoding="utf-8", errors="strict")
            self.assertIsNone(ip.search(texto), f"IP em {p}")
            self.assertIsNone(mac.search(texto), f"MAC em {p}")
            self.assertNotIn(home, texto, f"caminho-home em {p}")

    def test_doc_e_readme_travas(self):
        for p in [ROOT / "docs/swarm/w16-73-net16.md", LAB / "README.md"]:
            texto = p.read_text(encoding="utf-8")
            for termo in ["NAO-FLASHABLE", "HW=0", "authorizes=false",
                          "54/190"]:
                self.assertIn(termo, texto, f"{termo} ausente em {p.name}")


if __name__ == "__main__":
    unittest.main()
