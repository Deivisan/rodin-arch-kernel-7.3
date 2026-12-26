import copy
import importlib.util
import json
import pathlib
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w9-73-pmu9"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, LANE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


mod = _load("pmu9_checker")
modelo = _load("pmu9_modelo")


def aplicar(bundle, mut):
    partes = mut["caminho"].split(".")
    alvo = bundle
    for p in partes[:-1]:
        alvo = alvo[int(p)] if isinstance(alvo, list) else alvo[p]
    ultimo = partes[-1]
    if mut["op"] == "del":
        if isinstance(alvo, list):
            del alvo[int(ultimo)]
        else:
            del alvo[ultimo]
    else:
        if isinstance(alvo, list):
            alvo[int(ultimo)] = mut["valor"]
        else:
            alvo[ultimo] = mut["valor"]
    return bundle


class Pmu9(unittest.TestCase):
    def test_bundle_pass_no_go(self):
        self.assertEqual(mod.check(mod.load_bundle()), [])

    def test_todos_docs_nao_flashable(self):
        for doc in mod.load_bundle().values():
            self.assertIs(doc["authorizes_flash"], False)
            self.assertIs(doc["authorizes_probe"], False)
            self.assertIs(doc["authorizes_write"], False)
            self.assertIs(doc["flashable"], False)
            self.assertEqual(doc["rotulo"], "NAO-FLASHABLE")
            self.assertEqual(doc["veredito"], "NO_GO_PMU9")
            self.assertIs(type(doc["prova_hw"]), int)
            self.assertEqual(doc["prova_hw"], 0)
            self.assertEqual((doc["lane"], doc["kernel"], doc["soc"]),
                             ("w9-73-pmu9", "7.3", "MT6899"))

    def test_baixar_paranoid_e_its_nunca_permitidos(self):
        for doc in mod.load_bundle().values():
            self.assertIs(doc["baixar_paranoid_permitido"], False)
            self.assertIs(doc["its_usado"], False)

    def test_paranoid_atual_e_recomendado_null(self):
        p = mod.load_bundle()["paranoid"]
        self.assertIsNone(p["paranoid_atual_rodin"])
        self.assertIsNone(p["paranoid_recomendado"])

    def test_niveis_taxonomia_e_ordinal(self):
        niveis = mod.load_bundle()["paranoid"]["niveis"]
        self.assertEqual([(n["nivel"], n["escopo_generico"]) for n in niveis],
                         modelo.NIVEIS_PARANOID)
        for n in niveis:
            self.assertEqual(n["restricao_ordinal"],
                             modelo.restricao_ordinal(n["nivel"]))
            self.assertIs(n["afirmado_para_rodin"], False)
            self.assertIs(n["aplicado"], False)

    def test_restricao_ordinal_modelo(self):
        self.assertEqual([modelo.restricao_ordinal(n) for n in (-1, 0, 1, 2)],
                         [0, 1, 2, 3])
        self.assertIsNone(modelo.restricao_ordinal(3))
        self.assertIsNone(modelo.restricao_ordinal(True))
        self.assertIsNone(modelo.restricao_ordinal("2"))
        self.assertTrue(modelo.nivel_valido(2, modelo.NIVEIS_PARANOID[3][1]))
        self.assertFalse(modelo.nivel_valido(2, "inventado"))

    def test_eventos_tudo_null_sem_its(self):
        e = mod.load_bundle()["eventos"]
        for k in ("pmu_tipo_rodin", "pmu_presente_rodin",
                  "num_contadores_rodin", "overflow_irq_rodin",
                  "its_presente_rodin", "spe_presente_rodin",
                  "evento_selecionado"):
            self.assertIsNone(e[k], k)
        self.assertEqual([x["codigo"] for x in e["eventos"]],
                         modelo.EVENTOS_GENERICOS)
        for x in e["eventos"]:
            self.assertIsNone(x["codigo_evento_rodin"])
            self.assertIsNone(x["disponivel_rodin"])
            self.assertIsNone(x["contagem_rodin"])
            self.assertIs(x["provado_rodin"], False)
            self.assertIs(x["selecionado"], False)

    def test_proibicoes_completas_bloqueadas(self):
        acoes = mod.load_bundle()["proibicoes"]["acoes_proibidas"]
        self.assertGreaterEqual(len(acoes), 12)
        self.assertEqual([a["codigo"] for a in acoes], modelo.PROIBIDAS)
        for a in acoes:
            self.assertIs(a["bloqueada"], True)
        cod = {a["codigo"] for a in acoes}
        for esperado in ("BAIXAR_PARANOID_SEM_PROVA", "USAR_ITS_SEM_PROVA",
                         "AFIRMAR_ITS_PRESENTE_RODIN",
                         "PERF_EVENT_OPEN_PROBE"):
            self.assertIn(esperado, cod)

    def test_fixtures_negativas_todas_fail(self):
        fixtures = sorted((LANE / "fixtures").glob("*.json"))
        self.assertGreaterEqual(len(fixtures), 12)
        for fx_path in fixtures:
            fx = json.loads(fx_path.read_text())
            self.assertIs(fx["authorizes_flash"], False)
            bundle = aplicar(copy.deepcopy(mod.load_bundle()), fx["mutacao"])
            errs = mod.check(bundle)
            self.assertIn(fx["codigo_esperado"], errs,
                          f"{fx_path.name}: {errs}")

    def test_campo_extra_fail_closed(self):
        bundle = copy.deepcopy(mod.load_bundle())
        bundle["eventos"]["extra"] = 1
        self.assertIn("CHAVES_EVENTOS", mod.check(bundle))

    def test_bundle_incompleto_fail_closed(self):
        self.assertEqual(mod.check({}), ["BUNDLE_INVALIDO"])
        self.assertEqual(mod.check(None), ["BUNDLE_INVALIDO"])

    def test_checker_cli_pass_no_go(self):
        r = subprocess.run([sys.executable, "-B",
                            str(LANE / "pmu9_checker.py")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        out = json.loads(r.stdout)
        self.assertEqual(out["result"], "PASS_NO_GO")
        self.assertIs(out["authorizes_flash"], False)
        self.assertIs(out["pmu_rodin_proven"], False)
        self.assertIs(out["its_usado"], False)
        self.assertEqual(out["prova_hw"], 0)

    def test_doc_lane_existe_e_nao_flashable(self):
        doc = (ROOT / "docs/swarm/w9-73-pmu9.md").read_text()
        self.assertIn("NAO-FLASHABLE", doc)
        self.assertIn("NO_GO_PMU9", doc)
        self.assertIn("authorizes_flash=false", doc)
        self.assertIn("prova_hw=0", doc)


if __name__ == "__main__":
    unittest.main()
