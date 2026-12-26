"""Testes w7-73-pmic7: semantica evdev mtk-pmic-keys, fail-closed."""
import copy
import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w7-73-pmic7"
sys.path.insert(0, str(LANE))
import pmic7_model as m  # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "pmic7_checker", LANE / "pmic7_checker.py")
checker = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(checker)


def load(name):
    return m.load_strict((LANE / "fixtures" / name).read_text())


class Pmic7Test(unittest.TestCase):
    def test_matriz_canonica_sem_captura(self):
        doc = m.load_strict((LANE / "matriz.json").read_text())
        self.assertEqual(checker.validate(doc), [])
        self.assertEqual(doc["estado"], "SEM_CAPTURA_73")
        self.assertEqual(doc["trace"], [])
        self.assertIs(doc["authorizes"], False)

    def test_pass_trace_sintetico_derivado(self):
        doc = load("pass_trace_sintetico.json")
        self.assertEqual(checker.validate(doc), [])
        self.assertEqual(doc["expected"]["chords"], [[115, 116]])
        self.assertEqual(doc["expected"]["long_presses"],
                         [{"code": 116, "duration_ms": 800}])

    def test_fixtures_negativas_todas_falham(self):
        fails = sorted((LANE / "fixtures").glob("fail_*.json"))
        self.assertGreaterEqual(len(fails), 12)
        for f in fails:
            with self.subTest(fixture=f.name):
                self.assertTrue(checker.validate(load(f.name)), f.name)

    def test_fixtures_pass_todas_passam_e_sem_orfas(self):
        passes = sorted((LANE / "fixtures").glob("pass_*.json"))
        self.assertGreaterEqual(len(passes), 2)
        for f in passes:
            self.assertEqual(checker.validate(load(f.name)), [], f.name)
        todos = {p.name for p in (LANE / "fixtures").glob("*.json")}
        self.assertEqual(todos, {p.name for p in passes} |
                         {p.name for p in (LANE / "fixtures").glob("fail_*.json")})

    def test_keymap_exato_114_115_116(self):
        self.assertEqual(m.KEYMAP, {114: "KEY_VOLUMEDOWN",
                                    115: "KEY_VOLUMEUP", 116: "KEY_POWER"})
        doc = load("pass_trace_sintetico.json")
        doc["device"]["keymap"]["116"] = "KEY_POWER2"
        self.assertTrue(any("keymap" in e for e in checker.validate(doc)))

    def test_event2_nao_estavel(self):
        doc = load("pass_trace_sintetico.json")
        doc["device"]["evdev_node_hw66"] = "event5"
        self.assertTrue(any("event2" in e for e in checker.validate(doc)))

    def test_long_press_limite_exato(self):
        def ev(t, c, v):
            return {"t_ms": t, "type": "EV_KEY", "code": c, "value": v}
        def syn(t):
            return {"t_ms": t, "type": "EV_SYN", "code": 0, "value": 0}
        for dur, esperado in ((499, []), (500, [{"code": 116,
                                                 "duration_ms": 500}])):
            trace = [ev(0, 116, 1), syn(0), ev(dur, 116, 0), syn(dur)]
            self.assertEqual(m.derive(trace)["long_presses"], esperado)

    def test_chord_fora_da_janela_nao_e_chord(self):
        def ev(t, c, v):
            return {"t_ms": t, "type": "EV_KEY", "code": c, "value": v}
        def syn(t):
            return {"t_ms": t, "type": "EV_SYN", "code": 0, "value": 0}
        trace = [ev(0, 115, 1), syn(0), ev(151, 116, 1), syn(151),
                 ev(300, 115, 0), ev(300, 116, 0), syn(300)]
        self.assertEqual(m.derive(trace)["chords"], [])

    def test_mutacoes_topo_fail_closed(self):
        base = load("pass_trace_sintetico.json")
        for campo, valor in (("authorizes", 0), ("authorizes", True),
                             ("flashable", True), ("hw_executado", -1),
                             ("hw_executado", True), ("verdict", ""),
                             ("kernel", "6.6"), ("soc", "MT0000")):
            doc = copy.deepcopy(base)
            doc[campo] = valor
            self.assertTrue(checker.validate(doc), (campo, valor))

    def test_vazio_e_tipos_errados(self):
        self.assertTrue(checker.validate({}))
        self.assertTrue(checker.validate([]))
        doc = load("pass_trace_sintetico.json")
        doc["trace"] = "nao-lista"
        self.assertTrue(checker.validate(doc))

    def test_json_estrito(self):
        for texto in ('{"a": 1, "a": 2}', '{"a": NaN}',
                      '{"a": Infinity}', '{"a": 1.5}'):
            with self.assertRaises(ValueError, msg=texto):
                m.load_strict(texto)

    def test_claims_todos_false(self):
        base = load("pass_trace_sintetico.json")
        for claim in m.CLAIMS_KEYS:
            doc = copy.deepcopy(base)
            doc["claims"][claim] = True
            self.assertTrue(any(claim in e for e in checker.validate(doc)))

    def test_estado_trace_incoerente(self):
        doc = load("pass_sem_captura.json")
        doc["trace"] = load("pass_trace_sintetico.json")["trace"]
        doc["expected"] = m.derive(doc["trace"])
        self.assertTrue(any("SEM_CAPTURA_73" in e
                            for e in checker.validate(doc)))

    def test_cli_exit_codes(self):
        exe = [sys.executable, str(LANE / "pmic7_checker.py")]
        ok = subprocess.run(exe + [str(LANE / "matriz.json"), "--json"],
                            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        out = json.loads(ok.stdout)
        self.assertEqual(out["verdict"], "PASS")
        self.assertIs(out["authorizes"], False)
        bad = subprocess.run(
            exe + [str(LANE / "fixtures/fail_stuck_key.json")],
            capture_output=True, text=True)
        self.assertEqual(bad.returncode, 1)
        self.assertIn("stuck-key", bad.stdout)
        missing = subprocess.run(exe + [str(LANE / "nao-existe.json")],
                                 capture_output=True, text=True)
        self.assertEqual(missing.returncode, 2)


if __name__ == "__main__":
    unittest.main()
