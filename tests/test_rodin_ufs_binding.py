#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Mutacoes do checker UFS binding fail-closed (HW=0, sem HW)."""
import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "check_rodin_ufs_binding",
    ROOT / "scripts/check-rodin-ufs-binding.py")
checker = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(checker)

STORAGE = """
/ { soc {
 ufscfg_ao_clk: syscon@112b8000 {
  compatible = "mediatek,mt6899-ufscfg_ao", "syscon";
  reg = <0 0x112b8000 0 0x1000>;
  #clock-cells = <1>;
  status = "disabled";
 };
 ufscfg_pdn_clk: syscon@112bb000 {
  compatible = "mediatek,mt6899-ufscfg_pdn", "syscon";
  reg = <0 0x112bb000 0 0x1000>;
  #clock-cells = <1>;
  status = "disabled";
 };
 mmc1: mmc@11240000 {
  compatible = "mediatek,mt6899-mmc"; status = "disabled"; };
 mmc2: mmc@11242000 {
  compatible = "mediatek,mt6899-mmc"; status = "disabled"; };
 ufsphy: ufsphy@112a0000 {
  compatible = "mediatek,mt6899-ufsphy";
  reg = <0 0x112a0000 0 0x10000>;
  #phy-cells = <0>;
  mediatek,mphy-ver = <1>;
  status = "disabled";
 };
 ufshci: ufshci@112b0000 {
  compatible = "mediatek,mt6899-ufshci";
  reg = <0 0x112b0000 0 0x2a00>;
  interrupts = <GIC_SPI 707 IRQ_TYPE_LEVEL_HIGH>,
               <GIC_SPI 716 IRQ_TYPE_LEVEL_HIGH>,
               <GIC_SPI 717 IRQ_TYPE_LEVEL_HIGH>,
               <GIC_SPI 718 IRQ_TYPE_LEVEL_HIGH>,
               <GIC_SPI 719 IRQ_TYPE_LEVEL_HIGH>,
               <GIC_SPI 720 IRQ_TYPE_LEVEL_HIGH>,
               <GIC_SPI 721 IRQ_TYPE_LEVEL_HIGH>,
               <GIC_SPI 722 IRQ_TYPE_LEVEL_HIGH>,
               <GIC_SPI 723 IRQ_TYPE_LEVEL_HIGH>;
  phys = <&ufsphy>;
  phy-names = "ufsphy";
  status = "disabled";
 };
}; };
"""
RODIN = ('chosen { bootargs = "console=ttyS0"; };\n'
         '&ufshci { status = "disabled"; };\n')
DEFCONFIG = ("# CONFIG_SCSI_UFS_MEDIATEK is not set\n"
             "# CONFIG_SCSI_UFS_BSG is not set\n"
             "# CONFIG_PHY_MTK_UFS is not set\n"
             "# CONFIG_BLK_DEV_SD is not set\n")


def bindings(mutate=None):
    out = {}
    for rel in checker.BINDINGS:
        text = (ROOT / rel).read_text()
        out[rel] = mutate(rel, text) if mutate else text
    return out


class UfsBinding(unittest.TestCase):
    def errs(self, storage=STORAGE, rodin=RODIN, defconfig=DEFCONFIG,
             mutate=None):
        return checker.evaluate(bindings(mutate), storage, rodin,
                                defconfig)

    def test_pass(self):
        self.assertEqual(self.errs(), [])

    def test_mutacao_okay(self):
        bad = STORAGE.replace('phy-names = "ufsphy";\n  status = "disabled";',
                              'phy-names = "ufsphy";\n  status = "okay";')
        self.assertTrue(self.errs(storage=bad))

    def test_mutacao_sem_status(self):
        bad = STORAGE.replace(
            'mediatek,mphy-ver = <1>;\n  status = "disabled";',
            'mediatek,mphy-ver = <1>;')
        self.assertTrue(self.errs(storage=bad))

    def test_mutacao_fallback_mt8183(self):
        bad = STORAGE.replace('"mediatek,mt6899-ufshci"',
                              '"mediatek,mt6899-ufshci", '
                              '"mediatek,mt8183-ufshci"')
        self.assertTrue(self.errs(storage=bad))

    def test_mutacao_driver_y(self):
        bad = DEFCONFIG.replace("# CONFIG_SCSI_UFS_MEDIATEK is not set",
                                "CONFIG_SCSI_UFS_MEDIATEK=y")
        self.assertTrue(self.errs(defconfig=bad))

    def test_mutacao_phy_mtk_ufs_y(self):
        bad = DEFCONFIG.replace("# CONFIG_PHY_MTK_UFS is not set",
                                "CONFIG_PHY_MTK_UFS=y")
        self.assertTrue(self.errs(defconfig=bad))

    def test_mutacao_blk_dev_sd_y(self):
        bad = DEFCONFIG.replace("# CONFIG_BLK_DEV_SD is not set",
                                "CONFIG_BLK_DEV_SD=y")
        self.assertTrue(self.errs(defconfig=bad))

    def test_mutacao_root_mount(self):
        bad = RODIN.replace("console=ttyS0",
                            "console=ttyS0 root=/dev/sda1")
        self.assertTrue(self.errs(rodin=bad))

    def test_mutacao_binding_status_okay(self):
        def mut(rel, text):
            return text.replace("const: disabled", "const: okay") \
                if "ufs/mediatek" in rel else text
        self.assertTrue(self.errs(mutate=mut))

    def test_mutacao_binding_sem_required_status(self):
        def mut(rel, text):
            return text.replace("  - status\n", "") \
                if "ufsphy" in rel else text
        self.assertTrue(self.errs(mutate=mut))

    def test_mutacao_exemplo_okay(self):
        def mut(rel, text):
            return text.replace('status = "disabled";',
                                'status = "okay";') \
                if "ufscfg" in rel else text
        self.assertTrue(self.errs(mutate=mut))

    def test_mutacao_reg_trocado(self):
        bad = STORAGE.replace("reg = <0 0x112b0000 0 0x2a00>;",
                              "reg = <0 0x112b0000 0 0x1000>;")
        self.assertTrue(self.errs(storage=bad))

    def test_mutacao_irq_trocada(self):
        bad = STORAGE.replace(
            "               <GIC_SPI 723 IRQ_TYPE_LEVEL_HIGH>;",
            "               <GIC_SPI 722 IRQ_TYPE_LEVEL_HIGH>;")
        self.assertTrue(self.errs(storage=bad))

    def test_mutacao_irq_do_meio_trocada(self):
        bad = STORAGE.replace("GIC_SPI 718", "GIC_SPI 999")
        self.assertTrue(self.errs(storage=bad))

    def test_mutacao_irq_do_meio_duplicada(self):
        bad = STORAGE.replace("GIC_SPI 718", "GIC_SPI 717")
        self.assertTrue(self.errs(storage=bad))

    def test_mutacao_irq_fora_de_ordem(self):
        bad = STORAGE.replace("GIC_SPI 717", "GIC_SPI XXX") \
            .replace("GIC_SPI 722", "GIC_SPI 717") \
            .replace("GIC_SPI XXX", "GIC_SPI 722")
        self.assertTrue(self.errs(storage=bad))

    def test_mutacao_irq_tipo_do_meio(self):
        bad = STORAGE.replace(
            "<GIC_SPI 718 IRQ_TYPE_LEVEL_HIGH>",
            "<GIC_SPI 718 IRQ_TYPE_EDGE_RISING>")
        self.assertTrue(self.errs(storage=bad))

    def test_mutacao_provider_em_disabled(self):
        bad = STORAGE.replace(
            'phy-names = "ufsphy";',
            'phy-names = "ufsphy";\n  clocks = <&ufscfg_ao_clk 1>;')
        self.assertTrue(self.errs(storage=bad))

    def test_mutacao_override_rodin_okay(self):
        bad = RODIN.replace('&ufshci { status = "disabled"; };',
                            '&ufshci { status = "okay"; };')
        self.assertTrue(self.errs(rodin=bad))

    def test_mutacao_binding_aberto(self):
        def mut(rel, text):
            return text.replace("unevaluatedProperties: false",
                                "unevaluatedProperties: true") \
                if "ufsphy" in rel else text
        self.assertTrue(self.errs(mutate=mut))


if __name__ == "__main__":
    unittest.main()
