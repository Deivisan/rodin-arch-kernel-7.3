#!/usr/bin/env python3
# Mutant tests for check-rodin-ufs-mt6899-driver.py.
# NAO-FLASHABLE, HW=0, zero escrita UFS. Mutants are applied to
# in-memory copies of the real source texts; every mutant must
# make the checker fail, the unmutated tree must pass.
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "ufs_checker", ROOT / "scripts/check-rodin-ufs-mt6899-driver.py")
checker = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(checker)


def load_texts():
    return {rel: (ROOT / rel).read_text() for rel in checker.FILES}


class UfsMt6899DriverTest(unittest.TestCase):
    def setUp(self):
        self.texts = load_texts()

    def mutant(self, rel, old, new):
        texts = dict(self.texts)
        self.assertIn(old, texts[rel], f"mutant anchor gone: {old!r}")
        texts[rel] = texts[rel].replace(old, new, 1)
        self.assertTrue(checker.check_texts(texts),
                        f"mutant survived: {rel} {old!r} -> {new!r}")

    def test_real_tree_passes(self):
        self.assertEqual(checker.check_texts(self.texts), [])
        self.assertEqual(checker.check(ROOT), [])

    def test_flip_write_lock_fails(self):
        self.mutant(checker.GATE, "#define UFS_MT6899_WRITE_ENABLED 0",
                    "#define UFS_MT6899_WRITE_ENABLED 1")

    def test_flip_device_lock_fails(self):
        self.mutant(checker.GATE, "#define UFS_MT6899_DEVICE_ENABLED 0",
                    "#define UFS_MT6899_DEVICE_ENABLED 1")

    def test_reg_addr_phy_window_fails(self):
        self.mutant(checker.GATE, "reg_addr != 0x112b0000",
                    "reg_addr != 0x112a0000")

    def test_clock_names_short_fails(self):
        self.mutant(checker.GATE, "clock_names != 13",
                    "clock_names != 12")

    def test_obj_y_fails(self):
        self.mutant(checker.MK, "obj-$(CONFIG_SCSI_UFS_MT6899_GATE)",
                    "obj-y")

    def test_extra_object_fails(self):
        self.mutant(checker.MK, "ufs-mt6899.o",
                    "ufs-mt6899.o ufs-mt6899-dbg.o")

    def test_config_flip_y_fails(self):
        self.mutant(checker.CFG,
                    "# CONFIG_SCSI_UFS_MT6899_GATE is not set",
                    "CONFIG_SCSI_UFS_MT6899_GATE=y")

    def test_config_flip_m_fails(self):
        self.mutant(checker.CFG,
                    "# CONFIG_SCSI_UFS_MT6899_GATE is not set",
                    "CONFIG_SCSI_UFS_MT6899_GATE=m")

    def test_kconfig_default_y_fails(self):
        self.mutant(checker.KCFG, "\tdefault n", "\tdefault y")

    def test_kconfig_select_ufshcd_fails(self):
        self.mutant(checker.KCFG, "\tdefault n",
                    "\tselect SCSI_UFSHCD\n\tdefault n")

    def test_probe_return_zero_fails(self):
        self.mutant(checker.DRV, "return ufs_mt6899_probe_gate_ctx(&ctx);",
                    "return 0;")

    def test_mmio_write_fails(self):
        self.mutant(checker.DRV, "return ufs_mt6899_probe_gate_ctx(&ctx);",
                    "writel(1, NULL);\n\treturn ufs_mt6899_probe_gate_ctx(&ctx);")

    def test_host_alloc_fails(self):
        self.mutant(checker.DRV, "return ufs_mt6899_probe_gate_ctx(&ctx);",
                    "scsi_host_alloc(NULL, 0);\n"
                    "\treturn ufs_mt6899_probe_gate_ctx(&ctx);")
    def test_missing_makefile_fails(self):
        texts = dict(self.texts)
        texts[checker.MK] = ""
        self.assertTrue(checker.check_texts(texts))

    def test_dts_ufshci_okay_fails(self):
        # Anchor on the ufshci block tail so the mutant flips
        # only the host node, not an earlier storage node.
        self.mutant(checker.DTS,
                    'phy-names = "ufsphy";\n\t\t\tstatus = "disabled";',
                    'phy-names = "ufsphy";\n\t\t\tstatus = "okay";')

    def test_dts_ufsphy_okay_fails(self):
        self.mutant(checker.DTS,
                    'mphy-ver = <1>;\n\t\t\tstatus = "disabled";',
                    'mphy-ver = <1>;\n\t\t\tstatus = "okay";')

    def test_dts_ufshci_status_removed_fails(self):
        self.mutant(checker.DTS,
                    'phy-names = "ufsphy";\n\t\t\tstatus = "disabled";',
                    'phy-names = "ufsphy";')

    # noite-1109-c3 lane07: all of these survived the old
    # substring pins (probe success / built-in / stack pull).
    def test_enodev_redefined_zero_fails(self):
        self.mutant(checker.GATE, "#define UFS_MT6899_WRITE_ENABLED 0",
                    "#define ENODEV 0\n"
                    "#define UFS_MT6899_WRITE_ENABLED 0")

    def test_lock_undef_redefine_fails(self):
        self.mutant(checker.GATE,
                    "#define UFS_MT6899_DEVICE_ENABLED 0",
                    "#define UFS_MT6899_DEVICE_ENABLED 0\n"
                    "#undef UFS_MT6899_WRITE_ENABLED\n"
                    "#define UFS_MT6899_WRITE_ENABLED 1")

    def test_probe_dead_gate_paren_zero_fails(self):
        self.mutant(checker.DRV, "return ufs_mt6899_probe_gate_ctx(&ctx);",
                    "if (0) return ufs_mt6899_probe_gate_ctx(&ctx);\n"
                    "\treturn (0);")

    def test_kconfig_dup_default_y_first_fails(self):
        self.mutant(checker.KCFG, "\tdefault n",
                    "\tdefault y\n\tdefault n")

    def test_kconfig_imply_ufshcd_fails(self):
        self.mutant(checker.KCFG, "\tdefault n",
                    "\timply SCSI_UFSHCD\n\tdefault n")

    def test_kconfig_second_config_phy_fails(self):
        self.mutant(checker.KCFG, "\tdefault n",
                    "\tdefault n\n\nconfig PHY_MTK_UFS\n"
                    "\tdefault y")

    def test_makefile_config_assign_y_fails(self):
        self.mutant(checker.MK, "obj-$(CONFIG_SCSI_UFS_MT6899_GATE)",
                    "CONFIG_SCSI_UFS_MT6899_GATE := y\n"
                    "obj-$(CONFIG_SCSI_UFS_MT6899_GATE)")

    def test_cfg_mediatek_flip_fails(self):
        self.mutant(checker.CFG,
                    "# CONFIG_SCSI_UFS_MEDIATEK is not set",
                    "# CONFIG_SCSI_UFS_MEDIATEK is not set\n"
                    "CONFIG_SCSI_UFS_MEDIATEK=y")

    def test_dts_status_ok_duplicate_fails(self):
        self.mutant(checker.DTS,
                    'phy-names = "ufsphy";\n\t\t\tstatus = "disabled";',
                    'phy-names = "ufsphy";\n\t\t\tstatus = "disabled";'
                    '\n\t\t\tstatus = "ok";')

    def test_missing_dts_fails(self):
        texts = dict(self.texts)
        texts[checker.DTS] = ""
        self.assertTrue(checker.check_texts(texts))

if __name__ == "__main__":
    unittest.main()
