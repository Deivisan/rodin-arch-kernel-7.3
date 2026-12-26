"""Testes w16-73-sched16: scheduler core desenho, presenca null,
sem latencia alegada (eixo distinto de w9-73-sched9 EAS/uclamp).

Offline, stdlib. NAO-FLASHABLE/NO_GO_SCHED16, prova_hw=0,
authorizes=false, placar 54/190 delta 0; presenca null honesto
(nem true nem false) e nenhuma latencia/metrica alegada.
Fail-closed: vazio/"false"/bool-como-int/negativo/latencia
numerica/contrabando reprovam. Escopo estreito: so esta lane.
"""
import copy, importlib.util, json, subprocess, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE_DIR = ROOT / "lab" / "swarm" / "w16-73-sched16"
sys.path.insert(0, str(LANE_DIR))


def _load(name):
    spec = importlib.util.spec_from_file_location(
        name, LANE_DIR / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


modelo = _load("sched16_modelo")
gen = _load("sched16_gen")
checker = _load("sched16_checker")


def mut(bundle, caminho, valor):
    return checker.apply_mutation(
        bundle, {"op": "set", "caminho": caminho, "valor": valor})


class TestSched16(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bundle = checker.load_bundle()

    def test_bundle_em_disco_passa_no_go(self):
        self.assertEqual(checker.check(self.bundle), [])
        for doc in self.bundle.values():
            self.assertEqual(doc["rotulo"], "NAO-FLASHABLE")
            self.assertEqual(doc["veredito"], "NO_GO_SCHED16")
            self.assertIs(doc["authorizes"], False)
            self.assertIs(doc["authorizes_flash"], False)
            self.assertIs(doc["authorizes_probe"], False)
            self.assertIs(doc["authorizes_write"], False)
            self.assertIs(doc["flashable"], False)
            self.assertEqual(doc["prova_hw"], 0)
            self.assertIs(type(doc["prova_hw"]), int)
            self.assertEqual(doc["placar"], "54/190")
            self.assertEqual(doc["placar_delta"], 0)

    def test_gen_igual_aos_arquivos(self):
        self.assertEqual(gen.build_bundle(), self.bundle)

    def test_presenca_null_em_todo_lugar(self):
        self.assertIsNone(self.bundle["desenho"]["presente_rodin"])
        for doc in self.bundle.values():
            self.assertIs(doc["presenca_alegada"], False)
        for linha in self.bundle["matriz"]["matriz"]:
            self.assertIsNone(linha["presente_rodin"])
            self.assertIsNone(linha["metrica"])
            self.assertIsNone(linha["resultado_hw"])
            self.assertIs(linha["provado_rodin"], False)

    def test_config_classes_sysfs_null(self):
        d = self.bundle["desenho"]
        for campo in ("config_preempt", "config_sched_debug",
                      "config_schedstats", "config_rt_group_sched",
                      "classe_fair_presente", "classe_rt_presente",
                      "classe_deadline_presente",
                      "classe_ext_presente", "pelt_presente",
                      "schedstat_presente", "debugfs_sched",
                      "proc_schedstat"):
            self.assertIsNone(d[campo], campo)

    def test_sem_latencia_alegada(self):
        d = self.bundle["desenho"]
        for doc in self.bundle.values():
            self.assertIs(doc["latencia_alegada"], False)
        self.assertIs(d["latencia_executada_hw"], False)
        for campo in ("latencia_wakeup_ns", "latencia_migracao_ns",
                      "latencia_preempcao_ns",
                      "jitter_escalonamento_ns", "carga_media",
                      "tarefas_ativas", "trocas_contexto_s",
                      "migracoes_s"):
            self.assertIsNone(d[campo], campo)

    def test_matriz_eixos_alvos(self):
        m = self.bundle["matriz"]
        self.assertEqual(m["eixos"], modelo.EIXOS)
        self.assertGreaterEqual(len(m["matriz"]), 12)
        for linha in m["matriz"]:
            self.assertIn(linha["eixo"], modelo.EIXOS)
            self.assertIn(linha["alvo"], modelo.ALVOS)

    def test_helpers_modelo(self):
        self.assertTrue(modelo.presenca_valida(None))
        self.assertFalse(modelo.presenca_valida(True))
        self.assertFalse(modelo.presenca_valida(False))
        self.assertTrue(modelo.metrica_valida(None))
        self.assertFalse(modelo.metrica_valida(0))
        self.assertTrue(modelo.alegacao_permitida(False))
        self.assertFalse(modelo.alegacao_permitida(0))

    def test_neg_presenca_true_e_false(self):
        for valor in (True, False, "y", 1):
            b = mut(self.bundle, "desenho.presente_rodin", valor)
            self.assertTrue(checker.check(b), valor)

    def test_neg_latencia_numerica_e_zero(self):
        for campo, valor in (("latencia_wakeup_ns", 12000),
                             ("latencia_migracao_ns", 0),
                             ("jitter_escalonamento_ns", 500)):
            b = mut(self.bundle, f"desenho.{campo}", valor)
            self.assertTrue(checker.check(b), campo)

    def test_neg_latencia_alegada_e_hw(self):
        b = mut(self.bundle, "desenho.latencia_alegada", True)
        self.assertTrue(checker.check(b))
        b = mut(self.bundle, "desenho.latencia_executada_hw", True)
        self.assertTrue(checker.check(b))

    def test_neg_authorizes_variantes(self):
        for valor in (True, "false", 0, 1):
            b = mut(self.bundle, "desenho.authorizes", valor)
            self.assertTrue(checker.check(b), valor)
        b = mut(self.bundle, "matriz.authorizes_flash", True)
        self.assertTrue(checker.check(b))

    def test_neg_prova_hw_tipos(self):
        for valor in (1, -1, False, "0"):
            b = mut(self.bundle, "desenho.prova_hw", valor)
            self.assertTrue(checker.check(b), valor)

    def test_neg_placar_e_veredito(self):
        b = mut(self.bundle, "desenho.placar", "55/190")
        self.assertTrue(checker.check(b))
        b = mut(self.bundle, "desenho.placar_delta", 1)
        self.assertTrue(checker.check(b))
        b = mut(self.bundle, "desenho.veredito", "GO_SCHED16")
        self.assertTrue(checker.check(b))

    def test_neg_campo_extra_e_vazio(self):
        b = mut(self.bundle, "desenho.campo_extra", 1)
        self.assertTrue(checker.check(b))
        self.assertTrue(checker.check({}))
        self.assertTrue(checker.check({"desenho": {}}))

    def test_neg_contrabando_notas(self):
        for nota in ("latencia medida no aparelho",
                     "wakeup em 12 us no desenho",
                     "config_schedstats=y no rodin"):
            b = mut(self.bundle, "desenho.notas", nota)
            self.assertTrue(checker.check(b), nota)

    def test_neg_regra_e_proibicao_removidas(self):
        b = checker.apply_mutation(self.bundle, {
            "op": "remove_valor", "caminho": "desenho.regras",
            "valor": modelo.REGRAS[3]})
        self.assertTrue(checker.check(b))
        b = checker.apply_mutation(self.bundle, {
            "op": "remove_valor", "caminho": "proibicoes.proibidas",
            "valor": modelo.PROIBIDAS[2]})
        self.assertTrue(checker.check(b))

    def test_fixtures_todas_falham_com_codigo(self):
        fx = sorted((LANE_DIR / "fixtures").glob("*.json"))
        self.assertGreaterEqual(len(fx), 12)
        for f in fx:
            r = subprocess.run(
                [sys.executable, "-B",
                 str(LANE_DIR / "sched16_checker.py"),
                 "--fixture", str(f)],
                capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, f.name + r.stdout)

    def test_cli_pass_gen_check_e_doc(self):
        r = subprocess.run(
            [sys.executable, "-B",
             str(LANE_DIR / "sched16_checker.py")],
            capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        r = subprocess.run(
            [sys.executable, "-B", str(LANE_DIR / "sched16_gen.py"),
             "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        doc = (ROOT / "docs" / "swarm"
               / "w16-73-sched16.md").read_text()
        for s in ("NAO-FLASHABLE", "54/190", "authorizes=false",
                  "latência", "sched9"):
            self.assertIn(s, doc)


if __name__ == "__main__":
    unittest.main()
