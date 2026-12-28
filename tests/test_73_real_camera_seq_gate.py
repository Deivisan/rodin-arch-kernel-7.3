"""Camera seq gate: host compile/run + checker + mutants.

NAO-FLASHABLE, HW=0, no cell credited.  The gate header must
refuse power/clock/reset sequencing, sensor-model assumption
and ISP/CAMSV start by construction; every mutant below flips
one refusal and must be killed by the checker (RED), while the
real tree passes (GREEN).
"""
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
CHECK = ROOT / "scripts/check-rodin-camera-seq-gate.py"
GATE = ("drivers/media/platform/mediatek/mt6899-rodin-camera/"
        "rodin_camera_seq_gate.h")
BINDING = ("Documentation/devicetree/bindings/media/"
           "mediatek,mt6899-rodin-camera.yaml")
HOST = "tests/host_test_rodin_camera_seq_gate.c"
KEEP = [GATE, BINDING, HOST]


def mini_root(tmp):
    root = pathlib.Path(tmp)
    for rel in KEEP:
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / rel, root / rel)
    return root


class CameraSeqGate(unittest.TestCase):
    def run_checker(self, root):
        return subprocess.run(
            [sys.executable, "-B", str(CHECK), str(root)],
            capture_output=True, text=True)

    def mutate(self, rel, old, new):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        root = mini_root(tmp)
        p = root / rel
        text = p.read_text()
        self.assertIn(old, text)
        p.write_text(text.replace(old, new, 1))
        return root

    def assert_killed(self, root):
        r = self.run_checker(root)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("FAIL:", r.stderr)

    def test_tree_passes(self):
        r = self.run_checker(ROOT)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_host_compiles_and_refuses(self):
        cc = shutil.which("cc") or shutil.which("gcc") or \
            shutil.which("clang")
        self.assertIsNotNone(cc, "no host compiler in CI")
        with tempfile.TemporaryDirectory() as tmp:
            exe = pathlib.Path(tmp) / "host_test"
            build = subprocess.run(
                [cc, "-std=c11", "-Wall", "-Wextra", "-Werror",
                 "-o", str(exe), str(ROOT / HOST)],
                capture_output=True, text=True)
            self.assertEqual(build.returncode, 0,
                             build.stdout + build.stderr)
            run = subprocess.run([str(exe)], capture_output=True,
                                 text=True)
            self.assertEqual(run.returncode, 0,
                             run.stdout + run.stderr)
            self.assertIn("PASS", run.stdout)

    # --- mutants: one flipped refusal each, all must die ---
    def test_mutant_isp_start_zero(self):
        self.assert_killed(self.mutate(
            GATE, "rodin_cam_isp_start(bool described, "
            "bool node_enabled)\n{\n\t(void)described;\n"
            "\t(void)node_enabled;\n\treturn -EPERM;",
            "rodin_cam_isp_start(bool described, "
            "bool node_enabled)\n{\n\t(void)described;\n"
            "\t(void)node_enabled;\n\treturn 0;"))

    def test_mutant_camsv_start_zero(self):
        self.assert_killed(self.mutate(
            GATE, "rodin_cam_camsv_start(bool described, "
            "bool node_enabled)\n{\n\t(void)described;\n"
            "\t(void)node_enabled;\n\treturn -EPERM;",
            "rodin_cam_camsv_start(bool described, "
            "bool node_enabled)\n{\n\t(void)described;\n"
            "\t(void)node_enabled;\n\treturn 0;"))

    def test_mutant_seq_validate_accepts_plan(self):
        self.assert_killed(self.mutate(
            GATE, "\tif (n)\n\t\treturn -EPERM;",
            "\tif (n)\n\t\treturn 0;"))

    def test_mutant_authorized_true(self):
        self.assert_killed(self.mutate(
            GATE, "rodin_cam_seq_authorized(void)\n{\n"
            "\treturn false;",
            "rodin_cam_seq_authorized(void)\n{\n"
            "\treturn true;"))

    def test_mutant_sensor_model_assumed(self):
        self.assert_killed(self.mutate(
            GATE, "rodin_cam_sensor_model_name(void)\n{\n"
            "\treturn NULL;",
            "rodin_cam_sensor_model_name(void)\n{\n"
            "\treturn \"unknown-sensor\";"))

    def test_mutant_known_identity_invented(self):
        self.assert_killed(self.mutate(
            GATE, "\tRODIN_CAM_SENSOR_UNKNOWN = 0,",
            "\tRODIN_CAM_SENSOR_UNKNOWN = 0,\n"
            "\tRODIN_CAM_SENSOR_KNOWN = 1,"))

    def test_mutant_power_acquires_regulator(self):
        self.assert_killed(self.mutate(
            GATE, "rodin_cam_power_on(void)\n{\n\treturn -EPERM;",
            "rodin_cam_power_on(void)\n{\n"
            "\tregulator_enable(NULL);\n\treturn -EPERM;"))

    def test_mutant_binding_status_okay(self):
        self.assert_killed(self.mutate(
            BINDING, "  status:\n    const: disabled",
            "  status:\n    const: okay"))

    def test_mutant_binding_port_unbounded(self):
        self.assert_killed(self.mutate(
            BINDING, "            enum: [0, 1, 2, 3, 4, 5]\n", ""))


if __name__ == "__main__":
    unittest.main()
