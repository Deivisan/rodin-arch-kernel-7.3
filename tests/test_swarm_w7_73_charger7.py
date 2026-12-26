"""Testes w7-73-charger7: arbitragem charger<->gauge (offline, HW=0)."""
import copy
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w7-73-charger7"
sys.path.insert(0, str(LANE))
import charger7_check as check  # noqa: E402
import charger7_model as model  # noqa: E402

PASS = LANE / "fixtures/pass-arbitragem-offline.json"
HOME = "/ho" + "me/"
RE_IP = re.compile(r"\b100\.\d{1,3}\.\d{1,3}\.\d{1,3}\b")


def plano():
    return json.loads(PASS.read_text(encoding="utf-8"))


def cli(alvo):
    return subprocess.run(
        [sys.executable, "-B", str(LANE / "charger7_check.py"), str(alvo)],
        capture_output=True, text=True)


class Charger7Test(unittest.TestCase):
    def test_pass_teto_carga_proibida(self):
        r = cli(PASS)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        saida = json.loads(r.stdout)
        self.assertEqual(saida["veredito"], model.TETO)
        self.assertIs(saida["authorizes"], False)
        self.assertIs(saida["carga_autorizada"], False)
        self.assertEqual(saida["prova_hw"], 0)

    def test_fixtures_negativas_todas_bloqueiam(self):
        fails = sorted((LANE / "fixtures").glob("*-fail.json"))
        self.assertGreaterEqual(len(fails), 12)
        for f in fails:
            with self.subTest(fixture=f.name):
                r = cli(f)
                self.assertEqual(r.returncode, 1, r.stdout)
                saida = json.loads(r.stdout)
                self.assertEqual(saida["veredito"], model.BLOQUEADO)
                self.assertTrue(saida["bloqueadores"])
                self.assertIs(saida["authorizes"], False)

    def test_arquivo_ausente_rc2(self):
        self.assertEqual(cli(LANE / "fixtures/nao-existe.json").returncode, 2)

    def test_json_malformado_rc2(self):
        alvo = LANE / "fixtures/pass-arbitragem-offline.json"
        import tempfile
        with tempfile.NamedTemporaryFile(
                "w", suffix=".json", delete=False) as tmp:
            tmp.write("{quebrado")
            nome = tmp.name
        try:
            self.assertEqual(cli(nome).returncode, 2)
        finally:
            Path(nome).unlink()
        self.assertTrue(alvo.exists())

    def test_sem_argumento_rc2(self):
        r = subprocess.run([sys.executable, "-B",
                            str(LANE / "charger7_check.py")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)

    def test_veto_desconhecido_veta(self):
        d = plano()
        self.assertEqual(d["decisao"]["veto_vigente"], "temp_fora_da_janela")
        self.assertEqual(check.validar(d), [])

    def test_todos_vetos_inativos_ainda_proibido(self):
        d = plano()
        for v in d["vetos"]:
            v["estado"] = "inativo"
        d["decisao"]["veto_vigente"] = "nenhum"
        self.assertEqual(check.validar(d), [])
        d["decisao"]["terminacao"] = "permitida"
        self.assertIn("terminacao-nao-proibida", check.validar(d))

    def test_veto_ativo_menor_prioridade_vigora(self):
        d = plano()
        for v in d["vetos"]:
            v["estado"] = "inativo"
        d["vetos"][4]["estado"] = "ativo"  # soc_abaixo_de_full, prio 5
        d["decisao"]["veto_vigente"] = "soc_abaixo_de_full"
        self.assertEqual(check.validar(d), [])
        d["decisao"]["veto_vigente"] = "nenhum"
        self.assertTrue(any(x.startswith("veto-vigente-errado")
                            for x in check.validar(d)))

    def test_stale_e_implausivel_bloqueiam(self):
        d = plano()
        d["telemetria"][5]["idade_s"] = 999
        self.assertIn("telemetria-stale:soc", check.validar(d))
        d = plano()
        d["telemetria"][5]["plausivel"] = "sim"
        self.assertIn("telemetria-implausivel:soc", check.validar(d))

    def test_bool_nao_e_inteiro(self):
        d = plano()
        d["prova_hw"] = False
        self.assertIn("prova-hw-nao-zero", check.validar(d))
        d = plano()
        d["authorizes"] = 0
        self.assertIn("authorizes-nao-false-estrito", check.validar(d))

    def test_campo_extra_e_token_bloqueiam(self):
        d = plano()
        d["vetos"][0]["limite_c"] = 45
        self.assertIn("veto-chaves-divergentes", check.validar(d))
        d = plano()
        d["decisao"]["lacuna"] = "executar MODPRÓBE no modulo"
        self.assertTrue(any(x.startswith("token-execucao")
                            for x in check.validar(d)))

    def test_plano_vazio_e_tipos_errados(self):
        self.assertTrue(check.validar({}))
        self.assertEqual(check.validar([]), ["plano-nao-e-objeto"])
        self.assertEqual(check.validar("x"), ["plano-nao-e-objeto"])
        d = plano()
        d["telemetria"] = None
        self.assertTrue(check.validar(d))

    def test_copia_profunda_nao_muta_pass(self):
        d = copy.deepcopy(plano())
        d["authorizes"] = True
        self.assertEqual(check.validar(plano()), [])

    def test_doc_e_sem_identificador_proibido(self):
        doc = (ROOT / "docs/swarm/w7-73-charger7.md").read_text(
            encoding="utf-8")
        for termo in ("NAO-FLASHABLE", "authorizes=false", "bq28z610",
                      "prova_hw=0", "NO_GO_LOAD"):
            self.assertIn(termo, doc)
        for f in list(LANE.rglob("*")) + [ROOT / "docs/swarm/w7-73-charger7.md", Path(__file__)]:
            if f.is_file() and f.suffix in (".py", ".md", ".json", ".sh"):
                texto = f.read_text(encoding="utf-8")
                self.assertNotIn(HOME, texto, str(f))
                self.assertIsNone(RE_IP.search(texto), str(f))

    def test_modulos_prefixados_unicos(self):
        modulos = sorted(p.name for p in LANE.glob("*.py"))
        self.assertEqual(modulos,
                         ["charger7_check.py", "charger7_model.py"])


if __name__ == "__main__":
    unittest.main()
