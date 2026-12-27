#!/usr/bin/env python3
"""reposicao-1612 ccci-modem: build wiring do skeleton CCCI.

Furo medido no HEAD 39a3205: nenhum checker/teste modem lia
drivers/misc/mediatek/ccci/Makefile.mt6899-ccci (so mini-build
latente, patch 0134 e needles do driver_build citavam o nome).
Trocar obj-$(CONFIG_MTK_CCCI_MT6899) por obj-y compilava o
skeleton com o pin CONFIG off; obj-m criava a superficie de
modulo/autoload que o Kconfig bool existe p/ negar. Idem
select/imply/def_bool no Kconfig e MODULE_FIRMWARE no driver
passavam em todos os 4 checkers modem.

NAO-FLASHABLE, HW=0: offline, sem flip, sem boot/flash/UFS.
Anti-orfa: nome casa tests/test_73_real_*.py do CI.
"""
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "check_ccci_skeleton",
    ROOT / "scripts" / "check-rodin-modem-ccci-skeleton.py")
checker = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(checker)

MAKEFILE = ROOT / checker.PATHS["makefile"]
KCONFIG = ROOT / checker.PATHS["kconfig"]
DRIVER = ROOT / checker.PATHS["driver"]


def audit(makefile=None, kconfig=None, driver=None):
    return checker.audit_build_wiring(
        MAKEFILE.read_text() if makefile is None else makefile,
        KCONFIG.read_text() if kconfig is None else kconfig,
        DRIVER.read_text() if driver is None else driver)


class TestCcciBuildWiring(unittest.TestCase):
    def test_base_real_passa(self):
        self.assertIn("makefile", checker.PATHS)
        self.assertEqual(audit(), [])

    def test_mutante_obj_y_falha(self):
        mut = MAKEFILE.read_text().replace(
            "obj-$(CONFIG_MTK_CCCI_MT6899)", "obj-y")
        self.assertTrue(any("makefile" in e for e in audit(makefile=mut)))

    def test_mutante_obj_m_falha(self):
        mut = MAKEFILE.read_text().replace(
            "obj-$(CONFIG_MTK_CCCI_MT6899)", "obj-m")
        self.assertTrue(audit(makefile=mut))

    def test_mutante_obj_extra_falha(self):
        mut = MAKEFILE.read_text() + "obj-y += ccci-helper.o\n"
        self.assertTrue(audit(makefile=mut))

    def test_mutante_kconfig_select_imply_defbool_falha(self):
        for kw in ("select WWAN", "imply WWAN", "def_bool y",
                   "def_tristate y"):
            mut = KCONFIG.read_text().replace(
                "\tdepends on OF\n", f"\tdepends on OF\n\t{kw}\n")
            self.assertTrue(audit(kconfig=mut), kw)

    def test_mutante_module_firmware_falha(self):
        mut = DRIVER.read_text() + '\nMODULE_FIRMWARE("md.img");\n'
        self.assertTrue(any("MODULE_FIRMWARE" in e
                            for e in audit(driver=mut)))


if __name__ == "__main__":
    unittest.main()
