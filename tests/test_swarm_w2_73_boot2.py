"""Testes da lane w2-73-boot2 (contratos de handoff, fail-closed)."""
import copy
import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab" / "swarm" / "w2-73-boot2"
spec = importlib.util.spec_from_file_location("w2_73_boot2", LANE / "boot2.py")
boot2 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(boot2)


def load(name):
    return json.loads((LANE / name).read_text(encoding="utf-8"))


def apply_delta(base, delta):
    m = copy.deepcopy(base)
    for path, value in delta.get("set", []):
        node = m
        for key in path[:-1]:
            node = node[key]
        node[path[-1]] = value
    for path in delta.get("delete", []):
        node = m
        for key in path[:-1]:
            node = node[key]
        del node[path[-1]]
    return m


class TestManifestos(unittest.TestCase):
    def test_current_fail_honesto(self):
        errors, fails = boot2.check(load("manifest.current.json"))
        self.assertEqual(errors, [])
        # 21 criterios abertos + 21 bloqueios, nenhum estagio passa
        self.assertEqual(len(fails), 42)
        self.assertEqual(sum(f.startswith("F_CRITERION_OPEN") for f in fails), 21)
        self.assertEqual(sum(f.startswith("F_BLOCKER_PRESENT") for f in fails), 21)

    def test_example_sintetico_pass(self):
        m = load("manifest.example.json")
        self.assertTrue(m["synthetic"])
        self.assertIn("SYNTHETIC_NOT_AUTHORIZATION", m["note"])
        self.assertEqual(boot2.check(m), ([], []))

    def test_invariantes_nos_dois(self):
        for name in ("manifest.current.json", "manifest.example.json"):
            m = load(name)
            self.assertIs(m["flashable"], False)
            self.assertIs(m["authorizes"], False)
            self.assertIs(m["stop_before_flash"], True)
            self.assertEqual(m["hw_proof"], 0)
            self.assertEqual(m["chain_order"],
                             ["H1", "H2", "H3", "H4", "H0", "H5"])

    def test_matriz_current(self):
        matrix = load("manifest.current.json")["matrix"]
        self.assertEqual({g: r["blockers"] for g, r in matrix.items()},
                         {"H0": 3, "H1": 4, "H2": 4, "H3": 4, "H4": 3,
                          "H5": 3})
        self.assertTrue(all(r["derived"] == "fail" for r in matrix.values()))
        self.assertTrue(all(r["criteria_satisfied"] == 0
                            for r in matrix.values()))
        self.assertEqual(sum(r["criteria_total"] for r in matrix.values()), 21)

    def test_escada_de_evidencia(self):
        s = boot2.KIND_STRENGTH
        self.assertLess(s["doc"], s["paper_audit"])
        self.assertLess(s["static_check"], s["qemu"])
        self.assertLess(s["qemu"], s["bench_ro"])  # QEMU nunca fecha LK
        self.assertLess(s["bench_ro"], s["hw_log"])
        self.assertLess(s["hw_log"], s["human_ok"])

    def test_kinds_por_estagio(self):
        self.assertEqual(boot2.HUMAN_GATES, {"H0", "H5"})
        self.assertEqual(boot2.HW_GATES, {"H4"})
        self.assertEqual(boot2.QEMU_GATES, {"H3", "H4"})
        self.assertEqual(boot2.BENCH_GATES, {"H2", "H3"})

    def test_qemu_fecha_so_o_generico(self):
        # unpack/switch_root sao qemu no example e passam; LK exige bench_ro
        canon = {cid: kind for _, cs in boot2.GATES.values()
                 for cid, kind, _ in cs}
        self.assertEqual(canon["C-H3-INITRAMFS-UNPACK"], "qemu")
        self.assertEqual(canon["C-H4-SWITCHROOT"], "qemu")
        self.assertEqual(canon["C-H2-LOAD-ADDR"], "bench_ro")
        self.assertEqual(canon["C-H2-DTB-PTR"], "bench_ro")
        self.assertEqual(canon["C-H3-CONSOLE"], "bench_ro")


class TestFixturesNegativas(unittest.TestCase):
    def test_todas_reprovam_com_codigo_esperado(self):
        fixtures = sorted((LANE / "fixtures").glob("neg-*.json"))
        self.assertGreaterEqual(len(fixtures), 12)
        for path in fixtures:
            delta = json.loads(path.read_text(encoding="utf-8"))
            with self.subTest(fixture=path.name):
                m = apply_delta(load(delta["base"]), delta)
                errors, _ = boot2.check(m)
                codes = [e.split(" ", 1)[0] for e in errors]
                self.assertIn(delta["expect"], codes,
                              f"{path.name}: {errors}")


class TestFailClosedExtra(unittest.TestCase):
    def setUp(self):
        self.example = load("manifest.example.json")

    def codes(self, m):
        return [e.split(" ", 1)[0] for e in boot2.check(m)[0]]

    def test_nao_objeto_e_vazio(self):
        self.assertIn("E_TYPE", self.codes([]))
        self.assertIn("E_KEYS", self.codes({}))

    def test_ref_privada(self):
        m = copy.deepcopy(self.example)
        m["evidence_registry"][0]["ref"] = "log em /home/alguem/x.txt"
        self.assertIn("E_PRIVATE", self.codes(m))

    def test_hw_log_nao_sintetico(self):
        m = copy.deepcopy(self.example)
        m["synthetic"] = False
        m["note"] = "real"
        for ev in m["evidence_registry"]:
            if ev["kind"] == "bench_ro":
                ev["kind"] = "hw_log"
        self.assertIn("E_HW_LOG_UNVERIFIED", self.codes(m))

    def test_cascata_dependencia(self):
        # H1 aberto derruba H2..H5 mesmo com claimed ajustado so no H1:
        # claimed=pass nos dependentes vira mismatch, nao passe silencioso.
        m = copy.deepcopy(self.example)
        h1 = next(g for g in m["gates"] if g["id"] == "H1")
        h1["claimed"] = "fail"
        h1["criteria"][0]["satisfied"] = False
        h1["criteria"][0]["evidence_ids"] = []
        errors, fails = boot2.check(m)
        self.assertTrue(any("E_CLAIMED_MISMATCH" in e and "H5" in e
                            for e in errors), errors)
        self.assertTrue(any("F_CRITERION_OPEN" in f for f in fails))

    def test_satisfied_tipo_errado(self):
        m = copy.deepcopy(self.example)
        m["gates"][0]["criteria"][0]["satisfied"] = "false"
        self.assertIn("E_SATISFIED_TYPE", self.codes(m))

    def test_evidencia_uma_prova_um_contrato(self):
        # reusar a mesma evidencia em dois criterios e erro, mesmo forte
        m = copy.deepcopy(self.example)
        h1 = next(g for g in m["gates"] if g["id"] == "H1")
        h1["criteria"][0]["evidence_ids"] = \
            h1["criteria"][1]["evidence_ids"][:1]
        self.assertIn("E_EVIDENCE_REUSE", self.codes(m))

    def test_aberto_com_evidencia(self):
        m = copy.deepcopy(self.example)
        h1 = next(g for g in m["gates"] if g["id"] == "H1")
        h1["criteria"][0]["satisfied"] = False  # ids ficam: contradicao
        self.assertIn("E_OPEN_WITH_EVIDENCE", self.codes(m))

    def test_lane_e_target_errados(self):
        m = copy.deepcopy(self.example)
        m["lane"] = "w1-73-boot"
        self.assertIn("E_LANE", self.codes(m))
        m = copy.deepcopy(self.example)
        m["kernel"] = "6.6"
        self.assertIn("E_TARGET", self.codes(m))


class TestCli(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, "-B", str(LANE / "boot2.py"), *args],
            capture_output=True, text=True, timeout=30)

    def test_rc_current(self):
        r = self.run_cli(str(LANE / "manifest.current.json"))
        self.assertEqual(r.returncode, 1)
        self.assertIn("FAIL errors=0 fails=42", r.stdout)
        self.assertIn("STOP_BEFORE_FLASH", r.stdout)

    def test_rc_example(self):
        r = self.run_cli(str(LANE / "manifest.example.json"))
        self.assertEqual(r.returncode, 0)
        self.assertIn("PASS errors=0 fails=0", r.stdout)
        self.assertIn("flashable=false authorizes=false hw_proof=0", r.stdout)

    def test_rc_uso_e_io(self):
        self.assertEqual(self.run_cli(str(LANE / "nada.json")).returncode, 2)
        self.assertEqual(self.run_cli().returncode, 2)
        self.assertEqual(
            self.run_cli("a.json", "b.json").returncode, 2)


if __name__ == "__main__":
    unittest.main()
