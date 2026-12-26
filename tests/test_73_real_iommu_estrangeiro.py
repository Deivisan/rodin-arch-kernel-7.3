#!/usr/bin/env python3
# Lane1823: IOMMU estrangeiro (ARM SMMU & cia) fora do rodin.
# NAO-FLASHABLE, HW=0. Mutacoes em copia temporaria; o repo real
# nunca e tocado. Cada mutacao tem que derrubar o checker.
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts/check-rodin-iommu-estrangeiro.py"
CONFIGS = ("arch/arm64/configs/rodin_defconfig",
           "arch/arm64/configs/seed-off.config")


class IommuEstrangeiroTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="l1823-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for rel in CONFIGS:
            dst = self.tmp / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / rel, dst)
        dts_src = ROOT / "arch/arm64/boot/dts/mediatek"
        dts_dst = self.tmp / "arch/arm64/boot/dts/mediatek"
        dts_dst.mkdir(parents=True)
        for arq in dts_src.glob("mt6899*.dts*"):
            shutil.copyfile(arq, dts_dst / arq.name)

    def roda(self):
        return subprocess.run(
            [sys.executable, str(CHECKER), "--root", str(self.tmp)],
            capture_output=True, text=True).returncode

    def muta(self, rel, velho, novo):
        path = self.tmp / rel
        texto = path.read_text()
        self.assertIn(velho, texto, f"{rel}: ancora ausente {velho!r}")
        path.write_text(texto.replace(velho, novo, 1))

    def test_pristine_passa(self):
        self.assertEqual(self.roda(), 0)

    def test_arm_smmu_y_falha(self):
        self.muta(CONFIGS[0], "# CONFIG_ARM_SMMU is not set",
                  "CONFIG_ARM_SMMU=y")
        self.assertNotEqual(self.roda(), 0)

    def test_pmu_m_so_no_seed_falha(self):
        # PMU nem depende do V3: religar so no espelho tambem cai.
        self.muta(CONFIGS[1], "# CONFIG_ARM_SMMU_V3_PMU is not set",
                  "CONFIG_ARM_SMMU_V3_PMU=m")
        self.assertNotEqual(self.roda(), 0)

    def test_pin_removido_falha(self):
        self.muta(CONFIGS[0], "# CONFIG_QCOM_IOMMU is not set\n", "")
        self.assertNotEqual(self.roda(), 0)

    def test_pin_duplicado_falha(self):
        self.muta(CONFIGS[0], "# CONFIG_ARM_SMMU_V3 is not set",
                  "# CONFIG_ARM_SMMU_V3 is not set\n"
                  "# CONFIG_ARM_SMMU_V3 is not set")
        self.assertNotEqual(self.roda(), 0)

    def test_arch_qcom_falha(self):
        path = self.tmp / CONFIGS[0]
        path.write_text(path.read_text() + "CONFIG_ARCH_QCOM=y\n")
        self.assertNotEqual(self.roda(), 0)

    def test_compatible_smmu_no_dts_falha(self):
        rel = "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts"
        path = self.tmp / rel
        path.write_text(path.read_text() +
                        '\n/ { smmu { compatible = "arm,smmu-v3"; }; };\n')
        self.assertNotEqual(self.roda(), 0)


if __name__ == "__main__":
    unittest.main()
