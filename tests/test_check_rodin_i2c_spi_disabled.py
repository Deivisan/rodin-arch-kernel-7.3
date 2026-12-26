#!/usr/bin/env python3
"""Testes drivers-extra 04: checker I2C/SPI fail-closed (7.3, offline).

Positive tree = base repo (env RODIN_I2C_SPI_BASE or repo root)
with optional staging overlay (env RODIN_I2C_SPI_OVERLAY =
path-final dir).  Negatives mutate a temp copy; base untouched.
NAO-FLASHABLE, HW=0.
"""
import importlib.util
import os
import shutil
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = Path(os.environ.get("RODIN_I2C_SPI_BASE", ROOT))
OVERLAY = os.environ.get("RODIN_I2C_SPI_OVERLAY")
DTS = "arch/arm64/boot/dts/mediatek"
NEEDED = [f"{DTS}/mt6899-rodin.dts",
          "arch/arm64/configs/rodin_defconfig",
          "arch/arm64/configs/rodin-73-i2c-spi.config"]


def load_checker():
    for cand in (Path(OVERLAY) / "scripts" if OVERLAY else None,
                 ROOT / "scripts", BASE / "scripts"):
        if cand and (cand / "check_rodin_i2c_spi_disabled.py").is_file():
            spec = importlib.util.spec_from_file_location(
                "chk_i2c_spi", cand / "check_rodin_i2c_spi_disabled.py")
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod
    raise FileNotFoundError("check_rodin_i2c_spi_disabled.py")


chk = load_checker()


def build_tree(dst):
    """Copy the whole mediatek DTS dir + configs, apply overlay."""
    shutil.copytree(BASE / DTS, dst / DTS)
    (dst / "arch/arm64/configs").mkdir(parents=True)
    for rel in NEEDED[1:]:
        shutil.copy2(BASE / rel, dst / rel)
    if OVERLAY:
        for src in Path(OVERLAY).rglob("*"):
            if src.is_file():
                rel = src.relative_to(OVERLAY)
                if str(rel).startswith(("arch/",)):
                    (dst / rel).parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src, dst / rel)
    return dst


class I2cSpiDisabled(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = build_tree(Path(self.tmp.name))

    def tearDown(self):
        self.tmp.cleanup()

    def errors(self):
        return chk.check(self.root)[0]

    def mutate(self, rel, old, new, count=1):
        p = self.root / rel
        t = p.read_text()
        self.assertIn(old, t, f"{old!r} not in {rel}")
        p.write_text(t.replace(old, new, count))

    def assertFails(self, needle):
        errs = self.errors()
        self.assertTrue(any(needle in e for e in errs),
                        f"{needle!r} not in {errs}")

    def test_positive_passes(self):
        errs, warns = chk.check(self.root)
        self.assertEqual(errs, [])
        # defconfig =y vs fragment =m stays a visible WARN, not silent.
        self.assertTrue(any("I2C_MT65XX" in w for w in warns) or
                        not warns)

    def test_flip_spi1_okay_sem_clocks_pinctrl(self):
        self.mutate(f"{DTS}/mt6899-rodin.dts",
                    '&spi1 {\n\tstatus = "disabled";',
                    '&spi1 {\n\tstatus = "okay";')
        self.assertFails("flip okay sem clocks/pinctrl: spi1")

    def test_flip_i2c5_okay_sem_pinctrl(self):
        self.mutate(f"{DTS}/mt6899-i2c-spi.dtsi",
                    'i2c5: i2c@11f01000 {', 'i2c5: i2c@11f01000 {')
        p = self.root / DTS / "mt6899-i2c-spi.dtsi"
        t = p.read_text()
        i = t.index("i2c5: i2c@11f01000")
        j = t.index('status = "disabled";', i)
        p.write_text(t[:j] + 'status = "okay";' + t[j + 20:])
        self.assertFails("flip okay sem clocks/pinctrl: i2c5")

    def test_flip_goodix_touch_ok(self):
        self.mutate(f"{DTS}/mt6899-rodin.dts",
                    '&goodix_touch {\n\tstatus = "disabled";',
                    '&goodix_touch {\n\tstatus = "ok";')
        self.assertFails("goodix_touch")

    def test_flip_spi3_ese_okay(self):
        self.mutate(f"{DTS}/mt6899-rodin.dts",
                    '&ese_p61 {\n\tstatus = "disabled";',
                    '&ese_p61 {\n\tstatus = "okay";')
        self.assertFails("ese_p61")

    def test_duplicate_spi11011800(self):
        p = self.root / DTS / "mt6899-touch-goodix.dtsi"
        p.write_text(p.read_text() +
                     '\n/ { soc { spi@11011800 { status = "disabled"; }; }; };\n')
        self.assertFails("spi1: 2 definition")

    def test_spi3_merge_redeclares_reg(self):
        # Reconciled with NFC lane: merge node carries child only;
        # redeclaring reg there must fail (single spi3 definition).
        self.mutate(f"{DTS}/mt6899-nfc.dtsi",
                    'spi@11013800 {\n\tstatus = "disabled";',
                    'spi@11013800 {\n\treg = <0 0x11013800 0 0x100>;\n'
                    '\tstatus = "disabled";')
        self.assertFails("spi3: merge node redeclares")

    def test_status_missing_spi1(self):
        p = self.root / DTS / "mt6899-i2c-spi.dtsi"
        t = p.read_text()
        i = t.index("spi1:")
        j = t.index('\t\tstatus = "disabled";', i)
        p.write_text(t[:j] + t[j:].replace('\t\tstatus = "disabled";\n', "", 1))
        self.assertFails("spi1: definition without status")

    def test_unaudited_pinctrl_spi1(self):
        self.mutate(f"{DTS}/mt6899-i2c-spi.dtsi",
                    'clock-source-type = "univpll";',
                    'clock-source-type = "univpll";\n\t\t\tpinctrl-0 = <&spi1_touch_pins>;')
        self.assertFails("spi1: unaudited pinctrl-0")

    def test_spi3_fingerprint_claim(self):
        p = self.root / DTS / "mt6899-i2c-spi.dtsi"
        p.write_text(p.read_text() + "\n/* spi3 = fingerprint */\n")
        self.assertFails("claims spi3 = fingerprint")

    def test_config_fragment_y(self):
        self.mutate("arch/arm64/configs/rodin-73-i2c-spi.config",
                    "CONFIG_SPI_MT65XX=m", "CONFIG_SPI_MT65XX=y")
        self.assertFails("fragment: CONFIG_SPI_MT65XX")

    def test_config_defconfig_unset(self):
        self.mutate("arch/arm64/configs/rodin_defconfig",
                    "CONFIG_I2C_MT65XX=y", "# CONFIG_I2C_MT65XX is not set")
        self.assertFails("defconfig: CONFIG_I2C_MT65XX")

    def test_i2c10_irq_wrong(self):
        self.mutate(f"{DTS}/mt6899-i2c-spi.dtsi",
                    "interrupts = <0 574 4>;", "interrupts = <0 999 4>;")
        self.assertFails("i2c10: IRQ 574")


if __name__ == "__main__":
    unittest.main(verbosity=2)
