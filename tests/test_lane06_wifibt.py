#!/usr/bin/env python3
import shutil, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
CHECKER = ROOT / "lab/lane06/checker.py"
def run(root): return subprocess.run([sys.executable, str(CHECKER), str(root)],
                                     capture_output=True, text=True)
class Lane06(unittest.TestCase):
    def mutated(self, rel, old, new):
        td = tempfile.mkdtemp(); dst = Path(td) / "tree"
        shutil.copytree(ROOT, dst)
        p = dst / rel; p.write_text(p.read_text().replace(old, new, 1))
        return run(dst)
    def test_checker_passes(self):
        r = run(ROOT); self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("PASS lane06-wifibt", r.stdout)
    def test_status_okay_fails(self):
        r = self.mutated("arch/arm64/boot/dts/mediatek/mt6899-wifibt.dtsi",
                         'status = "disabled"', 'status = "okay"')
        self.assertNotEqual(r.returncode, 0)
    def test_config_enabled_fails(self):
        r = self.mutated("arch/arm64/configs/rodin-73-wifibt.config",
                         "# CONFIG_MTK_WIFIBT_MT6899 is not set",
                         "CONFIG_MTK_WIFIBT_MT6899=y")
        self.assertNotEqual(r.returncode, 0)
    def test_ioremap_fails(self):
        r = self.mutated("drivers/misc/mediatek/connectivity/mtk-wifibt-mt6899.c",
                         "return -EOPNOTSUPP;", "ioremap(0, 0); return -EOPNOTSUPP;")
        self.assertNotEqual(r.returncode, 0)
    def test_irq_drift_fails(self):
        r = self.mutated("arch/arm64/boot/dts/mediatek/mt6899-wifibt.dtsi",
                         "GIC_SPI 437", "GIC_SPI 438")
        self.assertNotEqual(r.returncode, 0)
    def test_reg_drift_fails(self):
        r = self.mutated("drivers/misc/mediatek/connectivity/mtk-wifibt-mt6899.c",
                         '"bgfsys", 0x18800000', '"bgfsys", 0x18801000')
        self.assertNotEqual(r.returncode, 0)
if __name__ == "__main__": unittest.main()
