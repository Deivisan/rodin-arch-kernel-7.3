#!/usr/bin/env python3
"""Fail-closed tests for check-mt6899-labels-unitaddr.py.

Synthetic fixtures must FAIL (rc=1) for every defect class; a clean
fixture and the real mt6899 tree must PASS.  Run from anywhere:
    python3 test_mt6899_labels_unitaddr.py [dts-dir]
Default dts-dir: the orch1-dts-v2 worktree (read-only).
"""
import pathlib
import subprocess
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
CHECKER = HERE / "check-mt6899-labels-unitaddr.py"
if not CHECKER.exists():  # integrated layout: tests/ + scripts/
    CHECKER = HERE.parent / "scripts" / "check-mt6899-labels-unitaddr.py"
REAL_DTS = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path(
    "~/workspace/kernel/orch73/orch1-dts-v2/arch/arm64/boot/dts/mediatek"
).expanduser()

CLEAN = """
/dts-v1/;
/ {
    #address-cells = <2>;
    #size-cells = <2>;
    soc {
        #address-cells = <2>;
        #size-cells = <2>;
        uart0: serial@11002000 {
            compatible = "mediatek,mt6899-uart";
            reg = <0 0x11002000 0 0x100>;
            status = "disabled";
        };
        i2c@11d00000 {
            compatible = "mediatek,mt6899-i2c";
            reg = <0 0x11d00000 0 0x1000>;
            #address-cells = <1>;
            #size-cells = <0>;
            status = "disabled";
            pmic@34 { reg = <0x34>; status = "disabled"; };
        };
    };
};
&uart0 { status = "okay"; };
"""


def run(files, top="top.dts"):
    with tempfile.TemporaryDirectory() as td:
        for name, text in files.items():
            pathlib.Path(td, name).write_text(text)
        proc = subprocess.run(
            [sys.executable, str(CHECKER), td, top],
            capture_output=True, text=True, timeout=30)
        return proc.returncode, proc.stdout + proc.stderr


class LabelsUnitaddr(unittest.TestCase):
    def assertFails(self, files, needle):
        rc, out = run(files)
        self.assertEqual(rc, 1, out)
        self.assertIn(needle, out)

    def test_clean_passes(self):
        rc, out = run({"top.dts": CLEAN})
        self.assertEqual(rc, 0, out)
        self.assertIn("PASS", out)

    def test_duplicate_label_fails(self):
        bad = CLEAN.replace("i2c@11d00000", "uart0: i2c@11d00000")
        self.assertFails({"top.dts": bad}, "duplicate label 'uart0'")

    def test_undefined_ref_fails(self):
        bad = CLEAN + "\n&nope { status = \"disabled\"; };\n"
        self.assertFails({"top.dts": bad}, "undefined label")

    def test_reg_unit_mismatch_fails(self):
        bad = CLEAN.replace("serial@11002000", "serial@11003000")
        self.assertFails({"top.dts": bad}, "!= unit-address")

    def test_allowlist_is_exact_not_blanket(self):
        # Same path shape as the xsphy allowlist but a changed reg
        # value must still fail: the allowlist is exact triples.
        bad = CLEAN.replace(
            "uart0: serial@11002000",
            "u3phy: usb-phy0@11c90000").replace(
            "reg = <0 0x11002000 0 0x100>;",
            "reg = <0 0x11c94000 0 0x200>;")
        self.assertFails({"top.dts": bad}, "!= unit-address")

    def test_okay_non_uart0_fails(self):
        bad = CLEAN.replace('i2c@11d00000 {\n            compatible',
                            'i2c0: i2c@11d00000 {\n            compatible')
        bad += '\n&i2c0 { status = "okay"; };\n'
        self.assertFails({"top.dts": bad}, 'status="okay" on non-uart0')

    def test_compatible_without_status_fails(self):
        # drop only the i2c status line (the one before pmic@34)
        bad = CLEAN.replace(
            'status = "disabled";\n            pmic@34',
            'pmic@34')
        self.assertFails({"top.dts": bad}, "enabled by default")

    def test_underscore_nodename_fails(self):
        # Generic DT node names use '-'; '_' belongs in the label
        # only (mt6685_rtc: rtc { }).  Regression: mt6685_rtc node.
        bad = CLEAN.replace("uart0: serial@11002000",
                            "uart0: serial_port@11002000")
        self.assertFails({"top.dts": bad}, "node name with '_'")

    def test_reg_not_plain_cells_fails(self):
        # Macro/garbage token in reg: cells() except -> None must be
        # ERROR, never WARN+PASS hiding a unit-address mismatch.
        bad = CLEAN.replace(
            "reg = <0 0x11002000 0 0x100>;",
            "reg = <0 0x99990000 0 0x100 SOME_MACRO>;")
        self.assertFails({"top.dts": bad}, "reg not plain cells")

    def test_malformed_address_cells_fails(self):
        # No silent default fallback for malformed #address-cells.
        for val in ("<GARBAGE>", "<1 2>"):
            bad = CLEAN.replace("#address-cells = <2>;",
                                f"#address-cells = {val};", 1)
            self.assertFails({"top.dts": bad}, "#address-cells malformed")

    def test_missing_include_fails(self):
        self.assertFails({"top.dts": '#include "ghost.dtsi"\n' + CLEAN},
                         "missing include")

    def test_empty_and_garbage_fail(self):
        self.assertFails({"top.dts": ""}, "FAIL")
        self.assertFails({"top.dts": "/ { soc { "}, "FAIL")

    def test_real_tree_passes_with_known_warns(self):
        if not REAL_DTS.is_dir():
            self.skipTest(f"real DTS dir absent: {REAL_DTS}")
        proc = subprocess.run(
            [sys.executable, str(CHECKER), str(REAL_DTS)],
            capture_output=True, text=True, timeout=30)
        out = proc.stdout + proc.stderr
        self.assertEqual(proc.returncode, 0, out)
        self.assertIn("errors=0", out)
        # Known, documented divergences -- if these change, the lane
        # audit must be redone, not the test silently loosened.
        for needle in ("usb-phy0@11c90000", "apu-top-3@190f0000",
                       "mt6899-apu-iommu-power.dtsi",
                       "apu_iommu0", "apu_iommu1"):
            self.assertIn(needle, out)


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]], verbosity=2)
