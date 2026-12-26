#!/usr/bin/env python3
"""Testes offline charger MT6375: fail-closed, mutacoes negativas."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
STAGING = HERE.parent
sys.path.insert(0, str(HERE))
import check_charger_mt6375 as check  # noqa: E402

DRV = STAGING / "drivers/power/supply"
C_TEXT = (DRV / "charger-mt6375.c").read_text()
H_TEXT = (DRV / "charger-mt6375.h").read_text()


class TestChargerMt6375(unittest.TestCase):
    def test_checker_passes_on_real_files(self):
        r = subprocess.run([sys.executable, "-B",
                            str(HERE / "check_charger_mt6375.py")],
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("PASS", r.stdout)

    def test_driver_real_is_clean(self):
        self.assertEqual(check.check_driver(C_TEXT, H_TEXT), [])

    def test_mutation_register_write_rejected(self):
        bad = C_TEXT + "\nstatic int x(void){ return regmap_write(0,0,0); }\n"
        self.assertTrue(check.check_driver(bad, H_TEXT))

    def test_mutation_power_supply_register_rejected(self):
        bad = C_TEXT.replace("return mt6375_charger_probe_guard(data);",
                             "power_supply_register(0,0,0); return 0;")
        self.assertTrue(check.check_driver(bad, H_TEXT))

    def test_mutation_probe_success_rejected(self):
        bad = C_TEXT.replace("return mt6375_charger_probe_guard(data);",
                             "return 0;")
        self.assertTrue(check.check_driver(bad, H_TEXT))

    def test_mutation_flip_gates_rejected(self):
        self.assertTrue(check.check_driver(
            C_TEXT, H_TEXT.replace(".hw_validated = false",
                                   ".hw_validated = true")))
        self.assertTrue(check.check_driver(
            C_TEXT, H_TEXT.replace(".actuation_allowed = false",
                                   ".actuation_allowed = true")))

    def test_mutation_claim_parent_rejected(self):
        bad = C_TEXT.replace('"mediatek,mt6375-chg"', '"mediatek,mt6375"')
        self.assertTrue(check.check_driver(bad, H_TEXT))

    def test_mutation_remove_unconditional_refusal_rejected(self):
        bad_h = H_TEXT.replace("\t/* No proven register map: still refuse. */\n"
                               "\treturn -ENODEV;", "\treturn 0;")
        self.assertTrue(check.check_driver(C_TEXT, bad_h))

    def test_kconfig_default_on_rejected(self):
        k = (DRV / "Kconfig.mt6375").read_text()
        cfg = (STAGING / "arch/arm64/configs"
               / "rodin-73-charger-mt6375.config").read_text()
        self.assertEqual(check.check_kconfig_config(k, cfg), [])
        self.assertTrue(check.check_kconfig_config(k + "\tdefault y\n", cfg))
        self.assertTrue(check.check_kconfig_config(
            k, "CONFIG_CHARGER_MT6375=y\n"))

    def test_dts_mutation_okay_rejected(self):
        base = check.WORKTREE / "arch/arm64"
        dtsi = (base / "boot/dts/mediatek/mt6899-charger-battery.dtsi").read_text()
        rodin = (base / "boot/dts/mediatek/mt6899-rodin.dts").read_text()
        i2c = (base / "boot/dts/mediatek/mt6899-i2c-spi.dtsi").read_text()
        cfg = (base / "configs/rodin-73-charger-battery.config").read_text()
        self.assertEqual(check.check_worktree_dts(dtsi, rodin, i2c, cfg), [])
        bad = dtsi.replace('status = "disabled";', 'status = "okay";', 1)
        self.assertTrue(check.check_worktree_dts(bad, rodin, i2c, cfg))
        bad_cfg = cfg + "CONFIG_CHARGER_MT6375=y\n"
        self.assertTrue(check.check_worktree_dts(dtsi, rodin, i2c, bad_cfg))

    def test_host_guard_compiles_and_refuses(self):
        with tempfile.TemporaryDirectory() as td:
            exe = Path(td) / "host_test"
            r = subprocess.run(
                ["cc", "-std=c11", "-Wall", "-Wextra", "-Werror",
                 "-o", str(exe), str(HERE / "host_test.c")],
                capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stderr)
            r = subprocess.run([str(exe)], capture_output=True,
                               text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("PASS", r.stdout)

    def test_mutation_return_variants_rejected(self):
        for repl in ("return (0);", "return data ? 0 : -ENODEV;",
                     "return -ENODEV;"):
            bad = C_TEXT.replace(
                "return mt6375_charger_probe_guard(data);", repl)
            self.assertTrue(check.check_driver(bad, H_TEXT), repl)

    def test_mutation_devm_and_string_hidden_calls_rejected(self):
        bad = C_TEXT + "\nstatic void x(void){ devm_regulator_get(0,0); }\n"
        self.assertTrue(check.check_driver(bad, H_TEXT))
        # A "/*" inside a string must not comment out real code.
        bad = C_TEXT + ('\nstatic const char *s = "/*";'
                        ' static int y(void){ return i2c_transfer(0,0,0); }'
                        ' static const char *e = "*/";\n')
        self.assertTrue(check.check_driver(bad, H_TEXT))

    def test_dts_node_without_status_rejected(self):
        base = check.WORKTREE / "arch/arm64"
        dtsi = (base / "boot/dts/mediatek/mt6899-charger-battery.dtsi").read_text()
        rodin = (base / "boot/dts/mediatek/mt6899-rodin.dts").read_text()
        i2c = (base / "boot/dts/mediatek/mt6899-i2c-spi.dtsi").read_text()
        cfg = (base / "configs/rodin-73-charger-battery.config").read_text()
        # Dropping the charger child's status defaults it to
        # enabled in DT even though every remaining status in
        # the fragment still says disabled.
        bad = dtsi.replace(
            'compatible = "mediatek,mt6375-chg";\n\t\t\tstatus = "disabled";',
            'compatible = "mediatek,mt6375-chg";')
        self.assertNotEqual(bad, dtsi)
        self.assertTrue(check.check_worktree_dts(bad, rodin, i2c, cfg))
        bad = dtsi.replace('status = "disabled";',
                           'vin-supply = <&x>;\n\t\t\tstatus = "disabled";', 1)
        self.assertTrue(check.check_worktree_dts(bad, rodin, i2c, cfg))

    def test_kconfig_def_bool_rejected(self):
        k = (DRV / "Kconfig.mt6375").read_text()
        cfg = (STAGING / "arch/arm64/configs"
               / "rodin-73-charger-mt6375.config").read_text()
        self.assertTrue(check.check_kconfig_config(
            k + "\tdef_bool y\n", cfg))

    def test_host_guard_survives_ndebug(self):
        with tempfile.TemporaryDirectory() as td:
            exe = Path(td) / "host_test"
            r = subprocess.run(
                ["cc", "-std=c11", "-Wall", "-Wextra", "-Werror",
                 "-DNDEBUG", "-o", str(exe), str(HERE / "host_test.c")],
                capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stderr)
            r = subprocess.run([str(exe)], capture_output=True,
                               text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("PASS", r.stdout)

    def test_no_private_or_flash_tokens(self):
        for p in STAGING.rglob("*"):
            if p.is_file() and p.suffix in (".c", ".h", ".py", ".yaml",
                                            ".config", ".mt6375"):
                t = p.read_text()
                self.assertNotIn("100" + ".76.", t, str(p))
                self.assertNotIn("/ho" + "me/", t, str(p))


if __name__ == "__main__":
    unittest.main()
