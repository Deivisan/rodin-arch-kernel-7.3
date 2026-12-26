"""Hosts MMC estrangeiros off (lane1852, NAO-FLASHABLE, HW=0).

Rodin so tem host mediatek,mt6899-mmc (CONFIG_MMC_MTK, nos disabled).
Host de outro SoC compilado =y/=m (ARMMMCI/SDHCI generico+ACPI/Arasan/
DW/Cadence/F_SDH30/SPI/Xenon) nao tem no DTS que o justifique e pode
probe via ACPI/SPI fora do DTB conferido: pin explicito off no
defconfig e no espelho seed-off, ban no storage-guard e pin conferido
no mini-build. Linha exata, nao substring: pin em comentario nao conta.
"""
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
FOREIGN = (
    "CONFIG_MMC_ARMMMCI", "CONFIG_MMC_SDHCI", "CONFIG_MMC_SDHCI_ACPI",
    "CONFIG_MMC_SDHCI_PLTFM", "CONFIG_MMC_SDHCI_OF_ARASAN",
    "CONFIG_MMC_SDHCI_OF_DWCMSHC", "CONFIG_MMC_SDHCI_CADENCE",
    "CONFIG_MMC_SDHCI_F_SDH30", "CONFIG_MMC_SPI", "CONFIG_MMC_DW",
    "CONFIG_MMC_DW_EXYNOS", "CONFIG_MMC_DW_HI3798CV200",
    "CONFIG_MMC_DW_K3", "CONFIG_MMC_SDHCI_XENON",
)


class TestMmcForeignDisabled(unittest.TestCase):
    def test_pins_exatos_defconfig_e_seed(self):
        for rel in ("arch/arm64/configs/rodin_defconfig",
                    "arch/arm64/configs/seed-off.config"):
            lines = (ROOT / rel).read_text().splitlines()
            self.assertIn("CONFIG_MMC_MTK=y", lines, rel)
            for sym in FOREIGN:
                self.assertIn(f"# {sym} is not set", lines, f"{rel}: {sym}")
                self.assertNotIn(f"{sym}=y", lines, f"{rel}: {sym}")
                self.assertNotIn(f"{sym}=m", lines, f"{rel}: {sym}")

    def test_ban_e_mini_build(self):
        guard = (ROOT / "scripts/check-rodin-storage-guard.py").read_text()
        mini = (ROOT / "scripts/ci/mini-build.sh").read_text()
        for sym in FOREIGN:
            self.assertIn(f'"{sym}"', guard, sym)
        self.assertIn("check-rodin-storage-guard.py", mini)
        self.assertIn("mt6899-storage.dtsi", mini)
        self.assertIn("seed-off.config", mini)


if __name__ == "__main__":
    unittest.main()
