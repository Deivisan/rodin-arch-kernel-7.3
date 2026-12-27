#!/usr/bin/env python3
# Fail-closed tests, lane 07 cpufreq-cooling. NAO-FLASHABLE, HW=0.
# Run: timeout 60 python3 -m unittest discover -s tests -v
# Root override: CPUFREQ_COOLING_ROOT=<worktree>
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
LANE = HERE.parent
CHECKER = LANE / "path-final/scripts/check-rodin-cpufreq-cooling.py"
FRAG = LANE / ("path-final/arch/arm64/configs/"
               "rodin-73-cpufreq-cooling.config")
ROOT = pathlib.Path(os.environ.get(
    "CPUFREQ_COOLING_ROOT",
    LANE / "../../orch4-power2")).resolve()
OPP = "arch/arm64/boot/dts/mediatek/mt6899-opp-cpufreq.dtsi"
SOC = "arch/arm64/boot/dts/mediatek/mt6899.dtsi"
DRV = "drivers/cpufreq/mediatek-cpufreq-hw.c"
DEF = "arch/arm64/configs/rodin_defconfig"


def run(root, *args):
    return subprocess.run([sys.executable, str(CHECKER), str(root), *args],
                          capture_output=True, text=True, timeout=55)


class CpufreqCooling(unittest.TestCase):
    def mutated(self, rel, old, new, frag_text=None):
        tmp = pathlib.Path(tempfile.mkdtemp(prefix="cpufreq-cooling-"))
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        src = ROOT / "arch/arm64/boot/dts/mediatek"
        dst = tmp / "arch/arm64/boot/dts/mediatek"
        dst.mkdir(parents=True)
        for p in list(src.glob("*.dtsi")) + list(src.glob("*.dts")):
            shutil.copy2(p, dst / p.name)
        for rel2 in (DEF, DRV):
            (tmp / rel2).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / rel2, tmp / rel2)
        frag = tmp / "frag.config"
        frag.write_text(frag_text if frag_text is not None
                        else FRAG.read_text())
        if rel is not None:
            target = tmp / rel
            text = target.read_text()
            self.assertIn(old, text, f"anchor missing in {rel}")
            target.write_text(text.replace(old, new, 1))
        return tmp, frag

    def assertFails(self, root, needle, *args):
        r = run(root, *args)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn(needle, r.stderr)

    def test_real_tree_fragment_passes(self):
        r = run(ROOT, "--fragment", str(FRAG))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("PASS", r.stdout)

    def test_merge_reconciles_defconfig(self):
        r = run(ROOT, "--fragment", str(FRAG),
                "--defconfig", str(ROOT / DEF))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        # Divergences named, not papered over.
        for sym in ("CPUFREQ_DT", "ARM_MEDIATEK_CPUFREQ", "CPU_THERMAL",
                    "DEVFREQ_THERMAL", "CPU_IDLE_THERMAL",
                    "ARM_MEDIATEK_CPUFREQ_HW"):
            self.assertIn(f"CONFIG_{sym} ", r.stdout)

    def test_raw_defconfig_fails_closed(self):
        self.assertFails(ROOT, "CONFIG_CPUFREQ_DT=y",
                         "--raw-defconfig", str(ROOT / DEF))
        r = run(ROOT, "--raw-defconfig", str(ROOT / DEF))
        for sym in ("ARM_MEDIATEK_CPUFREQ=y", "CPU_THERMAL=y",
                    "DEVFREQ_THERMAL=y", "CPU_IDLE_THERMAL=y",
                    "ARM_MEDIATEK_CPUFREQ_HW=ABSENT"):
            self.assertIn(sym, r.stderr)

    def test_invented_opp_rejected(self):
        tmp, frag = self.mutated(
            OPP, 'status = "disabled";',
            'operating-points-v2 = <&opp_table>;\n\tstatus = "disabled";')
        self.assertFails(tmp, "operating-points", "--fragment", str(frag))

    def test_opp_hz_microvolt_rejected(self):
        tmp, frag = self.mutated(
            SOC, "thermal-zones {",
            "opp-hz = <2000000000>; opp-microvolt = <800000>;\n"
            "\tthermal-zones {")
        self.assertFails(tmp, "opp-hz", "--fragment", str(frag))

    def test_sustainable_power_rejected(self):
        tmp, frag = self.mutated(
            SOC, "polling-delay = <0>;",
            "polling-delay = <0>; sustainable-power = <5000>;")
        self.assertFails(tmp, "sustainable-power", "--fragment", str(frag))

    def test_cooling_map_dangling_label(self):
        tmp, frag = self.mutated(
            SOC, 'type = "passive";',
            'type = "passive"; };\n\t\t\tcooling-maps { map0 { '
            'cooling-device = <&cooler_inventado 0 2>; };')
        self.assertFails(tmp, "dangling label", "--fragment", str(frag))

    def test_cooling_map_to_disabled_nonprovider(self):
        # &performance exists but disabled + no #cooling-cells.
        tmp, frag = self.mutated(
            SOC, 'type = "passive";',
            'type = "passive"; };\n\t\t\tcooling-maps { map0 { '
            'cooling-device = <&performance 0 2>; };')
        r = run(tmp, "--fragment", str(frag))
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("no #cooling-cells", r.stderr)
        self.assertIn('status="disabled"', r.stderr)
        self.assertIn("not a proven cooling-device", r.stderr)

    def test_cooling_map_syntactically_perfect_still_unproven(self):
        # Fake provider: #cooling-cells + okay. Syntax != proof.
        tmp, frag = self.mutated(
            OPP, 'status = "disabled";',
            '#cooling-cells = <2>;\n\tstatus = "okay";')
        soc = tmp / SOC
        soc.write_text(soc.read_text().replace(
            'type = "passive";',
            'type = "passive"; };\n\t\t\tcooling-maps { map0 { '
            'cooling-device = <&performance 0 2>; };', 1))
        self.assertFails(tmp, "not a proven cooling-device",
                         "--fragment", str(frag))

    def test_cooling_cells_advertised_alone_rejected(self):
        tmp, frag = self.mutated(
            OPP, 'status = "disabled";',
            '#cooling-cells = <2>;\n\tstatus = "disabled";')
        self.assertFails(tmp, "advertises #cooling-cells",
                         "--fragment", str(frag))

    def test_driver_cooling_registration_rejected(self):
        tmp, frag = self.mutated(
            DRV, "cpufreq_mtk_mt6899_variant",
            "cpufreq_cooling_register /*x*/ cpufreq_mtk_mt6899_variant")
        self.assertFails(tmp, "cooling registration",
                         "--fragment", str(frag))

    def test_performance_domains_rejected(self):
        tmp, frag = self.mutated(
            OPP, 'status = "disabled";',
            'performance-domains = <&performance 0>;\n'
            '\tstatus = "disabled";')
        self.assertFails(tmp, "performance-domains",
                         "--fragment", str(frag))

    def test_status_okay_flip_rejected(self):
        tmp, frag = self.mutated(OPP, 'status = "disabled";',
                                 'status = "okay";')
        self.assertFails(tmp, "status okay", "--fragment", str(frag))

    def test_trip_drift_rejected(self):
        tmp, frag = self.mutated(SOC, "temperature = <119000>;",
                                 "temperature = <85000>;")
        self.assertFails(tmp, "temperature drift",
                         "--fragment", str(frag))

    def test_fragment_cpu_thermal_module_rejected(self):
        # =m is not off: module registers cooling on policy creation.
        bad = FRAG.read_text().replace(
            "# CONFIG_CPU_THERMAL is not set", "CONFIG_CPU_THERMAL=m")
        tmp, frag = self.mutated(None, "", "", frag_text=bad)
        self.assertFails(tmp, "CONFIG_CPU_THERMAL=m",
                         "--fragment", str(frag))

    def test_fragment_hw_builtin_rejected(self):
        bad = FRAG.read_text().replace("CONFIG_ARM_MEDIATEK_CPUFREQ_HW=m",
                                       "CONFIG_ARM_MEDIATEK_CPUFREQ_HW=y")
        tmp, frag = self.mutated(None, "", "", frag_text=bad)
        self.assertFails(tmp, "ARM_MEDIATEK_CPUFREQ_HW=y (want m)",
                         "--fragment", str(frag))

    def test_fragment_missing_symbol_rejected(self):
        bad = FRAG.read_text().replace("# CONFIG_CPUFREQ_DT is not set\n",
                                       "")
        tmp, frag = self.mutated(None, "", "", frag_text=bad)
        self.assertFails(tmp, "CONFIG_CPUFREQ_DT=ABSENT",
                         "--fragment", str(frag))

    def test_fragment_duplicate_symbol_rejected(self):
        bad = FRAG.read_text() + "CONFIG_CPU_THERMAL=y\n"
        tmp, frag = self.mutated(None, "", "", frag_text=bad)
        self.assertFails(tmp, "duplicate CONFIG_CPU_THERMAL",
                         "--fragment", str(frag))

    def test_missing_root_fails_closed(self):
        r = run(ROOT / "nao-existe", "--fragment", str(FRAG))
        self.assertEqual(r.returncode, 1)


    # --- mutantes orch4b-checkers (fail-open cacados) ---

    def test_board_override_lvts_cpuhvfs_okay_rejected(self):
        tmp, frag = self.mutated(
            "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts",
            "&uart0 {",
            '&lvts { status = "okay"; };\n'
            '&cpuhvfs { status = "okay"; };\n&uart0 {')
        self.assertFails(tmp, "re-enabled by override",
                         "--fragment", str(frag))

    def test_cooling_device_multi_phandle_rejected(self):
        tmp, frag = self.mutated(
            "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts",
            "&uart0 {",
            "foo { cooling-maps { map { cooling-device = "
            "<&lvts>, <&invented>; }; }; };\n&uart0 {")
        self.assertFails(tmp, "cooling", "--fragment", str(frag))

    def test_fragment_linha_malformada_rejected(self):
        bad = FRAG.read_text() + "CONFIG_CPU_THERMAL=y # liga\n"
        tmp, frag = self.mutated(None, "", "", frag_text=bad)
        self.assertFails(tmp, "malformed", "--fragment", str(frag))

if __name__ == "__main__":
    unittest.main()
