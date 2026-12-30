"""Lane2-2129: clock provider nodes exact (NAO-FLASHABLE, HW=0).

scripts/check-rodin-clocks-provider.py counted disabled nodes
and voter phandles but let #clock-cells=<2>, a reg drift off
the unit-address, a clock-output-names swap and a pericfg id
renumber pass rc=0; it also ran in no CI shard. This test runs
the checker on the real tree and on mutated copies (only the
files the checker reads): every mutant must die rc=1. Nothing
flips to okay; no clock is enabled.
"""
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHECKER = "scripts/check-rodin-clocks-provider.py"
DTSI = "arch/arm64/boot/dts/mediatek/mt6899-clocks.dtsi"
PERI = "include/dt-bindings/clock/mt6899-pericfg-clk.h"
READS = [
    CHECKER, DTSI, PERI,
    "include/dt-bindings/clock/mt6899-clk.h",
    "include/dt-bindings/clock/mt6899-mmsys-clk.h",
    "drivers/clk/mediatek/clk-mt6899.c",
    "drivers/clk/mediatek/clk-mt6899-apmixedsys.c",
    "arch/arm64/configs/rodin_defconfig",
    "Documentation/devicetree/bindings/clock/"
    "mediatek,mt6899-clock.yaml",
    "Documentation/devicetree/bindings/clock/"
    "mediatek,mt6899-mmsys-clock.yaml",
]


def run_checker(root):
    return subprocess.run(
        [sys.executable, str(root / CHECKER), str(root)],
        capture_output=True, text=True, timeout=60)


class ClocksProviderCellsTest(unittest.TestCase):
    def mutant(self, rel, old, new):
        tmp = pathlib.Path(tempfile.mkdtemp(prefix="clkcells-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        for name in READS:
            dst = tmp / name
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, dst)
        target = tmp / rel
        text = target.read_text()
        self.assertIn(old, text)
        target.write_text(text.replace(old, new, 1))
        return run_checker(tmp)

    def test_real_tree_passes(self):
        proc = run_checker(ROOT)
        self.assertEqual(proc.returncode, 0, proc.stdout)

    def test_mutants_die(self):
        cases = [
            ("cells2", DTSI, "#clock-cells = <1>;",
             "#clock-cells = <2>;"),
            ("cells0_mmsys", DTSI,
             'compatible = "mediatek,mt6899-ovlsys_config",\n'
             '\t\t\t\t     "syscon";\n'
             "\t\t\treg = <0 0x14400000 0 0x1000>;\n"
             "\t\t\t#clock-cells = <1>;",
             'compatible = "mediatek,mt6899-ovlsys_config",\n'
             '\t\t\t\t     "syscon";\n'
             "\t\t\treg = <0 0x14400000 0 0x1000>;\n"
             "\t\t\t#clock-cells = <0>;"),
            ("reg_drift", DTSI, "reg = <0 0x1000c000 0 0x1000>;",
             "reg = <0 0x1000d000 0 0x1000>;"),
            ("output_names_swap", DTSI, '"apll2", "apll1"',
             '"apll1", "apll2"'),
            ("pericfg_renumber", PERI,
             "#define CLK_PERAOP_DMA_B_I2C\t\t38",
             "#define CLK_PERAOP_DMA_B_I2C\t\t39"),
            ("mm_hw_ccf_on_mmsys0", DTSI,
             'compatible = "mediatek,mt6899-mmsys0", "syscon";',
             'compatible = "mediatek,mt6899-mmsys0", "syscon";\n'
             "\t\t\tmediatek,mm-hw-ccf = <&mm_hw_ccf>;"),
            ("voter_on_pericfg", DTSI,
             'compatible = "mediatek,mt6899-pericfg_ao";',
             'compatible = "mediatek,mt6899-pericfg_ao";\n'
             "\t\t\tmediatek,hardware-voter = <&hw_ccf>;"),
            ("status_okay", DTSI, 'status = "disabled";',
             'status = "okay";'),
        ]
        for name, rel, old, new in cases:
            with self.subTest(mutant=name):
                proc = self.mutant(rel, old, new)
                self.assertEqual(proc.returncode, 1,
                                 name + " survived:\n"
                                 + proc.stdout)


if __name__ == "__main__":
    unittest.main()
