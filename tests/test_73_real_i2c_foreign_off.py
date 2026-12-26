"""Lane1845: foreign I2C adapters off, fail-closed (NAO-FLASHABLE).

Rodin/MT6899 describes only mediatek,mt6899-i2c buses (all disabled).
Cadence/DesignWare/GPIO-bitbang/Rockchip/Xilinx/CrosEC-tunnel adapters
have no DTS node and must stay explicitly off in defconfig, seed-off
and the i2c-spi fragment; deleting or flipping a pin must FAIL.
"""
import importlib.util
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONFIGS = ROOT / "arch/arm64/configs"
FILES = {
    "fragment": CONFIGS / "rodin-73-i2c-spi.config",
    "defconfig": CONFIGS / "rodin_defconfig",
    "seed": CONFIGS / "seed-off.config",
}


def load_checker():
    path = ROOT / "scripts/check_rodin_i2c_spi_disabled.py"
    spec = importlib.util.spec_from_file_location("i2c_spi_checker", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestI2cForeignOff(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.chk = load_checker()
        cls.texts = {k: p.read_text() for k, p in FILES.items()}
        cls.cfgs = {}
        for label, text in cls.texts.items():
            errs = []
            cls.cfgs[label] = cls.chk.parse_config(text, label, errs)
            assert not errs, errs

    def test_foreign_adapters_explicitly_off_everywhere(self):
        named = [(label, self.cfgs[label]) for label in FILES]
        self.assertEqual(self.chk.foreign_i2c_errors(named), [])
        for label, text in self.texts.items():
            for sym in self.chk.FOREIGN_I2C:
                hits = re.findall(rf"(?m)^# CONFIG_{sym} is not set$", text)
                self.assertEqual(len(hits), 1, f"{label}: {sym} pin x{len(hits)}")

    def test_mtk_adapter_preserved(self):
        self.assertEqual(self.cfgs["fragment"]["I2C_MT65XX"], "m")
        self.assertEqual(self.cfgs["defconfig"]["I2C_MT65XX"], "m")

    def test_flip_or_delete_pin_fails(self):
        for sym in self.chk.FOREIGN_I2C:
            for label in FILES:
                flipped = dict(self.cfgs[label], **{sym: "y"})
                self.assertTrue(
                    self.chk.foreign_i2c_errors([(label, flipped)]),
                    f"{label} {sym}=y must FAIL")
                deleted = {k: v for k, v in self.cfgs[label].items()
                           if k != sym}
                self.assertTrue(
                    self.chk.foreign_i2c_errors([(label, deleted)]),
                    f"{label} {sym} pin deleted must FAIL")

    def test_comment_substring_is_not_a_pin(self):
        fake = "# CONFIG_I2C_RK3X is not set (just a comment)\n"
        errs = []
        cfg = self.chk.parse_config(fake, "fake", errs)
        self.assertNotIn("I2C_RK3X", cfg)
        self.assertTrue(self.chk.foreign_i2c_errors([("fake", cfg)]))

    def test_duplicate_pin_fails(self):
        dup = "# CONFIG_I2C_GPIO is not set\n# CONFIG_I2C_GPIO is not set\n"
        errs = []
        self.chk.parse_config(dup, "dup", errs)
        self.assertTrue(errs)


if __name__ == "__main__":
    unittest.main()
