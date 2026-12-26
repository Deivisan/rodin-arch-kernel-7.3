import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w1-73-suspend"
spec_mod = importlib.util.spec_from_file_location("checker", LANE / "checker.py")
checker = importlib.util.module_from_spec(spec_mod)
spec_mod.loader.exec_module(checker)
SPEC = json.loads((LANE / "spec.json").read_text(encoding="utf-8"))


class TestW173Suspend(unittest.TestCase):
    def test_spec_passa(self):
        self.assertEqual(checker.check(SPEC), [])

    def test_nao_flashable(self):
        self.assertEqual(SPEC["status"], "NAO-FLASHABLE")
        self.assertIs(SPEC["flash_authorized"], False)
        self.assertIs(SPEC["authorizes"], False)

    def test_todas_fixtures_fail_reprovam(self):
        fails = sorted((LANE / "fixtures").glob("fail-*.json"))
        self.assertGreaterEqual(len(fails), 12)
        for p in fails:
            with self.subTest(p.name):
                self.assertTrue(checker.check(json.loads(p.read_text())))

    def test_fixture_pass_passa(self):
        p = LANE / "fixtures/pass-spec.json"
        self.assertEqual(checker.check(json.loads(p.read_text())), [])

    def test_deep_nao_alegado(self):
        self.assertFalse(SPEC["states"]["deep"]["claimed_available"])
        s = copy.deepcopy(SPEC); s["states"]["deep"]["claimed_available"] = True
        self.assertTrue(checker.check(s))

    def test_gate_fechado_sem_ro_reprova(self):
        s = copy.deepcopy(SPEC); s["gates"][0]["closed"] = True
        self.assertTrue(checker.check(s))

    def test_gate_humano_so_humano(self):
        s = copy.deepcopy(SPEC)
        s["gates"][-1].update(closed=True, evidence="leitura-rodin-ro")
        self.assertTrue(checker.check(s))

    def test_medicoes_null(self):
        self.assertTrue(all(v is None for v in SPEC["measurements"].values()))

    def test_mem_sleep_s2idle(self):
        self.assertEqual(checker.parse_mem_sleep("[s2idle]"),
                         {"opcoes": ["s2idle"], "selecionado": "s2idle",
                          "deep_disponivel": False})

    def test_mem_sleep_vazio_nao_inventa_deep(self):
        r = checker.parse_mem_sleep("")
        self.assertEqual(r["opcoes"], []); self.assertIsNone(r["selecionado"])
        self.assertFalse(r["deep_disponivel"])

    def test_mem_sleep_dois_selecionados_erro(self):
        with self.assertRaises(ValueError):
            checker.parse_mem_sleep("[s2idle] [deep]")

    def test_mem_sleep_duplicata_erro(self):
        with self.assertRaises(ValueError):
            checker.parse_mem_sleep("s2idle s2idle")

    def test_power_state_sem_disk(self):
        self.assertEqual(checker.parse_power_state("freeze mem"),
                         {"estados": ["freeze", "mem"], "disk": False})

    def test_power_state_desconhecido_erro(self):
        with self.assertRaises(ValueError):
            checker.parse_power_state("freeze hibernar")

    def test_wakeup_count_vazio_null(self):
        self.assertIsNone(checker.parse_wakeup_count(""))

    def test_wakeup_count_negativo_erro(self):
        with self.assertRaises(ValueError):
            checker.parse_wakeup_count("-1")

    def test_wakeup_count_valido(self):
        self.assertEqual(checker.parse_wakeup_count("42\n"), 42)

    def test_forbidden_completas(self):
        self.assertTrue(checker.REQUIRED_FORBIDDEN <= set(SPEC["forbidden_actions"]))

    def test_fontes_nenhuma_provada(self):
        for f in SPEC["wakeup_sources"]:
            self.assertFalse(f["proven_on_rodin_73"])
            self.assertFalse(f["enabled_claim"])

    def test_doc_nao_flashable(self):
        doc = (ROOT / "docs/swarm/w1-73-suspend.md").read_text(encoding="utf-8")
        self.assertIn("NAO-FLASHABLE", doc)
        self.assertIn("authorizes=false", doc)


if __name__ == "__main__":
    unittest.main()
