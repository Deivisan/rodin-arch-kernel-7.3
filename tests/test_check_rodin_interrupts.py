#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Tests for check_rodin_interrupts.py (fail-closed, no push).

Positive: the real consolidated DTS passes.  Negatives: mutations
on a throwaway copy of the mediatek DTS dir must be rejected.
Run: python3 -m unittest -v test_check_rodin_interrupts
"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
CHECKER = HERE.parent / "scripts" / "check_rodin_interrupts.py"
MEDIATEK = (HERE.parent / "arch" / "arm64" / "boot" / "dts"
            / "mediatek")


def run(dts=None):
    cmd = [sys.executable, str(CHECKER)] + ([str(dts)] if dts else [])
    return subprocess.run(cmd, capture_output=True, text=True, timeout=60)


class CheckerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="orch1-07-irq-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.dir = self.tmp / "mediatek"
        self.dir.mkdir()
        for f in MEDIATEK.iterdir():
            if f.suffix in (".dts", ".dtsi"):
                shutil.copy2(f, self.dir / f.name)
        self.board = self.dir / "mt6899-rodin.dts"

    def mutate(self, name, old, new):
        p = self.dir / name
        text = p.read_text()
        self.assertIn(old, text, f"{old!r} not in {name}")
        p.write_text(text.replace(old, new, 1))

    def assertRejected(self, needle):
        r = run(self.board)
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertIn(needle, r.stdout)

    def test_real_tree_passes(self):
        r = run()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("PASS interrupts:", r.stdout)
        self.assertIn("EINT SPI910 disabled", r.stdout)

    def test_copy_passes(self):
        self.assertEqual(run(self.board).returncode, 0)

    def test_duplicate_spi_other_node_rejected(self):
        # uart0 SPI 761 -> 762 collides with uart1 (different node).
        self.mutate("mt6899.dtsi", "GIC_SPI 761", "GIC_SPI 762")
        self.assertRejected("duplicate SPI 762")

    def test_spi_out_of_range_rejected(self):
        self.mutate("mt6899.dtsi", "GIC_SPI 761", "GIC_SPI 988")
        self.assertRejected("SPI 988 > 987")

    def test_ppi_out_of_range_rejected(self):
        self.mutate("mt6899.dtsi", "GIC_PPI 9", "GIC_PPI 16")
        self.assertRejected("PPI 16 > 15")

    def test_edge_type_rejected(self):
        self.mutate("mt6899.dtsi", "GIC_SPI 761 IRQ_TYPE_LEVEL_HIGH",
                    "GIC_SPI 761 IRQ_TYPE_EDGE_RISING")
        self.assertRejected("!= LEVEL_HIGH")

    def test_gic_cells_4_rejected(self):
        self.mutate("mt6899.dtsi", "#interrupt-cells = <3>;",
                    "#interrupt-cells = <4>;")
        self.assertRejected("#interrupt-cells")

    def test_bare_1cell_specifier_rejected(self):
        # Regression: the old mt6368 interrupts = <5> under the
        # 3-cell GIC parent.
        self.mutate("mt6899.dtsi", 'compatible = "mediatek,mt6368";',
                    'compatible = "mediatek,mt6368";\n'
                    '\t\t\t\tinterrupts = <5>;')
        self.assertRejected("malformed/non-GIC")

    def test_interrupts_extended_rejected(self):
        self.mutate("mt6899.dtsi", "interrupts = <GIC_SPI 761",
                    "interrupts-extended = <&pio 253 0>;\n"
                    "\t\t\tinterrupts = <GIC_SPI 761")
        self.assertRejected("interrupts-extended present")

    def test_eint_enabled_rejected(self):
        self.mutate("mt6899-gpio-eint.dtsi",
                    "interrupts = <0 910 4>",
                    "interrupts = <0 910 4>;\n\t\t\tinterrupt-controller")
        self.assertRejected("must not be interrupt-controller")

    def test_eint_spi_changed_rejected(self):
        self.mutate("mt6899-gpio-eint.dtsi", "<0 910 4>", "<0 911 4>")
        self.assertRejected("want GIC_SPI 910")

    def test_mediatek_eint_phandle_rejected(self):
        self.mutate("mt6899.dtsi", "gpio-ranges = <&pio 0 0 235>;",
                    "gpio-ranges = <&pio 0 0 235>;\n"
                    "\t\t\tmediatek,eint = <&eint>;")
        self.assertRejected("mediatek,eint")

    def test_orphan_fragment_rejected(self):
        (self.dir / "mt6899-bogus.dtsi").write_text("/* orphan */\n")
        self.assertRejected("orphan fragments")

    def test_including_apu_iommu_power_rejected(self):
        self.mutate("mt6899.dtsi", '#include "mt6899-iommu-smi.dtsi"',
                    '#include "mt6899-iommu-smi.dtsi"\n'
                    '#include "mt6899-apu-iommu-power.dtsi"')
        self.assertRejected("apu-iommu-power")

    def test_new_interrupt_parent_rejected(self):
        self.mutate("mt6899.dtsi", "interrupts = <GIC_SPI 761",
                    "interrupt-parent = <&pio>;\n"
                    "\t\t\tinterrupts = <GIC_SPI 761")
        self.assertRejected("interrupt-parents")

    # --- lane03: EINT matrix / gap / IRQ145 / malformed shape ---
    def test_gap_pin_145_in_matrix_rejected(self):
        self.mutate("mt6899-gpio-eint.dtsi", "<130 1 45 0>,<235 4 0 0>",
                    "<130 1 45 0>,<145 4 21 0>,<235 4 0 0>")
        self.assertRejected("gap 131-234")

    def test_gap_boundary_131_and_234_rejected(self):
        for pin in ("131", "234"):
            with self.subTest(pin=pin):
                self.setUp()
                self.mutate("mt6899-gpio-eint.dtsi",
                            "<130 1 45 0>,<235 4 0 0>",
                            f"<130 1 45 0>,<{pin} 4 21 0>,<235 4 0 0>")
                self.assertRejected("gap 131-234")

    def test_duplicate_instance_index_rejected(self):
        # Pin 9 (touch) is <9 3 6 1>; collide with pin 8 <8 3 5 1>.
        self.mutate("mt6899-gpio-eint.dtsi", "<9 3 6 1>", "<9 3 5 1>")
        self.assertRejected("duplicate (instance, index)")

    def test_debounce_outside_0_34_rejected(self):
        self.mutate("mt6899-gpio-eint.dtsi", "<35 1 7 0>", "<35 1 7 1>")
        self.assertRejected("debounce")

    def test_instance_num_mismatch_rejected(self):
        self.mutate("mt6899-gpio-eint.dtsi",
                    "mediatek,instance-num = <5>",
                    "mediatek,instance-num = <4>")
        self.assertRejected("instance-num")

    def test_malformed_pins_tuple_rejected(self):
        self.mutate("mt6899-gpio-eint.dtsi", "<9 3 6 1>", "<9 3 6>")
        self.assertRejected("malformed mediatek,pins")

    def test_pcie_eint_irq145_routed_rejected(self):
        self.mutate("mt6899-pcie.dtsi",
                    'compatible = "mediatek,pcie-eint-wake";',
                    'compatible = "mediatek,pcie-eint-wake";\n'
                    '\t\tinterrupt-parent = <&pio>;\n'
                    '\t\tinterrupts = <145 2>;')
        self.assertRejected("IRQ145")

    def test_pcie_eint_enabled_rejected(self):
        self.mutate("mt6899-pcie.dtsi",
                    'compatible = "mediatek,pcie-eint-wake";\n'
                    '\t\tstatus = "disabled";',
                    'compatible = "mediatek,pcie-eint-wake";\n'
                    '\t\tstatus = "okay";')
        self.assertRejected("IRQ145")

    def test_string_interrupts_rejected(self):
        self.mutate("mt6899.dtsi", "interrupts = <GIC_SPI 761 IRQ_TYPE_LEVEL_HIGH>;",
                    'interrupts = "uart0";')
        self.assertRejected("malformed interrupts")

    def test_missing_comma_interrupts_rejected(self):
        self.mutate("mt6899.dtsi", "interrupts = <GIC_SPI 761 IRQ_TYPE_LEVEL_HIGH>;",
                    "interrupts = <GIC_SPI 761 IRQ_TYPE_LEVEL_HIGH> "
                    "<GIC_SPI 900 IRQ_TYPE_LEVEL_HIGH>;")
        self.assertRejected("malformed interrupts")

    def test_4cell_vendor_specifier_rejected(self):
        self.mutate("mt6899-gpio-eint.dtsi", "<0 910 4>", "<0 910 4 0>")
        self.assertRejected("malformed/non-GIC")

    def test_missing_board_fails_closed(self):
        r = run(self.dir / "nope.dts")
        self.assertEqual(r.returncode, 2)


if __name__ == "__main__":
    unittest.main()
