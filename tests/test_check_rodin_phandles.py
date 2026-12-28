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


    # --- lane05: sem provider, nao ligar ---
    def test_wired_to_non_provider_fails_each_category(self):
        # &plain exists and statuses match, but it declares no
        # #*-cells / regulator-*: wiring to it must fail closed.
        for prop in ("clocks", "assigned-clocks", "power-domains",
                     "iommus", "resets", "vdd-supply"):
            with self.subTest(prop=prop):
                text = ("/ { plain: dev@1 { status = \"disabled\"; }; "
                        f"cons: dev@2 {{ {prop} = <&plain 1>; "
                        "status = \"disabled\"; }; };")
                rc, out = self.run_tree({"board.dts": text})
                self.assertEqual(rc, 1, out)
                self.assertIn("NOT-A-PROVIDER", out)

    def test_wrong_type_provider_fails(self):
        # A clock provider is not a reset/power/iommu provider.
        for prop in ("resets", "power-domains", "iommus"):
            with self.subTest(prop=prop):
                text = ("/ { clk: c@1 { #clock-cells = <1>; "
                        "status = \"disabled\"; }; "
                        f"cons: dev@2 {{ {prop} = <&clk 1>; "
                        "status = \"disabled\"; }; };")
                rc, out = self.run_tree({"board.dts": text})
                self.assertEqual(rc, 1, out)
                self.assertIn("NOT-A-PROVIDER", out)

    def test_cells_arity_mismatch_fails(self):
        for ref in ("<&prov>", "<&prov 1 2>"):
            with self.subTest(ref=ref):
                text = PROVIDER_DISABLED % f"""
        cons: dev@2000 {{ resets = {ref}; status = "disabled"; }};"""
                rc, out = self.run_tree({"board.dts": text})
                self.assertEqual(rc, 1, out)
                self.assertIn("CELLS-ARITY", out)

    def test_supply_to_regulator_passes_with_args_fails(self):
        base = ("/ { reg: r@1 { regulator-name = \"v\"; "
                "status = \"disabled\"; }; "
                "cons: dev@2 { vdd-supply = <%s>; "
                "status = \"disabled\"; }; };")
        rc, out = self.run_tree({"board.dts": base % "&reg"})
        self.assertEqual(rc, 0, out)
        rc, out = self.run_tree({"board.dts": base % "&reg 1"})
        self.assertEqual(rc, 1, out)
        self.assertIn("CELLS-ARITY", out)

    def test_override_adding_reset_cells_makes_provider(self):
        text = ("/ { rst: r@1 { status = \"disabled\"; }; "
                "cons: dev@2 { resets = <&rst 3>; "
                "status = \"disabled\"; }; };"
                "\n&rst { #reset-cells = <1>; };\n")
        rc, out = self.run_tree({"board.dts": text})
        self.assertEqual(rc, 0, out)
        self.assertIn("reset providers: 1", out)

    def test_no_reset_provider_reported(self):
        rc, out = self.run_tree(
            {"board.dts": self.consumer("clocks", "disabled")})
        self.assertEqual(rc, 0, out)
        # synthetic prov declares #reset-cells, so not the zero case
        self.assertIn("reset providers: 1", out)
        rc, out = self.run_tree(
            {"board.dts": "/ { cons: dev@1 { status = \"disabled\"; }; };"})
        self.assertEqual(rc, 0, out)
        self.assertIn("reset providers: 0", out)
        self.assertIn("SEM PROVIDER", out)

    def test_override_of_undefined_label_fails(self):
        rc, out = self.run_tree(
            {"board.dts": "/ { };\n&ghost { status = \"disabled\"; };\n"})
        self.assertEqual(rc, 1, out)
        self.assertIn("override of undefined label", out)

    def test_conflicting_cells_fails(self):
        text = ("/ { rst: r@1 { #reset-cells = <1>; "
                "status = \"disabled\"; }; };"
                "\n&rst { #reset-cells = <2>; };\n")
        rc, out = self.run_tree({"board.dts": text})
        self.assertEqual(rc, 1, out)
        self.assertIn("conflicting #reset-cells", out)

    # --- L7: phys/dmas/interrupt-parent + interrupts arity ---
    def test_phys_dmas_dangling_and_arity(self):
        base = ("/ { phy: p@1 { #phy-cells = <1>; status = \"disabled\"; }; "
                "dma: d@2 { #dma-cells = <1>; status = \"disabled\"; }; "
                "cons: dev@3 { %s status = \"disabled\"; }; };")
        rc, out = self.run_tree({"board.dts": base % "phys = <&phy 0>; dmas = <&dma 0>;"})
        self.assertEqual(rc, 0, out)
        for prop in ("phys = <&ghost>;", "dmas = <&ghost 0>;",
                     "phys = <&phy>;", "dmas = <&dma 0 1>;",
                     "phys = <&dma 0>;", "dmas = <&phy 0>;"):
            with self.subTest(prop=prop):
                rc, out = self.run_tree({"board.dts": base % prop})
                self.assertEqual(rc, 1, out)

    def test_interrupt_parent_provider_and_irq_arity(self):
        base = ("/ { interrupt-parent = <&gic>; "
                "gic: intc@1 { interrupt-controller; "
                "#interrupt-cells = <3>; }; "
                "cons: dev@2 { interrupts = <%s>; "
                "status = \"disabled\"; }; };")
        rc, out = self.run_tree({"board.dts": base % "0 1 4"})
        self.assertEqual(rc, 0, out)
        self.assertIn("interrupts checked: 1", out)
        # mutant: specifier arity != #interrupt-cells must fail
        rc, out = self.run_tree({"board.dts": base % "0 1"})
        self.assertEqual(rc, 1, out)
        self.assertIn("IRQ-CELLS-ARITY", out)
        # mutant: provider label removed -> dangling must fail
        rc, out = self.run_tree({"board.dts": (base % "0 1 4").replace(
            "gic: intc@1", "intc@1")})
        self.assertEqual(rc, 1, out)
        self.assertIn("DANGLING", out)
        # cells without interrupt-controller is not a provider
        rc, out = self.run_tree({"board.dts": (base % "0 1 4").replace(
            "interrupt-controller; ", "")})
        self.assertEqual(rc, 1, out)
        self.assertIn("NOT-A-PROVIDER", out)

    def test_explicit_interrupt_parent_overrides_inherited(self):
        text = ("/ { interrupt-parent = <&gic>; "
                "gic: intc@1 { interrupt-controller; "
                "#interrupt-cells = <3>; }; "
                "pmic: m@2 { interrupt-controller; "
                "#interrupt-cells = <2>; status = \"disabled\"; }; "
                "rtc: r@3 { interrupt-parent = <&pmic>; "
                "interrupts = <9 0>; status = \"disabled\"; }; };")
        rc, out = self.run_tree({"board.dts": text})
        self.assertEqual(rc, 0, out)


if __name__ == "__main__":
    unittest.main()
