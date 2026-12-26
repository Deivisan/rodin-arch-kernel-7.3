"""Lane 16 spi0 HW-voter: checker PASS + mutacoes fail-closed (sem HW).

Adaptado na integracao p/ layout do repo (sem path-final/): o
checker aceita a raiz do repo como argumento e o default dele
(scripts/..) ja e a raiz. Mutacoes copiam so os 4 arquivos
checados p/ uma raiz temporaria.
"""
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts/check-rodin-spi0-hwv.py"
FILES = [
    "drivers/clk/mediatek/clk-mt6899.c",
    "include/dt-bindings/clock/mt6899-clk.h",
    "arch/arm64/boot/dts/mediatek/mt6899-clocks.dtsi",
    "Documentation/devicetree/bindings/clock/"
    "mediatek,mt6899-clock.yaml",
]
DRV, HDR, DTSI = FILES[0], FILES[1], FILES[2]


def run(root):
    return subprocess.run([sys.executable, "-B", str(CHECKER),
                           str(root)],
                          capture_output=True, text=True, timeout=30)


class TestSpi0Hwv(unittest.TestCase):
    def test_checker_pass(self):
        r = run(ROOT)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("PASS: 0 falhas", r.stdout)

    def mutate(self, rel, old, new):
        tmp = pathlib.Path(tempfile.mkdtemp(prefix="spi0hwv-"))
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        for f in FILES:
            dst = tmp / f
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / f, dst)
        p = tmp / rel
        s = p.read_text()
        self.assertIn(old, s)
        p.write_text(s.replace(old, new, 1))
        r = run(tmp)
        self.assertNotEqual(r.returncode, 0,
                            f"mutacao aceita: {old!r} -> {new!r}\n"
                            f"{r.stdout}")

    def test_mutations_fail_closed(self):
        cases = [
            (DRV, "MUX_GATE_HWV_FENC_CLR_SET_UPD(CLK_TOP_SPI0_BCLK_SEL,",
             "MUX_CLR_SET_UPD(CLK_TOP_SPI0_BCLK_SEL,"),
            (DRV, "24, 3, 31, CLK_CFG_UPDATE,", "24, 3, 30, CLK_CFG_UPDATE,"),
            (DRV, "#define HWV_CG_3_DONE\t\t0x1c0c",
             "#define HWV_CG_3_DONE\t\t0x1c10"),
            (DRV, "#define CKSTA_REG\t\t0x0230", "#define CKSTA_REG\t\t0x0234"),
            (DRV, '"univpll_d6_d4",\n\t"univpll_d5_d4",',
             '"univpll_d5_d4",\n\t"univpll_d6_d4",'),
            (DRV, "return false;", "return true;"),
            (DRV, "if (hwv_regmap) {", "if (true) {"),
            (HDR, "#define CLK_TOP_SPI0_BCLK_SEL\t\t27",
             "#define CLK_TOP_SPI0_BCLK_SEL\t\t28"),
            (DTSI, 'mediatek,hardware-voter = <&hw_ccf>;\n\t\t\t'
             'status = "disabled";',
             'mediatek,hardware-voter = <&hw_ccf>;\n\t\t\t'
             'status = "okay";'),
        ]
        for rel, old, new in cases:
            with self.subTest(old=old[:40]):
                self.mutate(rel, old, new)

    def test_phandle_removed_fails(self):
        self.mutate(DTSI, "mediatek,hardware-voter = <&hw_ccf>;", "")


if __name__ == "__main__":
    unittest.main()
