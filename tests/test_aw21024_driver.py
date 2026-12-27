#!/usr/bin/env python3
"""Static fail-closed checks for the AW21024 port (no HW, no execution
of kernel code): chip-id gate, no arbitrary-register sysfs, DT range
validation, vendor board values, symbol kept out of rodin_defconfig."""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = (ROOT / "drivers/leds/leds-aw21024.c").read_text()


class Aw21024(unittest.TestCase):
    def test_chip_id_fail_closed(self):
        self.assertIn("#define AW21024_CHIP_ID\t\t0x18", SRC)
        self.assertIn("id != AW21024_CHIP_ID", SRC)
        self.assertIn("-ENODEV", SRC)

    def test_no_arbitrary_reg_sysfs(self):
        for bad in ("DEVICE_ATTR", "sysfs_create", "sscanf", "reg_store"):
            self.assertNotIn(bad, SRC)

    def test_dt_ranges_validated(self):
        self.assertIn("aw->clk_pwm > 7", SRC)
        self.assertIn("aw->led_current > 255", SRC)

    def test_vendor_board_values(self):
        self.assertIn('"awinic,aw21024_led"', SRC)
        self.assertIn("aw->clk_pwm = 1;", SRC)
        self.assertIn("aw->led_current = 63;", SRC)

    def test_brightness_is_gccr_and_starts_off(self):
        self.assertIn("regmap_write(aw->regmap, AW21024_REG_GCCR, brightness)",
                      SRC)
        self.assertIn("regmap_write(aw->regmap, AW21024_REG_GCCR, 0)", SRC)

    def test_symbol_module_only(self):
        # Consolidado no defconfig como =m (antes so no fragmento):
        # modulo-only nos dois, nunca =y (LED nao e infra de boot).
        frag = (ROOT / "arch/arm64/configs/rodin-73-display-touch.config").read_text()
        self.assertIn("CONFIG_LEDS_AW21024=m", frag)
        defconfig = (ROOT / "arch/arm64/configs/rodin_defconfig").read_text()
        self.assertIn("CONFIG_LEDS_AW21024=m", defconfig)
        self.assertNotIn("CONFIG_LEDS_AW21024=y", frag + defconfig)

    def test_binding_caps_mirror_driver_ranges(self):
        # Binding sem maximum aceitava clk_pwm=8 (probe -EINVAL),
        # brightness/max_brightness>255 (GCCR/cdev capam em 255,
        # silencioso). Caps do binding = ranges do driver.
        bind = (ROOT / "Documentation/devicetree/bindings/leds"
                / "awinic,aw21024_led.yaml").read_text()
        caps = {"clk_pwm": 7, "max_brightness": 255,
                "led_current": 255, "led_wbr": 255,
                "led_wbg": 255, "led_wbb": 255, "brightness": 255}
        for prop, cap in caps.items():
            m = re.search(rf"^  {prop}:\n(?:    .*\n)*?    maximum: (\d+)$",
                          bind, re.M)
            self.assertIsNotNone(m, f"{prop} sem maximum no binding")
            self.assertEqual(int(m.group(1)), cap, prop)
        self.assertIn("aw->wb[0] > 255", SRC)
        self.assertIn("aw->cdev.max_brightness = 255;", SRC)


if __name__ == "__main__":
    unittest.main()
