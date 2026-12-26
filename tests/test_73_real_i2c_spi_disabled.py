#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Lane1802: override identity + unaudited bus fail closed.

NAO-FLASHABLE, HW=0.  Copies the real DTS/configs into a temp
root, appends one tamper at a time to mt6899-rodin.dts and
requires scripts/check_rodin_i2c_spi_disabled.py to reject it.
Before this lane all three tampers passed (definitions were
pinned, dtc-merge overrides and unknown buses were not).
"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DTS_REL = "arch/arm64/boot/dts/mediatek"
TAMPERS = {
    # Bus override rewiring identity/providers while disabled.
    "bus_override_identity":
        '&i2c6 { compatible = "mediatek,mt6989-i2c"; '
        'clocks = <&pericfg_ao_clk 1>; pinctrl-0 = <&pio>; };\n',
    # Child override aliasing the MT6375 charger address 0x34.
    "child_override_alias":
        '&fuel_gauge { reg = <0x34>; '
        'compatible = "mediatek,mt6375"; };\n',
    # Remaining controllers described ad hoc, already okay.
    "unaudited_bus_okay":
        '/ { soc { i2c1: i2c@11d01000 { '
        'compatible = "mediatek,mt6899-i2c"; '
        'reg = <0 0x11d01000 0 0x1000>; status = "okay"; }; '
        'spi0: spi@11010800 { compatible = "mediatek,mt6899-spi"; '
        'status = "okay"; }; }; };\n',
    # Renamed node claiming the bus compatible with a fallback.
    "unaudited_compat_fallback":
        '/ { soc { codec_bus@11d02000 { '
        'compatible = "mediatek,mt6899-i2c", "syscon"; '
        'status = "disabled"; }; }; };\n',
}


class I2cSpiDisabledTest(unittest.TestCase):
    def run_checker(self, tamper=""):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            for src in (ROOT / DTS_REL).glob("mt6899*.dts*"):
                dst = root / DTS_REL / src.name
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src, dst)
            for name in ("rodin-73-i2c-spi.config", "rodin_defconfig",
                         "seed-off.config"):
                dst = root / "arch/arm64/configs" / name
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / "arch/arm64/configs" / name, dst)
            if tamper:
                with open(root / DTS_REL / "mt6899-rodin.dts", "a") as f:
                    f.write("\n" + tamper)
            return subprocess.run(
                [sys.executable,
                 str(ROOT / "scripts/check_rodin_i2c_spi_disabled.py"),
                 "--root", str(root)],
                capture_output=True, text=True, timeout=30)

    def test_pristine_passes(self):
        r = self.run_checker()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_tampers_fail_closed(self):
        for name, tamper in TAMPERS.items():
            with self.subTest(name=name):
                r = self.run_checker(tamper)
                self.assertEqual(r.returncode, 1,
                                 r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
