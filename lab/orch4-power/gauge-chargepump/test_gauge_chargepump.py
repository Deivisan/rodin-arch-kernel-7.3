#!/usr/bin/env python3
"""Negative fail-closed tests. Read-only; mutations only in tempdir."""
import copy, json, pathlib, subprocess, sys, tempfile, unittest
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import checker  # noqa: E402
FIX = HERE / "fixtures"
BASE = {"data": HERE/"driver-data.json", "dts": FIX/"pass-charger.dtsi",
        "i2c": FIX/"pass-i2c.dtsi", "config": FIX/"pass.config",
        "defconfig": FIX/"pass-defconfig"}

class T(unittest.TestCase):
    def run_mut(self, key, transform):
        with tempfile.TemporaryDirectory() as td:
            paths = dict(BASE)
            src = pathlib.Path(BASE[key]).read_text()
            p = pathlib.Path(td) / key
            p.write_text(transform(src)); paths[key] = p
            return checker.check(paths)
    def assertFails(self, viol, needle=""):
        self.assertTrue(viol, "expected FAIL, got PASS")
        if needle:
            self.assertTrue(any(needle in x for x in viol), viol)

    def test_pass_fixture(self):
        self.assertEqual(checker.check(BASE), [])
    def test_current_worktree_passes(self):
        # Arvore real pos-integracao: BQ25980 not-set, gauge =m,
        # MFD_MT6375_RODIN=m (esqueleto fail-closed). PASS != autoriza.
        self.assertEqual(checker.check(checker.DEF), [])
    def test_defconfig_duplicate_forbidden(self):
        # Mutante fail-open: not-set + =y duplicado mascarava (DUP).
        self.assertFails(self.run_mut(
            "defconfig", lambda s: s + "CONFIG_CHARGER_BQ25980=y\n"),
            "CONFIG_CHARGER_BQ25980=DUP")
    def test_status_okay_gauge(self):
        self.assertFails(self.run_mut("dts", lambda s: s.replace(
            'reg = <0x55>;\n\t\tstatus = "disabled";',
            'reg = <0x55>;\n\t\tstatus = "okay";', 1)), "bq28z610")
    def test_status_removed_pump(self):
        self.assertFails(self.run_mut("dts", lambda s: s.replace(
            'reg = <0x6e>;\n\t\tstatus = "disabled";', 'reg = <0x6e>;', 1)))
    def test_extra_prop_monitored_battery(self):
        self.assertFails(self.run_mut("dts", lambda s: s.replace(
            'compatible = "ti,bq28z610";',
            'compatible = "ti,bq28z610";\n\t\tmonitored-battery = <&bat>;', 1)))
    def test_vendor_shutdown_prop(self):
        self.assertFails(self.run_mut("dts", lambda s: s.replace(
            'compatible = "sc,sc858x-standalone";',
            'compatible = "sc,sc858x-standalone";\n\t\tbat-ovp-disable;', 1)),
            "bat-ovp-disable")
    def test_addr_change(self):
        self.assertFails(self.run_mut("dts", lambda s: s.replace(
            "reg = <0x6f>;", "reg = <0x6d>;", 1)), "sc858x")
    def test_compatible_vendor_gauge(self):
        # vendor bare "bq28z610" must not silently replace ti,bq28z610
        self.assertFails(self.run_mut("dts", lambda s: s.replace(
            '"ti,bq28z610"', '"bq28z610"', 1)), "compatible")
    def test_bus_okay(self):
        self.assertFails(self.run_mut("i2c", lambda s: s.replace(
            'i2c10: i2c@11280000 {', 'i2c10: i2c@11280000 {', 1).replace(
            'clock-names = "main", "dma";\n\t\t\tclock-div = <1>;\n\t\t\t#address-cells = <1>;\n\t\t\t#size-cells = <0>;\n\t\t\tstatus = "disabled";\n\t\t};\n\n\t\t/* Vendor: spi1',
            'clock-names = "main", "dma";\n\t\t\tclock-div = <1>;\n\t\t\t#address-cells = <1>;\n\t\t\t#size-cells = <0>;\n\t\t\tstatus = "okay";\n\t\t};\n\n\t\t/* Vendor: spi1', 1)),
            "i2c10")
    def test_config_enable_pump(self):
        self.assertFails(self.run_mut("config", lambda s: s +
            "\nCONFIG_CHARGER_BQ25985=m\n"), "actuation")
    def test_config_gauge_builtin(self):
        self.assertFails(self.run_mut("config", lambda s: s.replace(
            "CONFIG_BATTERY_BQ27XXX=m", "CONFIG_BATTERY_BQ27XXX=y", 1)))
    def test_defconfig_pump_module(self):
        self.assertFails(self.run_mut("defconfig", lambda s: s.replace(
            "# CONFIG_CHARGER_BQ25980 is not set", "CONFIG_CHARGER_BQ25980=m", 1)),
            "BQ25980")
    def _data_mut(self, fn):
        data = json.loads(pathlib.Path(BASE["data"]).read_text())
        fn(data)
        return self.run_mut("data", lambda s: json.dumps(data))
    def test_authorizes_true(self):
        self.assertFails(self._data_mut(lambda d: d.update(authorizes=True)))
    def test_authorizes_string(self):
        self.assertFails(self._data_mut(lambda d: d.update(authorizes="false")))
    def test_prova_hw_bool(self):
        self.assertFails(self._data_mut(lambda d: d.update(prova_hw=False)))
    def test_prova_hw_1(self):
        self.assertFails(self._data_mut(lambda d: d.update(prova_hw=1)))
    def test_extra_top_key(self):
        self.assertFails(self._data_mut(lambda d: d.update(extra=1)))
    def test_cli_pass_fixture_rc0(self):
        r = subprocess.run([sys.executable, "-B", str(HERE/"checker.py"),
            "--dts", str(BASE["dts"]), "--i2c", str(BASE["i2c"]),
            "--config", str(BASE["config"]),
            "--defconfig", str(BASE["defconfig"])],
            capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("NAO-FLASHABLE", r.stdout)
    def test_no_actuation_tokens_in_code(self):
        for name in ("checker.py", "test_gauge_chargepump.py"):
            src = (HERE/name).read_text()
            for tok in ("i2c_smbus_"+"write", "/dev/"+"i2c", "os."+"system",
                        "fast"+"boot", "re"+"boot("):
                self.assertNotIn(tok, src, f"{tok} in {name}")

if __name__ == "__main__":
    unittest.main(verbosity=2)
