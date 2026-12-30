#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Mutantes do cross-pin lane08: cada flip isolado tem de reprovar."""
import pathlib, shutil, subprocess, sys, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parents[1]
FILES = ["drivers/thermal/mt6899-lvts.c","drivers/iio/sensors/rodin-mt6899-sensors.c",
 "drivers/power/supply/mt6363-charger-rodin.c","drivers/mfd/mt6375-rodin.c",
 "arch/arm64/boot/dts/mediatek/mt6899-scp-sensorhub.dtsi",
 "arch/arm64/boot/dts/mediatek/mt6899-sensors.dtsi",
 "arch/arm64/boot/dts/mediatek/mt6899-charger-battery.dtsi",
 "arch/arm64/boot/dts/mediatek/mt6899.dtsi",
 "arch/arm64/configs/rodin-73-lvts.config","arch/arm64/configs/rodin-73-scp-sensorhub.config",
 "arch/arm64/configs/rodin-73-charger-onda5.config",
 "scripts/check-rodin-sensores-termica-charger-sem-flip.py"]
class T(unittest.TestCase):
    def run_mut(self, path, old, new):
        with tempfile.TemporaryDirectory() as td:
            td = pathlib.Path(td)
            for f in FILES:
                (td/f).parent.mkdir(parents=True, exist_ok=True); shutil.copy(ROOT/f, td/f)
            p = td/path; s = p.read_text(); self.assertIn(old, s); p.write_text(s.replace(old, new, 1))
            r = subprocess.run([sys.executable, str(td/"scripts/check-rodin-sensores-termica-charger-sem-flip.py"), str(td)], capture_output=True, text=True)
            self.assertNotEqual(r.returncode, 0, r.stdout)
    def test_limpo_passa(self):
        r = subprocess.run([sys.executable, str(ROOT/"scripts/check-rodin-sensores-termica-charger-sem-flip.py"), str(ROOT)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout+r.stderr)
    def test_flip_dts(self): self.run_mut(FILES[4], 'status = "disabled"', 'status = "okay"')
    def test_flip_config_lvts(self): self.run_mut(FILES[8], "# CONFIG_MTK_MT6899_LVTS_THERMAL is not set", "CONFIG_MTK_MT6899_LVTS_THERMAL=y")
    def test_flip_sensores_provider(self): self.run_mut(FILES[1], "decide(enabled, foreign, false, false)", "decide(enabled, foreign, true, true)")
    def test_flip_sensores_foreign(self): self.run_mut(FILES[1], "foreign = !shape_ok;", "foreign = false;")
    def test_flip_charger_return0(self): self.run_mut(FILES[2], "return -EOPNOTSUPP;", "return 0;")
    def test_flip_calib_gate(self): self.run_mut(FILES[0], "calib_enable_gate(NULL, NULL, NULL)", "calib_enable_gate(dev, dev, dev)")
    def test_flip_arm_gate(self): self.run_mut(FILES[0], "if (arm_gate || arm_state.trip_armed ||", "if (false || arm_state.trip_armed ||")
    def test_flip_cooling_req(self): self.run_mut(FILES[0], ".cooling_requested = false", ".cooling_requested = true")
    def test_flip_limits(self): self.run_mut(FILES[2], ".limits_validated = 0", ".limits_validated = 1")
    def test_flip_set_property(self): self.run_mut(FILES[2], ".get_property = mt6363_charger_get_property,", ".get_property = mt6363_charger_get_property,\n\t.set_property = mt6363_charger_get_property,")
    def test_flip_charger_dtsi(self): self.run_mut(FILES[6], 'status = "disabled"', 'status = "okay"')
    def test_flip_thermal_zone(self):
        # Primeira zona (soc-max) e o primeiro disabled apos thermal-zones.
        with tempfile.TemporaryDirectory() as td:
            td = pathlib.Path(td)
            for f in FILES:
                (td/f).parent.mkdir(parents=True, exist_ok=True); shutil.copy(ROOT/f, td/f)
            p = td/FILES[7]; head, _, zones = p.read_text().partition("thermal-zones {")
            p.write_text(head + "thermal-zones {" + zones.replace('status = "disabled"', 'status = "okay"', 1))
            r = subprocess.run([sys.executable, str(td/"scripts/check-rodin-sensores-termica-charger-sem-flip.py"), str(td)], capture_output=True, text=True)
            self.assertNotEqual(r.returncode, 0, r.stdout)
    def test_flip_emulation(self): self.run_mut(FILES[8], "# CONFIG_THERMAL_EMULATION is not set", "CONFIG_THERMAL_EMULATION=y")
    def test_flip_charger_manager(self): self.run_mut(FILES[10], "# CONFIG_CHARGER_MANAGER is not set", "CONFIG_CHARGER_MANAGER=y")
if __name__ == "__main__": unittest.main()
