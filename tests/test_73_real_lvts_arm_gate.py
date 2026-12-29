#!/usr/bin/env python3
"""LVTS arming gate + saturating conversion. HW=0.

Without proven calibration nothing may be armed
(-EOPNOTSUPP, trip/cooling forced disarmed) and a clamped
conversion must always flag saturation.  Mutants that open
the gate, arm trip/cooling, drop a bound or hide saturation
must FAIL the host test; binding/doc mutants must FAIL the
checker.
"""
import pathlib
import shutil
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
HEADER = ROOT / "drivers/thermal/mt6899-lvts-arm.h"
HOST = ROOT / "tests/host_test_lvts_arm.c"
CHECKER = ROOT / "scripts/check-rodin-lvts-arm-gate.py"


def build_and_run(header_text):
    cc = shutil.which("cc")
    if not cc:
        raise AssertionError("cc ausente (sem skip silencioso)")
    with tempfile.TemporaryDirectory() as tmp:
        tmp = pathlib.Path(tmp)
        (tmp / "mt6899-lvts-arm.h").write_text(header_text)
        exe = tmp / "host_test_lvts_arm"
        build = subprocess.run(
            [cc, "-std=gnu11", "-Wall", "-Wextra", "-Werror",
             "-I", str(tmp), str(HOST), "-o", str(exe)],
            capture_output=True, text=True)
        if build.returncode != 0:
            return build
        return subprocess.run([str(exe)], capture_output=True,
                              text=True)


class LvtsArmGate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = HEADER.read_text()

    def mutant_fails(self, old, new):
        mutant = self.text.replace(old, new, 1)
        self.assertNotEqual(mutant, self.text, old)
        result = build_and_run(mutant)
        self.assertNotEqual(result.returncode, 0,
                            result.stdout + result.stderr)

    def test_real_header_host_passes(self):
        result = build_and_run(self.text)
        self.assertEqual(result.returncode, 0,
                         result.stdout + result.stderr)
        self.assertIn("LVTS-ARM HOST PASS", result.stdout)

    def test_kernel_stub_syntax_compiles(self):
        cc = shutil.which("cc")
        self.assertIsNotNone(cc, "cc ausente (sem skip)")
        with tempfile.TemporaryDirectory() as tmp:
            tu = pathlib.Path(tmp) / "tu.c"
            tu.write_text('#include "mt6899-lvts-arm.h"\n'
                          'int probe(void) { return '
                          'mt6899_lvts_arm_gate(0, 0); }\n')
            result = subprocess.run(
                [cc, "-std=gnu11", "-Wall", "-Wextra", "-Werror",
                 "-D__KERNEL__",
                 "-I", str(ROOT / "tests/lvts-stub-include"),
                 "-I", str(ROOT / "drivers/thermal"),
                 "-fsyntax-only", str(tu)],
                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_checker_passes_on_tree(self):
        result = subprocess.run(
            ["python3", str(CHECKER), "--root", str(ROOT)],
            capture_output=True, text=True)
        self.assertEqual(result.returncode, 0,
                         result.stdout + result.stderr)

    def test_mutant_no_calib_opens_gate_fails(self):
        self.mutant_fails(
            "if (!req->calibration_proven)\n\t\treturn -EOPNOTSUPP;",
            "if (!req->calibration_proven)\n\t\treturn 0;")

    def test_mutant_claimed_calib_opens_gate_fails(self):
        self.mutant_fails(
            "\treturn -EOPNOTSUPP;\n}\n",
            "\treturn 0;\n}\n")

    def test_mutant_trip_armed_fails(self):
        self.mutant_fails("state->trip_armed = false;",
                          "state->trip_armed = true;")

    def test_mutant_cooling_armed_fails(self):
        self.mutant_fails("state->cooling_armed = false;",
                          "state->cooling_armed = true;")

    def test_mutant_channel_bound_dropped_fails(self):
        self.mutant_fails(
            "if (req->channel >= MT6899_LVTS_ARM_NUM_CHANNELS)",
            "if (0)")

    def test_mutant_saturation_high_dropped_fails(self):
        self.mutant_fails(
            "if (result > (mt6899_lvts_arm_s64)max_mc) {",
            "if (0) {")

    def test_mutant_saturation_low_dropped_fails(self):
        self.mutant_fails(
            "} else if (result < (mt6899_lvts_arm_s64)min_mc) {",
            "} else if (0) {")

    def test_mutant_saturation_flag_hidden_fails(self):
        self.mutant_fails("\t\t*saturated = true;\n\t} else if",
                          "\t\t*saturated = false;\n\t} else if")

    def test_mutant_raw_max_bound_dropped_fails(self):
        self.mutant_fails("raw > coef->raw_max", "0")

    def test_mutant_raw_min_bound_dropped_fails(self):
        self.mutant_fails("raw < coef->raw_min", "0")

    def checker_mutant_fails(self, rel, old, new):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            for src in (HEADER, HOST, CHECKER,
                        ROOT / "drivers/thermal/mt6899-lvts.c",
                        ROOT / "Documentation/devicetree/bindings"
                               "/thermal/mediatek,mt6899-lvts.yaml",
                        ROOT / "docs/subsystems/termica-lvts.md",
                        ROOT / "scripts/ci/dt-binding-exceptions.txt"):
                dst = root / src.relative_to(ROOT)
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(src, dst)
            target = root / rel
            text = target.read_text()
            self.assertIn(old, text)
            target.write_text(text.replace(old, new, 1))
            result = subprocess.run(
                ["python3", str(root / "scripts"
                                 "/check-rodin-lvts-arm-gate.py"),
                 "--root", str(root)],
                capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0,
                                result.stdout + result.stderr)

    def test_checker_mutant_cooling_true_no_space_fails(self):
        # Decoy: manter o "= false" exigido e armar depois,
        # sem espacos (escapava do literal "cooling_armed = true").
        self.checker_mutant_fails(
            "drivers/thermal/mt6899-lvts-arm.h",
            "state->cooling_armed = false;",
            "state->cooling_armed = false;\n"
            "\t\tstate->cooling_armed=true;")

    def test_checker_mutant_return_paren_zero_fails(self):
        # Decoy: "return (0);" escapava de r"return\\s+0\\s*;".
        self.checker_mutant_fails(
            "drivers/thermal/mt6899-lvts-arm.h",
            "\treturn -EOPNOTSUPP;\n}\n",
            "\treturn (0);\n}\n")

    def test_checker_mutant_comment_decoy_forced_false_fails(self):
        # Decoy: "= false" so no comentario de linha, armando
        # de verdade na linha seguinte.
        self.checker_mutant_fails(
            "drivers/thermal/mt6899-lvts-arm.h",
            "state->cooling_armed = false;",
            "// state->cooling_armed = false;\n"
            "\t\tstate->cooling_armed = 1;")

    def test_checker_mutant_helper_outside_gate_fails(self):
        # Decoy: helper fora de arm_gate armando cooling.
        self.checker_mutant_fails(
            "drivers/thermal/mt6899-lvts-arm.h",
            "#endif /* MT6899_LVTS_ARM_H */",
            "static inline void arm_it("
            "struct mt6899_lvts_arm_state *s)"
            " { s->cooling_armed = true; }\n"
            "#endif /* MT6899_LVTS_ARM_H */")

    def test_checker_mutant_binding_opened_fails(self):
        self.checker_mutant_fails(
            "Documentation/devicetree/bindings/thermal/"
            "mediatek,mt6899-lvts.yaml",
            "unevaluatedProperties: false",
            "unevaluatedProperties: true")

    def test_checker_mutant_status_okay_fails(self):
        self.checker_mutant_fails(
            "Documentation/devicetree/bindings/thermal/"
            "mediatek,mt6899-lvts.yaml",
            "const: disabled", "const: okay")

    def test_checker_mutant_doc_flip_fails(self):
        self.checker_mutant_fails(
            "docs/subsystems/termica-lvts.md",
            "# CONFIG_MTK_MT6899_LVTS_THERMAL is not set",
            "CONFIG_MTK_MT6899_LVTS_THERMAL=y")


if __name__ == "__main__":
    unittest.main()
