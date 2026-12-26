#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Lane1803 memoria: positivo nos arquivos reais + negativos por mutacao."""
import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "mem", ROOT / "scripts/check-rodin-memory-failclosed.py")
mem = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mem)

DEF = (ROOT / "arch/arm64/configs/rodin_defconfig").read_text()
FRAG = (ROOT / "arch/arm64/configs/rodin-73-memory.config").read_text()
DTS = (ROOT / "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts").read_text()


class MemoriaFailClosed(unittest.TestCase):
    def test_real_ok(self):
        self.assertEqual(mem.check(DEF, FRAG, DTS), [])

    def test_writeback_ligado_falha(self):
        mut = DEF.replace("# CONFIG_ZRAM_WRITEBACK is not set",
                          "CONFIG_ZRAM_WRITEBACK=y")
        self.assertTrue(mem.check(mut, FRAG, DTS))

    def test_cma_ausente_falha(self):  # o furo original: ausente != off
        mut = DEF.replace("# CONFIG_CMA is not set\n", "")
        self.assertTrue(mem.check(mut, FRAG, DTS))

    def test_zswap_ligado_falha(self):
        mut = FRAG.replace("# CONFIG_ZSWAP is not set", "CONFIG_ZSWAP=y")
        self.assertTrue(mem.check(DEF, mut, DTS))

    def test_swap_sem_pin_falha(self):
        mut = DEF.replace("CONFIG_SWAP=y\n", "")
        self.assertTrue(mem.check(mut, FRAG, DTS))

    def test_duplicado_falha(self):
        self.assertTrue(mem.check(DEF + "CONFIG_ZRAM=y\n", FRAG, DTS))

    def test_ssmr_okay_falha(self):
        mut = DTS.replace('reusable;\n\t\t\tsize = <0x0 0x10000000>;',
                          'reusable;\n\t\t\tsize = <0x0 0x10000000>;')
        mut = mut.replace('alignment = <0x0 0x1000000>;\n\t\t\tstatus = "disabled";',
                          'alignment = <0x0 0x1000000>;\n\t\t\tstatus = "okay";')
        self.assertNotEqual(mut, DTS)
        self.assertTrue(mem.check(DEF, FRAG, mut))

    def test_pmsg_com_compatible_falha(self):
        mut = DTS.replace("pmsg@6ec00000 {\n\t\t\treg",
                          'pmsg@6ec00000 {\n\t\t\tcompatible = "ramoops";\n\t\t\treg')
        self.assertNotEqual(mut, DTS)
        self.assertTrue(mem.check(DEF, FRAG, mut))

    def test_memory_reg_inventado_falha(self):
        mut = DTS.replace("reg = <0 0x40000000 0 0x40000000>;",
                          "reg = <0 0x40000000 3 0x0>;")
        self.assertTrue(mem.check(DEF, FRAG, mut))


if __name__ == "__main__":
    unittest.main()
