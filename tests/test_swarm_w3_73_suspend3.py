import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w3-73-suspend3"
spec_mod = importlib.util.spec_from_file_location(
    "check_suspend3", LANE / "check_suspend3.py")
checker = importlib.util.module_from_spec(spec_mod)
spec_mod.loader.exec_module(checker)
MATRIZ = json.loads((LANE / "matriz.json").read_text(encoding="utf-8"))


class TestW373Suspend3(unittest.TestCase):
    def test_matriz_no_teto(self):
        veredito, bloqueadores = checker.avaliar(MATRIZ)
        self.assertEqual(bloqueadores, [])
        self.assertEqual(veredito, checker.TETO)

    def test_nao_flashable_authorizes_false(self):
        self.assertEqual(MATRIZ["status"], "NAO-FLASHABLE")
        self.assertIs(MATRIZ["flashable"], False)
        self.assertIs(MATRIZ["executar"], False)
        self.assertIs(MATRIZ["authorizes"], False)
        self.assertEqual(MATRIZ["hw"], 0)
        self.assertEqual(MATRIZ["acoes_agora"], [])

    def test_todas_fixtures_fail_bloqueiam(self):
        fails = sorted((LANE / "fixtures").glob("fail-*.json"))
        self.assertGreaterEqual(len(fails), 12)
        for p in fails:
            with self.subTest(p.name):
                veredito, bloqueadores = checker.avaliar(
                    json.loads(p.read_text(encoding="utf-8")))
                self.assertEqual(veredito, checker.BLOQUEADO)
                self.assertTrue(bloqueadores)

    def test_fixture_pass_no_teto(self):
        p = LANE / "fixtures/pass-sequenciamento-offline.json"
        self.assertEqual(checker.avaliar(
            json.loads(p.read_text(encoding="utf-8")))[1], [])

    def test_fases_canonicas(self):
        self.assertEqual(MATRIZ["fases_suspend"], checker.FASES_SUSPEND)
        self.assertEqual(MATRIZ["fases_resume"], checker.FASES_RESUME)
        self.assertEqual(MATRIZ["fases_abort"], checker.FASES_ABORT)
        self.assertLess(MATRIZ["fases_suspend"].index("freeze-processos"),
                        MATRIZ["fases_suspend"].index("suspend-noirq"))
        self.assertLess(MATRIZ["fases_resume"].index("thaw-processos"),
                        MATRIZ["fases_resume"].index("complete"))

    def test_resume_sem_thaw_bloqueia(self):
        m = copy.deepcopy(MATRIZ); m["fases_resume"].remove("thaw-processos")
        self.assertTrue(checker.avaliar(m)[1])

    def test_abort_sem_espelho_bloqueia(self):
        m = copy.deepcopy(MATRIZ); m["fases_abort"][0] = "abort-noirq->complete"
        self.assertTrue(checker.avaliar(m)[1])

    def test_abort_quarentena_critico_preso(self):
        d = next(d for d in MATRIZ["dimensoes"]
                 if d["id"] == "abort-rollback-parcial")
        self.assertEqual((d["estado"], d["risco"]), ("quarentena", "critico"))
        m = copy.deepcopy(MATRIZ)
        next(d for d in m["dimensoes"]
             if d["id"] == "abort-rollback-parcial")["estado"] = "desenho"
        self.assertTrue(checker.avaliar(m)[1])

    def test_flags_estritas(self):
        for valor in (True, 0, 1, "false", None):
            m = copy.deepcopy(MATRIZ); m["authorizes"] = valor
            with self.subTest(valor=valor):
                self.assertTrue(checker.avaliar(m)[1])

    def test_medicoes_null(self):
        self.assertTrue(all(v is None for v in MATRIZ["medicoes"].values()))
        m = copy.deepcopy(MATRIZ); m["medicoes"]["latencia_resume_ms"] = 50
        self.assertTrue(checker.avaliar(m)[1])

    def test_proibidos_completos_sem_duplicar(self):
        self.assertTrue(checker.REQUIRED_FORBIDDEN
                        <= set(MATRIZ["proibidos_sempre"]))
        self.assertEqual(len(MATRIZ["proibidos_sempre"]),
                         len(set(MATRIZ["proibidos_sempre"])))

    def test_dimensoes_completas_sem_acoes(self):
        self.assertEqual({d["id"] for d in MATRIZ["dimensoes"]},
                         set(checker.DIMENSOES))
        for d in MATRIZ["dimensoes"]:
            self.assertEqual(d["acoes_permitidas"], [])
            self.assertTrue(d["lacuna"].strip())

    def test_campo_extra_bloqueia(self):
        m = copy.deepcopy(MATRIZ); m["timeout_s"] = 20
        self.assertTrue(checker.avaliar(m)[1])

    def test_contrabando_acentuado_bloqueia(self):
        m = copy.deepcopy(MATRIZ)
        m["dimensoes"][0]["lacuna"] = "executar ÉCHO MEM no aparelho"
        self.assertTrue(checker.avaliar(m)[1])

    def test_stats_vazio_tudo_null(self):
        r = checker.parse_suspend_stats("")
        self.assertTrue(all(v is None for v in r.values()))

    def test_stats_falha(self):
        r = checker.parse_suspend_stats(
            "success=2\nfail=1\nfailed_freeze=1\n"
            "last_failed_dev=exemplo\nlast_failed_errno=-16\n")
        self.assertEqual((r["success"], r["fail"], r["failed_freeze"]),
                         (2, 1, 1))
        self.assertEqual(r["last_failed_errno"], -16)
        self.assertIsNone(r["failed_resume"])

    def test_stats_dev_vazio_null(self):
        self.assertIsNone(checker.parse_suspend_stats(
            "last_failed_dev=\n")["last_failed_dev"])

    def test_stats_negativo_erro(self):
        with self.assertRaises(ValueError):
            checker.parse_suspend_stats("success=-1\n")

    def test_stats_chave_desconhecida_erro(self):
        with self.assertRaises(ValueError):
            checker.parse_suspend_stats("inventado=1\n")

    def test_stats_duplicata_erro(self):
        with self.assertRaises(ValueError):
            checker.parse_suspend_stats("success=1\nsuccess=2\n")

    def test_stats_errno_positivo_erro(self):
        with self.assertRaises(ValueError):
            checker.parse_suspend_stats("last_failed_errno=16\n")

    def test_stats_nao_string_erro(self):
        with self.assertRaises(ValueError):
            checker.parse_suspend_stats(None)

    def test_doc_nao_flashable(self):
        doc = (ROOT / "docs/swarm/w3-73-suspend3.md").read_text(
            encoding="utf-8")
        self.assertIn("NAO-FLASHABLE", doc)
        self.assertIn("authorizes=false", doc)


if __name__ == "__main__":
    unittest.main()
