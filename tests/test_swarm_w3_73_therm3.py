"""Testes w3-73-therm3 v2: reconciliacao crit fail-closed (>=12)."""
import copy
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "lab/swarm/w3-73-therm3"
CHECKER = LAB / "check_crit_reconcile.py"
spec = importlib.util.spec_from_file_location("check_crit_reconcile", CHECKER)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

# fixture -> (ok, codigos que tem de aparecer nos erros)
FIXTURES = {
    "01-atual-reconciliado.json": (True, ()),
    "02-desenho-sintetico.json": (True, ()),
    "03-adota-placeholder.json": (False, ("CRIT_PLACEHOLDER_ADOTADO",
                                           "CRIT_ACIMA_VIVO")),
    "04-flip-gate-sintetico.json": (False, ("FLIP_SEM_GATE",
                                            "ATIVO_NAO_AUTORIZADO")),
    "05-flip-gate-textual-completo.json": (False,
                                           ("FLIP_NAO_AUTORIZADO",)),
    "06-bool-nao-e-int.json": (False, ("CANAL_DIVERGENTE",
                                       "FLIP_INVALIDO", "VIVO_INVALIDO")),
    "07-status-invalido-implicito.json": (False, ("LVTS_STATUS_INVALIDO",
                                                  "ZONA_STATUS_INVALIDO")),
    "08-vivo-reescrito-contagem-fecha.json": (False, ("VIVO_DIVERGENTE",)),
    "09-zona-duplicada.json": (False, ("ZONA_DUPLICADA",
                                       "ZONAS_QUANTIDADE")),
    "10-chave-desconhecida-proibida.json": (False, ("CHAVE_PROIBIDA",
                                                    "CHAVE_DESCONHECIDA")),
    "11-crit-baixo-adotado-sem-prova.json": (False,
                                             ("CRIT_ADOTADO_SEM_PROVA",
                                              "CRIT_ADOTADO_DIVERGE")),
    "12-cooling-negativo.json": (False, ("COOLING_MAPS_INVALIDO",)),
    "13-cooling-string.json": (False, ("COOLING_MAPS_INVALIDO",)),
    "14-cooling-map-sem-prova.json": (False, ("COOLER_SEM_PROVA",)),
    "15-polling-passivo-maior.json": (False, ("POLLING_PASSIVO_MAIOR",)),
    "16-envelope-flashable-string.json": (False, ("ALEGACAO_PROIBIDA",
                                                  "IDENTIDADE_INVALIDA")),
    "17-evidencia-mock-desenho.json": (False, ("FLIP_SEM_GATE",)),
    "18-histerese-e-origem.json": (False, ("HISTERESE_INVALIDA",
                                           "PLACEHOLDER_MASCARADO")),
    "19-vivo-crit-maps-polling-divergente.json": (False,
                                                  ("VIVO_DIVERGENTE",)),
    "20-bundle-vazio.json": (False, ("SCHEMA_INVALIDO", "ZONA_AUSENTE")),
    "21-gate-em-sintetico.json": (False, ("GATE_EM_SINTETICO",)),
    "22-prova-ambigua-ok-string.json": (False, ("EVIDENCIA_SEM_OK",
                                                "PROVA_OK_INVALIDO")),
}


def fixture(nome):
    return json.loads((LAB / "fixtures" / nome).read_text())


def codigos(r):
    return " | ".join(r["erros"])


class FixturesTest(unittest.TestCase):
    def test_todas_fixtures(self):
        self.assertGreaterEqual(len(FIXTURES), 12)
        no_disco = {p.name for p in (LAB / "fixtures").glob("*.json")}
        self.assertEqual(no_disco, set(FIXTURES))
        for nome, (ok, codigos_esperados) in FIXTURES.items():
            with self.subTest(fixture=nome):
                r = mod.verificar(fixture(nome))
                self.assertEqual(r["ok"], ok, r["erros"])
                self.assertIs(r["authorizes_flip"], False)
                self.assertIs(r["flashable"], False)
                self.assertTrue(r["flip_blockers"])
                for cod in codigos_esperados:
                    self.assertIn(cod, codigos(r))

    def test_atual_delta_e_avisos(self):
        r = mod.verificar(fixture("01-atual-reconciliado.json"))
        self.assertTrue(r["ok"], r["erros"])
        self.assertEqual(r["delta_crit_mc"], 6000)
        self.assertFalse(r["gate_completo"])
        for aviso in ("CRIT_PLACEHOLDER_DORMENTE",
                      "COOLING_MAPS_ZERO_AMBOS", "POLLING_DORMENTE",
                      "RECONCILIADO_SEM_FLIP"):
            self.assertTrue(any(aviso in a for a in r["avisos"]), aviso)
        for blocker in ("lvts_disabled", "crit_placeholder_125000",
                        "cooling_maps_zero", "polling_nao_medido"):
            self.assertIn(blocker, r["flip_blockers"])

    def test_atual_canonico_igual_fixture01(self):
        canonico = json.loads((LAB / "atual-reconciliado.json").read_text())
        self.assertEqual(canonico, fixture("01-atual-reconciliado.json"))
        self.assertTrue(mod.verificar(canonico)["ok"])

    def test_desenho_sintetico_nao_abre_gate(self):
        r = mod.verificar(fixture("02-desenho-sintetico.json"))
        self.assertTrue(r["ok"], r["erros"])
        self.assertFalse(r["gate_completo"])
        self.assertIn("desenho_sintetico_nao_e_retrato_do_rodin",
                      r["flip_blockers"])

    def test_gate_textual_completo_nao_autoriza(self):
        r = mod.verificar(fixture("05-flip-gate-textual-completo.json"))
        self.assertTrue(r["gate_completo"])
        self.assertFalse(r["ok"])
        self.assertIs(r["authorizes_flip"], False)


class MutacoesTest(unittest.TestCase):
    def setUp(self):
        self.base = fixture("01-atual-reconciliado.json")

    def mutado(self, fn):
        m = copy.deepcopy(self.base)
        fn(m)
        return mod.verificar(m)

    def test_canal_trocado(self):
        r = self.mutado(lambda m: m["offline"]["zonas"][0].update(canal=1))
        self.assertIn("CANAL_DIVERGENTE", codigos(r))

    def test_contagem_quebrada(self):
        r = self.mutado(lambda m: m["vivo"].update(zonas_registradas=18))
        self.assertIn("CONTAGEM_VIVO", codigos(r))
        self.assertIn("VIVO_DIVERGENTE", codigos(r))

    def test_crit_acima_vivo_sem_prova(self):
        r = self.mutado(lambda m: m["decisao"].update(crit_adotado_mc=121000))
        self.assertIn("CRIT_ACIMA_VIVO", codigos(r))

    def test_zona_desconhecida_e_ausente(self):
        r = self.mutado(
            lambda m: m["offline"]["zonas"][0].update(nome="npu-thermal"))
        self.assertIn("ZONA_DESCONHECIDA", codigos(r))
        self.assertIn("ZONA_AUSENTE", codigos(r))

    def test_polling_zero_com_zona_okay(self):
        def fn(m):
            m["offline"]["zonas"][0]["status"] = "okay"
            m["offline"]["polling_delay_ms"] = 0
            m["offline"]["passive_delay_ms"] = 0
        self.assertIn("POLLING_ZERO_ATIVO", codigos(self.mutado(fn)))

    def test_evidencia_sem_referencia_nao_conta(self):
        def fn(m):
            for k in m["gate"]:
                m["gate"][k] = {"ok": True,
                                "evidencia": "medi no aparelho e confirmei"}
            m["decisao"]["flip"] = True
        r = self.mutado(fn)
        self.assertFalse(r["gate_completo"])
        self.assertIn("FLIP_SEM_GATE", codigos(r))

    def test_evidencia_com_metacaractere_nao_conta(self):
        def fn(m):
            for k in m["gate"]:
                m["gate"][k] = {"ok": True,
                                "evidencia": "registro 2026 ../x.md; rm 1"}
            m["decisao"]["flip"] = True
        self.assertFalse(self.mutado(fn)["gate_completo"])

    def test_lixo_nao_explode_e_falha(self):
        for lixo in (None, [], "x", 42, {"offline": []},
                      {"offline": {"zonas": [None, 1, "z"]}},
                      {"gate": {"canal_lvts_verificado": []}}):
            with self.subTest(lixo=repr(lixo)):
                r = mod.verificar(lixo)
                self.assertFalse(r["ok"])
                self.assertIs(r["authorizes_flip"], False)

    def test_v1_sem_envelope_falha(self):
        m = {k: self.base[k]
             for k in ("offline", "vivo", "decisao", "gate")}
        r = mod.verificar(m)
        self.assertFalse(r["ok"])
        self.assertIn("SCHEMA_INVALIDO", codigos(r))


class CliTest(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, "-B", str(CHECKER), *args],
            capture_output=True, text=True, timeout=30)

    def test_exit_0_1_2(self):
        ok = self.run_cli(str(LAB / "atual-reconciliado.json"))
        self.assertEqual(ok.returncode, 0, ok.stderr)
        self.assertIn("NAO-FLASHABLE", ok.stdout)
        fail = self.run_cli(str(LAB / "fixtures/03-adota-placeholder.json"))
        self.assertEqual(fail.returncode, 1)
        self.assertIn("FAIL (fail-closed)", fail.stdout)
        self.assertEqual(self.run_cli("/nao/existe.json").returncode, 2)

    def test_json_saida_authorizes_false(self):
        p = self.run_cli(str(LAB / "atual-reconciliado.json"), "--json")
        r = json.loads(p.stdout)
        self.assertTrue(r["ok"])
        self.assertIs(r["authorizes_flip"], False)
        self.assertEqual(r["delta_crit_mc"], 6000)

    def test_chave_duplicada_e_nan_exit2(self):
        with tempfile.TemporaryDirectory() as d:
            dup = Path(d) / "dup.json"
            dup.write_text('{"schema": "a", "schema": "b"}')
            self.assertEqual(self.run_cli(str(dup)).returncode, 2)
            nan = Path(d) / "nan.json"
            nan.write_text('{"x": NaN}')
            self.assertEqual(self.run_cli(str(nan)).returncode, 2)
            grande = Path(d) / "grande.json"
            grande.write_text('{"x": "' + "a" * (mod.MAX_BYTES + 1) + '"}')
            self.assertEqual(self.run_cli(str(grande)).returncode, 2)


class DocTest(unittest.TestCase):
    def test_doc_e_readme_declaram_trava(self):
        doc = (ROOT / "docs/swarm/w3-73-therm3.md").read_text()
        readme = (LAB / "README.md").read_text()
        for texto in (doc, readme):
            self.assertIn("NAO-FLASHABLE", texto)
            self.assertIn("authorizes_flip", texto)
        for termo in ("125000", "119000", "+6000", "17+29+11=57",
                      "test_swarm_w3_73_therm3"):
            self.assertIn(termo, doc)


if __name__ == "__main__":
    unittest.main()
