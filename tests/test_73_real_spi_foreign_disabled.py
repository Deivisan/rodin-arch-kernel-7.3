#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""SPI estrangeiro fail-closed (lane1826) -- NAO-FLASHABLE, HW=0.

Rodin so descreve spi1/2/3 mediatek,mt6899-spi (disabled).
Controlador SPI de outro SoC (Cadence/DesignWare/PL022/Xilinx/
ZynqMP/MTK-NOR) e cliente SPI sem no (MMC/CrOS-EC/TPM/slave)
pinados off no defconfig E no fragmento i2c-spi (espelho),
guardados no mini-build e classificados FOREIGN no roundtrip.
SPI_MT65XX=m e o touch Goodix Berlin SPI1 seguem intactos.
"""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
DEFCONFIG = ROOT / "arch/arm64/configs/rodin_defconfig"
FRAGMENT = ROOT / "arch/arm64/configs/rodin-73-i2c-spi.config"
MINI = ROOT / "scripts/ci/mini-build.sh"
ROUNDTRIP = ROOT / "scripts/check-rodin-defconfig-roundtrip.py"

FOREIGN = """SPI_CADENCE_QUADSPI SPI_DESIGNWARE SPI_DW_DMA SPI_DW_MMIO
SPI_MTK_NOR SPI_PL022 SPI_XILINX SPI_ZYNQMP_GQSPI SPI_SLAVE
MMC_SPI CROS_EC_SPI TCG_TIS_SPI TCG_TIS_SPI_CR50""".split()


def parse(path):
    cfg = {}
    for line in path.read_text().splitlines():
        m = re.match(r"CONFIG_([A-Z0-9_]+)=(.*)$", line)
        if m:
            assert m.group(1) not in cfg, f"duplicado {m.group(1)}"
            cfg[m.group(1)] = m.group(2)
        m = re.match(r"# CONFIG_([A-Z0-9_]+) is not set$", line)
        if m:
            assert m.group(1) not in cfg, f"duplicado {m.group(1)}"
            cfg[m.group(1)] = "n"
    return cfg


class SpiForeignDisabled(unittest.TestCase):
    def test_pins_defconfig_e_fragmento(self):
        defc, frag = parse(DEFCONFIG), parse(FRAGMENT)
        for sym in FOREIGN:
            self.assertEqual(defc.get(sym), "n", f"defconfig {sym}")
            self.assertEqual(frag.get(sym), "n", f"fragmento {sym}")

    def test_rodin_spi_intacto(self):
        defc = parse(DEFCONFIG)
        self.assertEqual(defc.get("SPI"), "y")
        self.assertEqual(defc.get("SPI_MT65XX"), "m")
        self.assertEqual(defc.get("TOUCHSCREEN_GOODIX_BERLIN_SPI"), "m")
        self.assertEqual(defc.get("SPI_SPIDEV"), "n")

    def test_guard_mini_build_e_objeto(self):
        mini = MINI.read_text()
        for sym in FOREIGN:
            self.assertIn(sym, mini, f"guard sem {sym}")
        self.assertIn("drivers/spi/spi-mt65xx.o", mini)

    def test_roundtrip_foreign_prefixes(self):
        text = ROUNDTRIP.read_text()
        for prefix in ("SPI_CADENCE", "SPI_DESIGNWARE", "SPI_DW_",
                       "SPI_PL022", "SPI_XILINX", "SPI_ZYNQMP",
                       "MMC_SPI", "CROS_EC_SPI", "TCG_TIS_SPI"):
            self.assertIn(f'"{prefix}"', text)


if __name__ == "__main__":
    unittest.main()
