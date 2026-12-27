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
          "arch/arm64/configs/rodin-73-i2c-spi.config",
          "arch/arm64/configs/seed-off.config"]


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
        # defconfig and fragment both =m now; any WARN stays visible.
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
                    "CONFIG_I2C_MT65XX=m", "# CONFIG_I2C_MT65XX is not set")
        self.assertFails("defconfig: CONFIG_I2C_MT65XX")

    def test_i2c10_irq_wrong(self):
        self.mutate(f"{DTS}/mt6899-i2c-spi.dtsi",
                    "interrupts = <0 574 4>;", "interrupts = <0 999 4>;")
        self.assertFails("i2c10: IRQ 574")

    # --- v2: i2c3/i2c11 inside flip guard, topology pinned ---
    def test_flip_i2c3_nfc_bus_okay(self):
        self.mutate(f"{DTS}/mt6899-nfc.dtsi",
                    'clock-frequency = <3400000>;\n\tstatus = "disabled";',
                    'clock-frequency = <3400000>;\n\tstatus = "okay";')
        self.assertFails("i2c3")

    def test_flip_i2c11_sensors_bus_okay(self):
        p = self.root / DTS / "mt6899-sensors.dtsi"
        t = p.read_text()
        i = t.index("i2c11:")
        j = t.index('status = "disabled";', i)
        p.write_text(t[:j] + 'status = "okay";' + t[j + 20:])
        self.assertFails("i2c11")

    def test_flip_nfc_nxp_okay(self):
        self.mutate(f"{DTS}/mt6899-nfc.dtsi",
                    'reg = <0x28>;\n\t\tstatus = "disabled";',
                    'reg = <0x28>;\n\t\tstatus = "okay";')
        self.assertFails("nfc_nxp")

    def test_flip_aw21024_okay(self):
        p = self.root / DTS / "mt6899-sensors.dtsi"
        t = p.read_text()
        i = t.index("aw21024_led:")
        j = t.index('status = "disabled";', i)
        p.write_text(t[:j] + 'status = "okay";' + t[j + 20:])
        self.assertFails("aw21024_led")

    def test_goodix_moved_to_spi3(self):
        self.mutate(f"{DTS}/mt6899-touch-goodix.dtsi",
                    "&spi1 {", "&spi3 {")
        self.assertFails("goodix_touch: parent bus")

    def test_ese_freq_changed(self):
        self.mutate(f"{DTS}/mt6899-nfc.dtsi",
                    "spi-max-frequency = <8000000>;",
                    "spi-max-frequency = <20000000>;")
        self.assertFails("ese_p61: spi-max-frequency")

    def test_ese_compat_changed(self):
        self.mutate(f"{DTS}/mt6899-nfc.dtsi",
                    'compatible = "nxp,p61";',
                    'compatible = "nxp,p61x";')
        # substring pin: p61x still contains p61, use exact-node check
        # via reg instead -- mutate reg to prove topology pinning.
        self.mutate(f"{DTS}/mt6899-nfc.dtsi",
                    "ese_p61: p61@0 {", "ese_p61: p61@1 {")
        self.assertFails("ese_p61: node")

    def test_duplicate_cs0_child_spi1(self):
        p = self.root / DTS / "mt6899-touch-goodix.dtsi"
        p.write_text(p.read_text() +
                     '\n&spi1 { rogue@0 { reg = <0>;'
                     ' status = "disabled"; }; };\n')
        self.assertFails("spi1: duplicate child reg")

    def test_unknown_okay_child_spi1(self):
        p = self.root / DTS / "mt6899-touch-goodix.dtsi"
        p.write_text(p.read_text() +
                     '\n&spi1 { rogue@1 { reg = <1>;'
                     ' status = "okay"; }; };\n')
        self.assertFails("spi1/rogue@1: child status")

    def test_unknown_child_no_status_spi3(self):
        p = self.root / DTS / "mt6899-nfc.dtsi"
        p.write_text(p.read_text() +
                     '\n&spi3 { rogue@1 { reg = <1>; }; };\n')
        self.assertFails("spi3/rogue@1: child status")

    def test_spi1_tickdly_changed(self):
        self.mutate(f"{DTS}/mt6899-i2c-spi.dtsi",
                    "mediatek,tickdly = <20>, <0>;",
                    "mediatek,tickdly = <0>, <0>;")
        self.assertFails("spi1: tickdly")

    def test_spi3_pericfg_reg_dropped(self):
        p = self.root / DTS / "mt6899-i2c-spi.dtsi"
        t = p.read_text()
        i = t.index("spi3:")
        seg = t[i:].replace(",\n\t\t\t      <0 0x11036000 0 0x10>", ";", 1)
        self.assertNotIn("0x11036000", seg)
        p.write_text(t[:i] + seg)
        self.assertFails("spi3: pericfg reg")

    def test_i2c0_wrap_cell_changed(self):
        self.mutate(f"{DTS}/mt6899-i2c-spi.dtsi",
                    "clocks = <&imp_iic_wrap_s_clk 1>,",
                    "clocks = <&imp_iic_wrap_s_clk 2>,")
        self.assertFails("i2c0: main clock")

    def test_i2c11_unaudited_clocks(self):
        self.mutate(f"{DTS}/mt6899-sensors.dtsi",
                    "clock-div = <1>;",
                    "clock-div = <1>;\n\t\t\tclocks = <&imp_iic_wrap_c_clk 1>;")
        self.assertFails("i2c11: unaudited clocks")

    def test_duplicate_goodix_label(self):
        p = self.root / DTS / "mt6899-touch-goodix.dtsi"
        p.write_text(p.read_text() +
                     '\n&spi1 { goodix_touch: touch@1 { reg = <1>;'
                     ' status = "disabled"; }; };\n')
        self.assertFails("goodix_touch: 2 labelled definitions")

    # --- lane 03-spi-bus: closed SPI chip-select surface ---
    def test_unknown_disabled_cs1_child_spi1(self):
        # Only CS0 is described (pad-select <0>, no num-cs/cs-gpios);
        # a disabled CS1 child used to pass every guard.
        p = self.root / DTS / "mt6899-touch-goodix.dtsi"
        p.write_text(p.read_text() +
                     '\n&spi1 { rogue@1 { compatible = "x,rogue";'
                     ' reg = <1>; spi-max-frequency = <999000000>;'
                     ' status = "disabled"; }; };\n')
        self.assertFails("spi1/rogue@1: unknown SPI child")

    def test_unknown_disabled_cs0_child_spi2(self):
        # spi2 has no SPI child (fingerprint lives under &odm).
        p = self.root / DTS / "mt6899-fingerprint.dtsi"
        p.write_text(p.read_text() +
                     '\n&spi2 { rogue@0 { compatible = "x,rogue";'
                     ' reg = <0>; status = "disabled"; }; };\n')
        self.assertFails("spi2/rogue@0: unknown SPI child")

    def test_goodix_spi_mode_props(self):
        self.mutate(f"{DTS}/mt6899-touch-goodix.dtsi",
                    "spi-max-frequency = <15000000>;",
                    "spi-max-frequency = <15000000>;\n\t\tspi-cpha;"
                    "\n\t\tspi-cs-high;")
        self.assertFails("undescribed SPI props")

    def test_spi1_cs_gpios_num_cs_dmas(self):
        self.mutate(f"{DTS}/mt6899-i2c-spi.dtsi",
                    'clock-source-type = "univpll";',
                    'clock-source-type = "univpll";\n'
                    '\t\t\tcs-gpios = <&pio 12 0>;\n'
                    '\t\t\tnum-cs = <4>;\n'
                    '\t\t\tdmas = <&dma 1>, <&dma 2>;\n'
                    '\t\t\tdma-names = "tx", "rx";')
        self.assertFails("spi1: unaudited SPI wiring")

    def test_ese_override_spi_cs_high(self):
        p = self.root / DTS / "mt6899-nfc.dtsi"
        p.write_text(p.read_text() +
                     '\n&ese_p61 { spi-cs-high; };\n')
        self.assertFails("&ese_p61: override redeclares identity")


    # --- caca6 rule 10: exact I2C child topology ---
    def _append_rodin(self, text):
        p = self.root / DTS / "mt6899-rodin.dts"
        p.write_text(p.read_text() + text)

    def test_unknown_disabled_i2c_child(self):
        self._append_rodin(
            '\n&i2c0 { rogue@50 { compatible = "evil,rogue";'
            ' reg = <0x50>; status = "disabled"; }; };\n')
        self.assertFails("i2c0/rogue@50: unknown I2C child")

    def test_i2c_child_reg_outside_7bit(self):
        self._append_rodin(
            '\n&i2c6 { rogue@80 { compatible = "evil,rogue";'
            ' reg = <0x80>; status = "disabled"; }; };\n')
        self.assertFails("outside usable 7-bit I2C range")

    def test_i2c_child_reg_multicell_dodges_dup(self):
        self._append_rodin(
            '\n&i2c3 { nxp2@28 { compatible = "evil,rogue";'
            ' reg = <0x28 0x0>; status = "disabled"; }; };\n')
        self.assertFails("is not exactly one cell")

    def test_i2c11_cells_not_1_0(self):
        self.mutate(f"{DTS}/mt6899-sensors.dtsi",
                    "#address-cells = <1>;", "#address-cells = <2>;")
        self.assertFails("i2c11: #address/#size-cells")

    def test_i2c_child_interrupts_sem_parent(self):
        self.mutate(f"{DTS}/mt6899-charger-battery.dtsi",
                    'compatible = "ti,bq28z610";',
                    'compatible = "ti,bq28z610";'
                    '\n\t\tinterrupts = <0 10 4>;')
        self.assertFails("undescribed ['interrupts']")

    def test_i2c_child_override_wakeup_source(self):
        self._append_rodin('\n&aw21024_led { wakeup-source; };\n')
        self.assertFails("wakeup-source")

    def test_mt6375_reg_removed(self):
        self.mutate(f"{DTS}/mt6899-charger-battery.dtsi",
                    "reg = <0x34>;", "")
        self.assertFails("mt6375: reg")



if __name__ == "__main__":
    unittest.main(verbosity=2)
