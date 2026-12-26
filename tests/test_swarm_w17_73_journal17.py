"""Testes da lane w17-73-journal17 (somente esta lane, offline).

Presenca null, nenhum replay alegado, BLOCKED/NAO-FLASHABLE/HW=0/
authorizes=false, placar 54/190. Fixtures fail devem reprovar no
checker fail-closed; a pass deve aprovar.
"""
import copy, importlib.util, json, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab" / "swarm" / "w17-73-journal17"


def load(name):
    spec = importlib.util.spec_from_file_location(name, LANE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


model = load("journal17_modelo")
check_mod = load("journal17_checker")


class TestJournal17(unittest.TestCase):
    def setUp(self):
        self.inv = model.build_inventory()

    def assertFails(self, inv):
        with self.assertRaises(check_mod.Fail):
            check_mod.check(inv, json.dumps(inv))

    def test_inventario_canonico_passa(self):
        self.assertTrue(check_mod.check(
            self.inv, json.dumps(self.inv)))

    def test_inventario_json_em_disco_passa(self):
        raw = (LANE / "inventario.json").read_text(encoding="utf-8")
        self.assertTrue(check_mod.check(json.loads(raw), raw))
        self.assertEqual(json.loads(raw), self.inv)

    def test_bloqueio_e_placar_pinados(self):
        self.assertEqual(self.inv["verdict"], "BLOCKED")
        self.assertEqual(self.inv["flashable"], "NAO-FLASHABLE")
        self.assertEqual(self.inv["hw_percent"], 0)
        self.assertIs(self.inv["authorizes"], False)
        self.assertEqual(self.inv["placar"], {"provados": 54, "total": 190})

    def test_presenca_null_em_tudo(self):
        for s in self.inv["superficies"]:
            self.assertIsNone(s["presenca"])
            self.assertEqual(s["medido"], "NAO-ALEGADO")
        for a in self.inv["transacoes"]:
            self.assertIsNone(a["presenca"])
        self.assertTrue(all(
            v is None for v in self.inv["configuracao"]["celulas"].values()))

    def test_nenhum_replay_alegado(self):
        for a in self.inv["transacoes"]:
            for k in ("sequencia", "tamanho_blocos", "modo_journal",
                      "evidencia_ref"):
                self.assertIsNone(a[k], f"{a['nome']}.{k}")
            self.assertEqual(a["replay"], "NAO-ALEGADO")
            self.assertEqual(a["medido"], "NAO-ALEGADO")
            self.assertEqual(a["estado"], "NAO-PROVADO")

    def test_metricas_e_operacoes_nao_alegadas(self):
        for x in self.inv["metricas"]:
            self.assertIsNone(x["valor"])
            self.assertEqual(x["medido"], "NAO-ALEGADO")
        self.assertEqual(self.inv["operacoes"]["executado"], "NAO-ALEGADO")
        self.assertTrue(all(
            v is None for v in self.inv["operacoes"]["celulas"].values()))

    def test_fixtures_em_quantidade_e_veredito(self):
        fixtures = sorted((LANE / "fixtures").glob("*.json"))
        self.assertGreaterEqual(len(fixtures), 12)
        for f in fixtures:
            raw = f.read_text(encoding="utf-8")
            if f.name.startswith("pass_"):
                self.assertTrue(check_mod.check(json.loads(raw), raw), f.name)
            else:
                self.assertTrue(f.name.startswith("fail_"), f.name)
                with self.assertRaises(check_mod.Fail, msg=f.name):
                    check_mod.check(json.loads(raw), raw)

    def test_authorizes_true_e_string_reprovam(self):
        for v in (True, "false", 0):
            inv = copy.deepcopy(self.inv)
            inv["authorizes"] = v
            self.assertFails(inv)

    def test_hw_bool_um_e_negativo_reprovam(self):
        for v in (False, True, 1, -1):
            inv = copy.deepcopy(self.inv)
            inv["hw_percent"] = v
            self.assertFails(inv)

    def test_placar_inflado_reprova(self):
        inv = copy.deepcopy(self.inv)
        inv["placar"]["provados"] = 55
        self.assertFails(inv)

    def test_presenca_true_e_false_reprovam(self):
        for v in (True, False):
            inv = copy.deepcopy(self.inv)
            inv["superficies"][0]["presenca"] = v
            self.assertFails(inv)
            inv = copy.deepcopy(self.inv)
            inv["transacoes"][0]["presenca"] = v
            self.assertFails(inv)

    def test_transacao_preenchida_reprova_em_qualquer_campo(self):
        for k, v in (("sequencia", 42), ("sequencia", "42"),
                     ("tamanho_blocos", 1024),
                     ("modo_journal", "ordered")):
            inv = copy.deepcopy(self.inv)
            inv["transacoes"][0][k] = v
            self.assertFails(inv)

    def test_replay_true_false_e_string_reprovam(self):
        # Nem "replay ocorreu" nem "replay nao ocorreu" tem fonte.
        for v in (True, False, "concluido", None):
            inv = copy.deepcopy(self.inv)
            inv["transacoes"][0]["replay"] = v
            self.assertFails(inv)

    def test_metrica_valor_e_medido_reprovam(self):
        for k, v in (("valor", 1), ("valor", "128M"), ("medido", True),
                     ("medido", False), ("unidade_confirmada", "blocos")):
            inv = copy.deepcopy(self.inv)
            inv["metricas"][0][k] = v
            self.assertFails(inv)

    def test_config_e_operacao_preenchidas_reprovam(self):
        inv = copy.deepcopy(self.inv)
        inv["configuracao"]["celulas"]["config_jbd2_candidato"] = "y"
        self.assertFails(inv)
        inv = copy.deepcopy(self.inv)
        inv["operacoes"]["celulas"]["replay_candidato"] = True
        self.assertFails(inv)
        for v in (True, False):
            inv = copy.deepcopy(self.inv)
            inv["operacoes"]["executado"] = v
            self.assertFails(inv)

    def test_chave_extra_e_remocao_reprovam(self):
        inv = copy.deepcopy(self.inv)
        inv["extra"] = None
        self.assertFails(inv)
        inv = copy.deepcopy(self.inv)
        inv["transacoes"].pop()
        self.assertFails(inv)
        inv = copy.deepcopy(self.inv)
        inv["superficies"].reverse()
        self.assertFails(inv)

    def test_cobertura_e_recomputada(self):
        self.assertEqual(self.inv["cobertura"], model.cobertura(self.inv))
        inv = copy.deepcopy(self.inv)
        inv["cobertura"] += 1
        self.assertFails(inv)

    def test_travamento_sem_ok_reprova_flip_e_replay(self):
        for k in ("flip_permitido", "ok_explicito_deivison",
                  "ler_journal_hw", "executar_replay", "executar_hw"):
            inv = copy.deepcopy(self.inv)
            inv["travamento"][k] = True
            self.assertFails(inv)

    def test_docs_declaram_bloqueio_e_sem_replay(self):
        doc = (ROOT / "docs" / "swarm" / "w17-73-journal17.md").read_text(
            encoding="utf-8")
        for trecho in ("NAO-FLASHABLE", "authorizes=false", "54/190",
                       "Nenhum replay é alegado", "presença null"):
            self.assertIn(trecho, doc)

    def test_sem_pyc_na_lane(self):
        achados = [p for p in LANE.rglob("*")
                   if p.suffix == ".pyc" or p.name == "__pyc" + "ache__"]
        self.assertEqual(achados, [])


if __name__ == "__main__":
    unittest.main()
