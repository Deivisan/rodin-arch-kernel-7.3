#!/usr/bin/env python3
# Lane1786: DMA/APDMA/CQDMA fail-closed (NAO-FLASHABLE, HW=0).
# Positivo na arvore real + negativos mutando copia temp: cada
# mutacao tem que fazer o checker falhar (rc != 0), nunca passar.
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKER = ROOT / "scripts/check-rodin-dma-disabled.py"
KEEP = (
    "arch/arm64/boot/dts/mediatek", "arch/arm64/configs/rodin_defconfig",
    "arch/arm64/configs/rodin-73-dma.config",
    "scripts/check-rodin-dma-disabled.py",
)


def run(root):
    return subprocess.run(
        [sys.executable, str(root / "scripts/check-rodin-dma-disabled.py"),
         "--root", str(root)], capture_output=True, text=True, timeout=30)


class DmaDisabled(unittest.TestCase):
    def copy(self):
        tmp = Path(tempfile.mkdtemp(prefix="l1786-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        for rel in KEEP:
            src, dst = ROOT / rel, tmp / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            if src.is_dir():
                shutil.copytree(src, dst)
            else:
                shutil.copy2(src, dst)
        return tmp

    def mutate(self, rel, old, new):
        tmp = self.copy()
        p = tmp / rel
        text = p.read_text()
        self.assertIn(old, text, f"ancora ausente em {rel}: {old!r}")
        p.write_text(text.replace(old, new, 1))
        return tmp

    def test_positivo_arvore_real(self):
        r = run(ROOT)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_neg_apdma_okay_board(self):
        tmp = self.mutate("arch/arm64/boot/dts/mediatek/mt6899-rodin.dts",
                          '&apdma {\n\tstatus = "disabled";',
                          '&apdma {\n\tstatus = "okay";')
        self.assertNotEqual(run(tmp).returncode, 0)

    def test_neg_consumidor_dmas(self):
        tmp = self.mutate("arch/arm64/boot/dts/mediatek/mt6899.dtsi",
                          'status = "disabled";\n\t\t};\n\n\t\t/*\n\t\t * Vendor pinctrl',
                          'status = "disabled";\n\t\t};\n\t\tx { dmas = <&apdma 0>; };\n\n\t\t/*\n\t\t * Vendor pinctrl')
        self.assertNotEqual(run(tmp).returncode, 0)

    def test_neg_cqdma_no_dts(self):
        tmp = self.mutate("arch/arm64/boot/dts/mediatek/mt6899.dtsi",
                          "apdma: dma-controller@11300e80",
                          "cqdma: dma-controller@11300e80")
        self.assertNotEqual(run(tmp).returncode, 0)

    def test_neg_apdma_m_defconfig(self):
        tmp = self.mutate("arch/arm64/configs/rodin_defconfig",
                          "# CONFIG_MTK_UART_APDMA is not set",
                          "CONFIG_MTK_UART_APDMA=m")
        self.assertNotEqual(run(tmp).returncode, 0)

    def test_neg_cqdma_y_fragmento(self):
        tmp = self.mutate("arch/arm64/configs/rodin-73-dma.config",
                          "# CONFIG_MTK_CQDMA is not set",
                          "CONFIG_MTK_CQDMA=y")
        self.assertNotEqual(run(tmp).returncode, 0)

    def test_neg_pin_removido(self):
        tmp = self.mutate("arch/arm64/configs/rodin_defconfig",
                          "# CONFIG_PL330_DMA is not set\n", "")
        self.assertNotEqual(run(tmp).returncode, 0)


if __name__ == "__main__":
    unittest.main()
