#!/usr/bin/env python3
# Fail-closed tests for the thermal/cpufreq contract checker.
# NAO-FLASHABLE, HW=0: source consistency only.
# Run: THERMAL_CPUFREQ_ROOT=<orch4-power> python3 -m unittest -v <this file>
# Default root: ../../../orch4-power relative to this staging dir.
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
CHECKER = HERE.parent / "scripts/check-thermal-cpufreq-contract.py"
ROOT = pathlib.Path(os.environ.get(
    "THERMAL_CPUFREQ_ROOT", HERE / "../../../orch4-power")).resolve()
OPP = "arch/arm64/boot/dts/mediatek/mt6899-opp-cpufreq.dtsi"
SOC = "arch/arm64/boot/dts/mediatek/mt6899.dtsi"
CFG = "arch/arm64/configs/rodin-73-opp-cpufreq.config"
DRV = "drivers/cpufreq/mediatek-cpufreq-hw.c"


def run(root, *flags):
    return subprocess.run([sys.executable, str(CHECKER), str(root), *flags],
                          capture_output=True, text=True, timeout=55)


class Contract(unittest.TestCase):
    def mutated(self, rel, old, new):
        """Copy only files the checker reads into tmp, apply one mutation."""
        tmp = pathlib.Path(tempfile.mkdtemp(prefix="therm-cpufreq-"))
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        src = ROOT / "arch/arm64/boot/dts/mediatek"
        dst = tmp / "arch/arm64/boot/dts/mediatek"
        dst.mkdir(parents=True)
        for p in list(src.glob("*.dtsi")) + list(src.glob("*.dts")):
            shutil.copy2(p, dst / p.name)
        for rel2 in (CFG, "arch/arm64/configs/rodin_defconfig", DRV):
            (tmp / rel2).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / rel2, tmp / rel2)
        target = tmp / rel
        text = target.read_text()
        self.assertIn(old, text, f"mutation anchor missing in {rel}")
        target.write_text(text.replace(old, new, 1))
        return tmp

    def assertFails(self, root, needle, *flags):
        r = run(root, *flags)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn(needle, r.stderr)

    def test_real_tree_passes(self):
        r = run(ROOT)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("PASS", r.stdout)

    def test_strict_defconfig_currently_fails_closed(self):
        # Known divergence: rodin_defconfig enables CPUFREQ_DT +
        # ARM_MEDIATEK_CPUFREQ + CPU_THERMAL. Checker must catch it,
        # not paper over it. Flip this test when defconfig is fixed.
        self.assertFails(ROOT, "CPUFREQ_DT=y", "--strict-defconfig")

    def test_invented_opp_table_rejected(self):
        tmp = self.mutated(OPP, 'status = "disabled";',
                           'operating-points-v2 = <&opp_table>;\n'
                           '\tstatus = "disabled";')
        self.assertFails(tmp, "operating-points")

    def test_opp_hz_microvolt_rejected(self):
        tmp = self.mutated(SOC, "thermal-zones {",
                           "opp-hz = <2000000000>; opp-microvolt = <800000>;\n"
                           "\tthermal-zones {")
        self.assertFails(tmp, "opp-hz")

    def test_cooling_maps_rejected(self):
        tmp = self.mutated(SOC, 'type = "passive";',
                           'type = "passive";\n\t\t\t};\n\t\t\tcooling-maps {'
                           '\n\t\t\t\tmap0 { cooling-device = <&performance 0 2>;')
        self.assertFails(tmp, "cooling-maps")

    def test_cooling_cells_rejected(self):
        tmp = self.mutated(OPP, "#performance-domain-cells = <1>;",
                           "#performance-domain-cells = <1>;\n"
                           "\t#cooling-cells = <2>;")
        self.assertFails(tmp, "#cooling-cells")

    def test_performance_domains_rejected(self):
        tmp = self.mutated(SOC, "capacity-dmips-mhz = <1024>;",
                           "capacity-dmips-mhz = <1024>;\n"
                           "\t\t\tperformance-domains = <&performance 0>;")
        self.assertFails(tmp, "performance-domains")

    def test_cpufreq_hw_okay_rejected(self):
        tmp = self.mutated(OPP, 'status = "disabled";', 'status = "okay";')
        self.assertFails(tmp, "okay")

    def test_lvts_okay_rejected(self):
        tmp = self.mutated(SOC, 'compatible = "mediatek,mt6899-lvts";',
                           'compatible = "mediatek,mt6899-lvts";\n'
                           '\t\t\tstatus = "okay";')
        # Block now has okay+disabled; disabled check alone would pass,
        # so also require exact single status via zone/code scan below.
        r = run(tmp)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)

    def test_trip_temperature_drift_rejected(self):
        tmp = self.mutated(SOC, "temperature = <119000>;",
                           "temperature = <85000>;")
        self.assertFails(tmp, "temperature drift")

    def test_zone_rename_rejected(self):
        tmp = self.mutated(SOC, "\t\tsoc-max {", "\t\tsoc-maxx {")
        self.assertFails(tmp, "zone names/order drift")

    def test_config_cpufreq_dt_rejected(self):
        tmp = self.mutated(CFG, "# CONFIG_CPUFREQ_DT is not set",
                           "CONFIG_CPUFREQ_DT=y")
        self.assertFails(tmp, "CPUFREQ_DT=y")

    def test_driver_cooling_registration_rejected(self):
        tmp = self.mutated(DRV, "cpufreq_mtk_mt6899_variant",
                           "cpufreq_cooling_register /*x*/ "
                           "cpufreq_mtk_mt6899_variant")
        self.assertFails(tmp, "cooling registration")

    def test_missing_root_fails_closed(self):
        self.assertFails(ROOT / "does-not-exist", "not a directory")

    def test_comment_mention_is_not_code(self):
        # Existing comments mention operating-points/cooling-maps;
        # real tree passing (test_real_tree_passes) proves comments
        # are stripped, not counted as linkage.
        self.assertIn("cooling-maps", (ROOT / SOC).read_text())


if __name__ == "__main__":
    unittest.main()
