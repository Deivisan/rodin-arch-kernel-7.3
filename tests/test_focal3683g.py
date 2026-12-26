#!/usr/bin/env python3
"""Fail-closed contract tests for the FT3683G skeleton lane."""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
C = (ROOT / "drivers/input/touchscreen/focaltech-ft3683g.c").read_text()
H = (ROOT / "drivers/input/touchscreen/focaltech-ft3683g.h").read_text()
CFG = (ROOT / "arch/arm64/configs/rodin-73-display-touch.config").read_text()


class Focal3683gTest(unittest.TestCase):
    def test_only_claims_focaltech_compatible(self):
        self.assertIn('"focaltech,ft3683g"', C)
        # Shared second-source compatible must never be claimed
        # in a match table (mention in comments is fine).
        self.assertNotRegex(C, r'\.compatible\s*=\s*"xiaomi,touch-spi"')

    def test_probe_refuses_and_touches_no_hardware(self):
        self.assertIn("return -ENODEV;", C)
        for banned in ("spi_write", "spi_read", "spi_sync",
                       "spi_write_then_read", "gpio_", "gpiod_",
                       "regulator_enable", "request_irq",
                       "devm_request", "input_register"):
            self.assertNotIn(banned, C, banned)

    def test_board_contract_constants(self):
        for name, val in (("FT3683G_SPI_MAX_HZ", "15000000"),
                          ("FT3683G_MAX_TOUCH_POINTS", "10"),
                          ("FT3683G_COORD_MAX_X", "121999"),
                          ("FT3683G_COORD_MAX_Y", "271199"),
                          ("FT3683G_FOD_LX", "505"),
                          ("FT3683G_FOD_LY", "2339")):
            self.assertRegex(H, rf"#define {name}\s+{val}\b")

    def test_storm_guard_contract(self):
        for name, val in (("FT3683G_STORM_CONSECUTIVE_MAX", "16"),
                          ("FT3683G_STORM_WINDOW_MAX", "64"),
                          ("FT3683G_STORM_WINDOW_MS", "1000"),
                          ("FT3683G_STORM_EPISODES_MAX", "5")):
            self.assertRegex(H, rf"#define {name}\s+{val}\b")

    def test_no_invented_registers(self):
        # No hex register addresses in the driver: the vendor
        # register map is not ported, so none may appear.
        self.assertNotRegex(C, r"0x[0-9a-fA-F]{2,}")

    def test_config_module_only(self):
        self.assertIn("CONFIG_TOUCHSCREEN_FOCALTECH_FT3683G=m", CFG)
        self.assertNotIn("CONFIG_TOUCHSCREEN_FOCALTECH_FT3683G=y", CFG)
        self.assertIn("# CONFIG_TOUCHSCREEN_FOCALTECH_TOUCH is not set", CFG)


if __name__ == "__main__":
    unittest.main()
