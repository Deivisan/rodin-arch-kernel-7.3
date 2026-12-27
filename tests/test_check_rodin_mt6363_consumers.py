#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Negative tests: check-rodin-mt6363-consumers.py (fail-closed).

Builds a minimal tree from the real fragment/configs, then mutates
one enablement path at a time.  Run from repo root:
  python3 -m unittest tests.test_check_rodin_mt6363_consumers
or directly: python3 tests/test_check_rodin_mt6363_consumers.py
NAO-FLASHABLE, HW=0: text mutations only, no hardware touched.
"""
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
CHECKER = ROOT / "scripts/check-rodin-mt6363-consumers.py"
FRAG = "arch/arm64/boot/dts/mediatek/mt6899-mt6363.dtsi"
BOARD = "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts"
CONFIGS = ("arch/arm64/configs/rodin_defconfig",
           "arch/arm64/configs/rodin-73-power-failclosed.config",
           "arch/arm64/configs/rodin-73-charger-battery.config")
CHARGER = "arch/arm64/boot/dts/mediatek/mt6899-charger-battery.dtsi"
BINDING = ("Documentation/devicetree/bindings/mfd/"
           "mediatek,mt6363.yaml")


class Mt6363ConsumersTest(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.td.name)
        for rel in (FRAG, BOARD, CHARGER, BINDING, *CONFIGS):
            dst = self.root / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / rel, dst)

    def tearDown(self):
        self.td.cleanup()

    def run_checker(self, *extra):
        return subprocess.run(
            [sys.executable, str(CHECKER), *extra, str(self.root)],
            capture_output=True, text=True, timeout=30)

    def append(self, rel, text):
        p = self.root / rel
        p.write_text(p.read_text() + text)

    def assert_rejected(self, needle, *extra):
        r = self.run_checker(*extra)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn(needle, r.stdout)

    def test_baseline_passes_with_blockers_declared(self):
        r = self.run_checker()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("supplies-wired=0", r.stdout)
        # &mt6363 + &mt6375 + &mt6375_chg + &mt6375_gauge na placa
        self.assertIn("overrides=4", r.stdout)
        # noite-0512/09: vio0p75/vrf0p9/vrf-io18 canonicos;
        # blocker restante e so o isink-load sem descritor
        self.assertIn("BLOCKER: isink-load", r.stdout)
        self.assertNotIn("rail node vio075", r.stdout)

    def test_strict_upstream_fails_vendor_shape(self):
        self.assert_rejected("FAIL: isink-load",
                             "--strict-upstream")

    def test_vendor_nodename_revertido_falha(self):
        # mutante noite-0512/09: voltar vio0p75->vio075 reabre o
        # gap dt-validate e tem que aparecer como BLOCKER
        p = self.root / FRAG
        p.write_text(p.read_text().replace(
            "mt6363_vio075: vio0p75 {", "mt6363_vio075: vio075 {"))
        r = self.run_checker()
        self.assertIn("BLOCKER: rail node vio075", r.stdout)
        # BLOCKER sai com rc=0 no modo default: sem conferir o rc,
        # uma regressao do --strict-upstream passaria despercebida.
        self.assert_rejected("FAIL: rail node vio075",
                             "--strict-upstream")

    def test_ufs_supply_wiring_rejected(self):
        self.append(BOARD, "\n&ufshci { vcc-supply = <&mt6363_vemc>; };\n")
        self.assert_rejected("supply wired to &mt6363_vemc")

    def test_fingerprint_supply_wiring_rejected(self):
        self.append(BOARD,
                    "\n&fp { vufs18-supply = <&mt6363_vufs18>; };\n")
        self.assert_rejected("supply wired to &mt6363_vufs18")

    def test_comment_only_supply_passes(self):
        self.append(BOARD,
                    "\n/* vcc-supply = <&mt6363_vemc>; later lane */\n")
        self.assertEqual(self.run_checker().returncode, 0)

    def test_pmic_okay_override_rejected(self):
        self.append(BOARD, '\n&mt6363 { status = "okay"; };\n')
        self.assert_rejected("&mt6363 override status=okay")

    def test_rail_always_on_override_rejected(self):
        self.append(BOARD,
                    "\n&mt6363_vemc { regulator-always-on; };\n")
        self.assert_rejected("&mt6363_vemc override regulator-always-on")

    def test_rail_boot_on_nested_override_rejected(self):
        self.append(BOARD, "\n&mt6363_vio18 {\n\tregulator-boot-on;\n"
                           "\tchild { x = <1>; };\n};\n")
        self.assert_rejected("regulator-boot-on")

    def test_provider_config_enabled_rejected(self):
        self.append(CONFIGS[0], "\nCONFIG_REGULATOR_MT6363=y\n")
        self.assert_rejected("CONFIG_REGULATOR_MT6363=y")

    def test_provider_config_module_rejected(self):
        self.append(CONFIGS[1], "\nCONFIG_MFD_MTK_SPMI_PMIC=m\n")
        self.assert_rejected("CONFIG_MFD_MTK_SPMI_PMIC=m")

    def test_provider_config_not_set_passes(self):
        self.append(CONFIGS[0],
                    "\n# CONFIG_REGULATOR_MT6363 is not set\n")
        self.assertEqual(self.run_checker().returncode, 0)

    def test_fragment_status_flip_rejected(self):
        p = self.root / FRAG
        p.write_text(p.read_text().replace(
            'status = "disabled";', 'status = "okay";', 1))
        self.assert_rejected("not exactly [disabled, disabled]")

    def test_mt6375_chg_okay_override_rejected(self):
        self.append(BOARD, '\n&mt6375_chg { status = "okay"; };\n')
        self.assert_rejected("&mt6375_chg override status=okay")

    def test_mt6375_gauge_okay_override_rejected(self):
        self.append(BOARD, '\n&mt6375_gauge { status = "okay"; };\n')
        self.assert_rejected("&mt6375_gauge override status=okay")

    def test_charge_current_inventado_rejected(self):
        self.append(CHARGER,
                    "\n&mt6375_chg { charge-current = <1>; };\n")
        self.assert_rejected("charger fragment carries charge-current")


if __name__ == "__main__":
    unittest.main(verbosity=2)
