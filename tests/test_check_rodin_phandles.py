#!/usr/bin/env python3
"""Synthetic negative/positive tests for check_phandles.py (lane 05)."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

CHECKER = Path(__file__).resolve().parent.parent / "scripts/check-rodin-phandles.py"
PROVIDER_DISABLED = """
/ {
    soc {
        prov: clock-controller@1000 {
            #clock-cells = <1>;
            #power-domain-cells = <1>;
            #iommu-cells = <1>;
            #reset-cells = <1>;
            status = "disabled";
        };
        %s
    };
};
"""


class PhandlesTest(unittest.TestCase):
    def run_tree(self, files, entry="board.dts"):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        for name, text in files.items():
            (root / name).write_text(text, encoding="utf-8")
        proc = subprocess.run(
            [sys.executable, str(CHECKER), str(root / entry)],
            capture_output=True, text=True, timeout=30)
        return proc.returncode, proc.stdout + proc.stderr

    def consumer(self, prop, status):
        return PROVIDER_DISABLED % f"""
        cons: dev@2000 {{
            {prop} = <&prov 1>;
            status = "{status}";
        }};"""

    def test_disabled_consumer_disabled_provider_passes(self):
        rc, out = self.run_tree({"board.dts": self.consumer("clocks", "disabled")})
        self.assertEqual(rc, 0, out)
        self.assertIn("disabled->disabled: 1", out)

    def test_enabled_consumer_disabled_provider_fails(self):
        rc, out = self.run_tree({"board.dts": self.consumer("clocks", "okay")})
        self.assertEqual(rc, 1, out)
        self.assertIn("ENABLED->DISABLED", out)

    def test_implicit_okay_consumer_fails_closed(self):
        text = PROVIDER_DISABLED % """
        cons: dev@2000 { clocks = <&prov 1>; };"""
        rc, out = self.run_tree({"board.dts": text})
        self.assertEqual(rc, 1, out)

    def test_dangling_each_category_fails(self):
        for prop in ("clocks", "power-domains", "iommus", "resets",
                     "vdd-supply", "assigned-clocks"):
            with self.subTest(prop=prop):
                text = f'/ {{ cons: dev@1 {{ {prop} = <&ghost 1>; '
                text += 'status = "disabled"; }; };'
                rc, out = self.run_tree({"board.dts": text})
                self.assertEqual(rc, 1, out)
                self.assertIn("DANGLING", out)

    def test_comment_only_phandles_ignored(self):
        text = """
        /* clocks = <&ghost>; vdd-supply = <&also_ghost>;
           power-domains = <&nope>; iommus = <&nope>; resets = <&nope>; */
        / { cons: dev@1 { status = "disabled"; }; };
        """
        rc, out = self.run_tree({"board.dts": text})
        self.assertEqual(rc, 0, out)
        self.assertIn("in_scope_refs=0", out)

    def test_override_enabling_consumer_fails(self):
        text = self.consumer("clocks", "disabled") + \
            '\n&cons { status = "okay"; };\n'
        rc, out = self.run_tree({"board.dts": text})
        self.assertEqual(rc, 1, out)

    def test_override_enabling_provider_passes(self):
        text = self.consumer("clocks", "okay") + \
            '\n&prov { status = "okay"; };\n'
        rc, out = self.run_tree({"board.dts": text})
        self.assertEqual(rc, 0, out)
        self.assertIn("okay->okay: 1", out)

    def test_disabled_ancestor_covers_child(self):
        text = PROVIDER_DISABLED % """
        bus: bus@3000 {
            status = "disabled";
            cons: dev@2000 { clocks = <&prov 1>; status = "okay"; };
        };"""
        rc, out = self.run_tree({"board.dts": text})
        self.assertEqual(rc, 0, out)

    def test_include_expansion_and_unreachable_sibling(self):
        rc, out = self.run_tree({
            "board.dts": '#include "soc.dtsi"\n/ { };\n',
            "soc.dtsi": self.consumer("resets", "disabled"),
            "orphan.dtsi": "/ { x: y@1 { clocks = <&ghost>; }; };",
        })
        self.assertEqual(rc, 0, out)
        self.assertIn("unreachable_siblings: ['orphan.dtsi']", out)

    def test_bad_inputs_exit_2(self):
        for files in ({"board.dts": ""},
                      {"board.dts": '#include "missing.dtsi"\n/ { };\n'},
                      {"board.dts": "/ { cons: dev@1 { "},
                      {"board.dts": '#include "board.dts"\n/ { };\n'},
                      {"board.dts": "#ifdef X\n/ { };\n#endif\n"}):
            with self.subTest(files=files):
                rc, out = self.run_tree(files)
                self.assertEqual(rc, 2, out)
                self.assertIn("ERROR:", out)

    def test_duplicate_label_fails(self):
        text = "/ { a: x@1 { }; a: y@2 { }; };"
        rc, out = self.run_tree({"board.dts": text})
        self.assertEqual(rc, 1, out)
        self.assertIn("duplicate label", out)


if __name__ == "__main__":
    unittest.main()
