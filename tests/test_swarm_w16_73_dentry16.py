"""Testes da lane w16-73-dentry16 (somente esta lane, offline).

Presenca null, nenhum hit alegado, BLOCKED/NAO-FLASHABLE/HW=0/
authorizes=false, placar 54/190. Fixtures fail devem reprovar no
checker fail-closed; a pass deve aprovar.
"""
import copy, importlib.util, json, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab" / "swarm" / "w16-73-dentry16"


def load(name):
    spec = importlib.util.spec_from_file_location(name, LANE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


model = load("dentry16_model")
check_mod = load("dentry16_check")


class TestDentry16(unittest.TestCase):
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
        for a in self.inv["caches"]:
            self.assertIsNone(a["presenca"])
        self.assertTrue(all(
            v is None for v in self.inv["configuracao"]["celulas"].values()))

    def test_nenhum_hit_alegado(self):
        for a in self.inv["caches"]:
            for k in ("hit", "miss", "entradas",
                      "tamanho_cache", "politica_shrinker",
                      "evidencia_ref"):
                self.assertIsNone(a[k], f"{a['nome']}.{k}")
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

    def test_hw_bool_e_um_reprovam(self):
        for v in (False, True, 1):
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
            inv["caches"][0]["presenca"] = v
            self.assertFails(inv)

    def test_cache_preenchido_reprova_em_qualquer_campo(self):
        for k, v in (("hit", 1000), ("hit", "1000"), ("hit", True),
                     ("miss", 10), ("entradas", 4096),
                     ("entradas", "4K"), ("tamanho_cache", 65536),
                     ("politica_shrinker", "agressiva")):
            inv = copy.deepcopy(self.inv)
            inv["caches"][0][k] = v
            self.assertFails(inv)

    def test_metrica_valor_e_medido_reprovam(self):
        for k, v in (("valor", 1), ("valor", "4K"), ("medido", True),
                     ("medido", False), ("unidade_confirmada", "entradas")):
            inv = copy.deepcopy(self.inv)
            inv["metricas"][0][k] = v
            self.assertFails(inv)

    def test_config_e_operacao_preenchidas_reprovam(self):
        inv = copy.deepcopy(self.inv)
        inv["configuracao"]["celulas"]["config_debug_dcache_candidato"] = "y"
        self.assertFails(inv)
        inv = copy.deepcopy(self.inv)
        inv["operacoes"]["celulas"]["lookup_candidato"] = True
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
        inv["caches"].pop()
        self.assertFails(inv)
        inv = copy.deepcopy(self.inv)
        inv["superficies"].reverse()
        self.assertFails(inv)

    def test_cobertura_e_recomputada(self):
        self.assertEqual(self.inv["cobertura"], model.cobertura(self.inv))
        inv = copy.deepcopy(self.inv)
        inv["cobertura"] += 1
        self.assertFails(inv)

    def test_travamento_sem_ok_reprova_flip(self):
        for k in ("flip_permitido", "ok_explicito_deivison",
                  "ler_cache_hw", "escrever_drop_caches", "executar_hw"):
            inv = copy.deepcopy(self.inv)
            inv["travamento"][k] = True
            self.assertFails(inv)

    def test_docs_declaram_bloqueio_e_sem_hit(self):
        doc = (ROOT / "docs" / "swarm" / "w16-73-dentry16.md").read_text(
            encoding="utf-8")
        for trecho in ("NAO-FLASHABLE", "authorizes=false", "54/190",
                       "Nenhum hit é alegado", "presença null"):
            self.assertIn(trecho, doc)

    def test_sem_pyc_na_lane(self):
        achados = [p for p in LANE.rglob("*")
                   if p.suffix == ".pyc" or p.name == "__pyc" + "ache__"]
        self.assertEqual(achados, [])


if __name__ == "__main__":
    unittest.main()
