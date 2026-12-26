import copy
import glob
import json
import os
import subprocess
import sys
import unittest

ROOT = os.path.join(os.path.dirname(__file__), "..")
LANE = os.path.join(ROOT, "lab", "swarm", "w7-73-gpio7")
sys.path.insert(0, LANE)
import gpio7_check as chk  # noqa: E402
import gpio7_model as model  # noqa: E402


def load(name):
    with open(os.path.join(LANE, "fixtures", name), encoding="utf-8") as fh:
        return json.load(fh)


class Fixtures(unittest.TestCase):
    def test_contagem_negativas_minima(self):
        fails = glob.glob(os.path.join(LANE, "fixtures", "fail-*.json"))
        self.assertGreaterEqual(len(fails), 12)

    def test_pass_e_fail(self):
        for path in sorted(glob.glob(os.path.join(LANE, "fixtures", "*.json"))):
            name = os.path.basename(path)
            with self.subTest(name=name):
                errs = chk.check(load(name))
                if name.startswith("pass-"):
                    self.assertEqual(errs, [])
                else:
                    self.assertTrue(errs, name)


class Classificacao(unittest.TestCase):
    TH = {"min_samples": 5, "min_window_ms": 200, "max_gap_ms": 100}

    def samples(self, levels, step=50):
        return [{"t_ms": i * step, "level": lv}
                for i, lv in enumerate(levels)]

    def test_stuck_low(self):
        v, _ = model.classify(self.samples([0] * 6), self.TH)
        self.assertEqual(v, "stuck-low")

    def test_idle_high(self):
        v, _ = model.classify(self.samples([1] * 6), self.TH)
        self.assertEqual(v, "idle-high")

    def test_pulsing(self):
        v, st = model.classify(self.samples([1, 0, 1, 0, 1, 1]), self.TH)
        self.assertEqual((v, st["transitions"]), ("pulsing", 4))

    def test_curto_all_low_e_indeterminate(self):
        v, _ = model.classify(self.samples([0, 0, 0]), self.TH)
        self.assertEqual(v, "indeterminate")

    def test_gap_grande_e_indeterminate(self):
        v, _ = model.classify(self.samples([0] * 6, step=500), self.TH)
        self.assertEqual(v, "indeterminate")

    def test_queda_unica_e_indeterminate(self):
        v, _ = model.classify(self.samples([1, 0, 0, 0, 0, 0]), self.TH)
        self.assertEqual(v, "indeterminate")


class MutacoesFailClosed(unittest.TestCase):
    def setUp(self):
        self.doc = load("pass-stuck-low-mascarada.json")

    def rejeita(self, mut):
        d = copy.deepcopy(self.doc)
        mut(d)
        self.assertTrue(chk.check(d))

    def test_vazio_e_tipos(self):
        for bad in ({}, [], None, "false", 0, True):
            self.assertTrue(chk.check(bad))

    def test_bool_int_e_string(self):
        self.rejeita(lambda d: d.update(hw_evidence=True))
        self.rejeita(lambda d: d["samples"][0].update(level=False))
        self.rejeita(lambda d: d["subject"].update(gpio="9"))
        self.rejeita(lambda d: d.update(flashable="false"))
        self.rejeita(lambda d: d["claimed"].update(final_masked=1))

    def test_envelope_e_sujeito(self):
        self.rejeita(lambda d: d.update(lane="w1-73-gpio"))
        self.rejeita(lambda d: d.update(kernel="6.6"))
        self.rejeita(lambda d: d["subject"].update(gpio=134))
        self.rejeita(lambda d: d["subject"].update(role="touch-reset"))

    def test_sem_toggle_nem_acao(self):
        self.rejeita(lambda d: d.update(actions_taken=["reset-touch"]))
        self.rejeita(lambda d: d["events"].append(
            {"t_ms": 100, "kind": "drive-high"}))

    def test_stuck_exige_quarentena(self):
        def mut(d):
            d["events"] = []
            d["claimed"]["final_masked"] = False
        self.rejeita(mut)

    def test_unmask_assertada_rejeita(self):
        d = load("pass-queda-unica-indeterminate.json")
        d["events"].append({"t_ms": 150, "kind": "unmask"})
        d["claimed"]["final_masked"] = False
        self.assertTrue(chk.check(d))

    def test_limiares_nao_afrouxam(self):
        self.rejeita(lambda d: d["thresholds"].update(min_samples=1))
        self.rejeita(lambda d: d["thresholds"].update(min_window_ms=0))
        self.rejeita(lambda d: d["thresholds"].update(max_gap_ms=10_000))
        self.rejeita(lambda d: d["thresholds"].update(max_gap_ms=-5))

    def test_tempo_e_nivel(self):
        self.rejeita(lambda d: d["samples"][2].update(t_ms=-1))
        self.rejeita(lambda d: d["samples"][2].update(t_ms=50))
        self.rejeita(lambda d: d["samples"][2].update(level=-1))

    def test_claimed_recalculado(self):
        self.rejeita(lambda d: d["claimed"].update(verdict="idle-high"))
        self.rejeita(lambda d: d["claimed"].update(low_samples=0))
        self.rejeita(lambda d: d["claimed"].update(remediation="observe-only"))


class Cli(unittest.TestCase):
    def run_cli(self, arg):
        return subprocess.run(
            [sys.executable, "-B", os.path.join(LANE, "gpio7_check.py"), arg],
            capture_output=True, text=True)

    def test_rc_pass(self):
        ok = self.run_cli(os.path.join(
            LANE, "fixtures", "pass-stuck-low-mascarada.json"))
        self.assertEqual(ok.returncode, 0, ok.stdout)

    def test_rc_fail(self):
        bad = self.run_cli(os.path.join(
            LANE, "fixtures", "fail-unmask-assertada.json"))
        self.assertEqual(bad.returncode, 1)

    def test_rc_ausente_e_uso(self):
        missing = self.run_cli(os.path.join(LANE, "fixtures", "nada.json"))
        self.assertNotEqual(missing.returncode, 0)
        uso = subprocess.run(
            [sys.executable, "-B", os.path.join(LANE, "gpio7_check.py")],
            capture_output=True, text=True)
        self.assertEqual(uso.returncode, 2)


if __name__ == "__main__":
    unittest.main()
