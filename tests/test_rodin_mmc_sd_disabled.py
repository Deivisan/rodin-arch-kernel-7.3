#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Negativos do guard MMC/SD: mutacao em copia tmp tem que reprovar."""
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
FILES = [
    "arch/arm64/boot/dts/mediatek/mt6899-storage.dtsi",
    "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts",
    "arch/arm64/configs/rodin_defconfig",
    "scripts/ci/mini-build.sh",
    "scripts/check-rodin-mmc-sd-disabled.py",
]
STORAGE, RODIN, DEFC, MINI = FILES[:4]


class MmcSdGuardTest(unittest.TestCase):
    def run_guard(self, mutate=None):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            for rel in FILES:
                dst = root / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / rel, dst)
            if mutate:
                rel, old, new = mutate
                p = root / rel
                text = p.read_text()
                self.assertIn(old, text, f"fixture sumiu: {old!r}")
                p.write_text(text.replace(old, new, 1))
            return subprocess.run(
                [sys.executable,
                 str(root / "scripts/check-rodin-mmc-sd-disabled.py"),
                 "--root", str(root)],
                capture_output=True, text=True, timeout=30).returncode

    def test_real_passa(self):
        self.assertEqual(self.run_guard(), 0)

    def test_negativos(self):
        casos = [
            # flip okay no SD e no SDIO, nos dois DTS
            (STORAGE, 'no-sdio;\n\t\t\tstatus = "disabled";',
             'no-sdio;\n\t\t\tstatus = "okay";'),
            (RODIN, '&mmc2 {\n\tstatus = "disabled";',
             '&mmc2 {\n\tstatus = "okay";'),
            # provider parcial = half-probe
            (STORAGE, "\t\t\tno-mmc;\n\t\t\tno-sdio;",
             "\t\t\tpinctrl-0 = <&msdc2_pins>;\n\t\t\tno-mmc;\n\t\t\tno-sdio;"),
            (STORAGE, "\t\t\tno-mmc;\n\t\t\tno-sd;",
             "\t\t\tvmmc-supply = <&reg>;\n\t\t\tno-mmc;\n\t\t\tno-sd;"),
            # SD x SDIO trocado / flag removida
            (STORAGE, "\t\t\tno-sdio;", "\t\t\tno-sd;"),
            (STORAGE, "\t\t\tnon-removable;\n", ""),
            # pin reg/irq/bus-width mexido
            (STORAGE, "reg = <0 0x11240000 ", "reg = <0 0x11244000 "),
            (STORAGE, "GIC_SPI 706 ", "GIC_SPI 705 "),
            # defconfig: driver some, vira modulo, block some
            (DEFC, "CONFIG_MMC_MTK=y", "# CONFIG_MMC_MTK is not set"),
            (DEFC, "CONFIG_MMC_MTK=y", "CONFIG_MMC_MTK=m"),
            (DEFC, "CONFIG_MMC_BLOCK=y\n", ""),
            # mini-build volta a nao compilar/provar o objeto
            (MINI, "\tdrivers/mmc/host/mtk-sd.o\n", ""),
            (MINI, "check-rodin-mmc-sd-disabled.py", "check-removido.py"),
            # noite-0453/04: 2o override okay apos disabled (vencia no DT)
            (RODIN, '&mmc1 {\n\tstatus = "disabled";\n};',
             '&mmc1 {\n\tstatus = "disabled";\n};\n&mmc1 {\n\tstatus = "okay";\n};'),
            (STORAGE, '\t\t\tno-mmc;\n\t\t\tno-sdio;',
             '\t\t\tdmas = <&dma 1>;\n\t\t\tno-mmc;\n\t\t\tno-sdio;'),
            (STORAGE, '\t\t\tocr-voltage = <0x00070000>;\n', ''),
            (STORAGE, '\t\t\tsd-uhs-sdr104;\n', ''),
            (STORAGE, '<0 0x11ec0000 0 0x1000>', '<0 0x0 0 0x1000>'),
            (STORAGE, 'GIC_SPI 705 IRQ_TYPE_LEVEL_HIGH', 'GIC_SPI 705 1'),
            # caca7/02: allowlist exata (denylist deixava passar)
            (STORAGE, '\t\t\tno-mmc;\n\t\t\tno-sdio;',
             '\t\t\tcap-mmc-highspeed;\n\t\t\tno-mmc;\n\t\t\tno-sdio;'),
            (STORAGE, '\t\t\tno-mmc;\n\t\t\tno-sd;',
             '\t\t\tassigned-clocks = <&topckgen 1>;\n'
             '\t\t\tpinctrl-1 = <&msdc2_pins>;\n\t\t\tno-mmc;\n\t\t\tno-sd;'),
            (STORAGE, '\t\t\tbus-width = <4>;\n\t\t\tmax-frequency',
             '\t\t\tbus-width = <4>;\n\t\t\tbus-width = <8>;\n'
             '\t\t\tmax-frequency'),
            (RODIN, '&mmc2 {\n\tstatus = "disabled";\n};',
             '&mmc2 {\n\tstatus = "disabled";\n\tsdio@1 {\n'
             '\t\treg = <1>;\n\t};\n};'),
            (RODIN, '&mmc1 {\n\tstatus = "disabled";',
             '&mmc1 {\n\tcap-mmc-highspeed;\n\tstatus = "disabled";'),
        ]
        for caso in casos:
            with self.subTest(caso=caso[1][:40]):
                self.assertNotEqual(self.run_guard(caso), 0)


if __name__ == "__main__":
    unittest.main()
