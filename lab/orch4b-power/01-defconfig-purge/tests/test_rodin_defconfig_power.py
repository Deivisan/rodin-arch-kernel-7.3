"""Fail-closed tests: rodin defconfig power purge (NAO-FLASHABLE, HW=0).

Positive: staging defconfig passes, alone and with the full
fragment set (original fragments + corrected pcie/power overlay
simulated in a tmp dir by the caller via RODIN_FRAGMENTS_SRC).
Negative: every mutation below must FAIL -- a checker that only
passes the good file proves nothing.
"""
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts/check-rodin-defconfig-power.py"
DEFCONFIG = ROOT / "arch/arm64/configs/rodin_defconfig"
GOOD = DEFCONFIG.read_text()


def run(defconfig_text=None, fragments=None):
    with tempfile.TemporaryDirectory() as td:
        td = pathlib.Path(td)
        dc = td / "rodin_defconfig"
        dc.write_text(GOOD if defconfig_text is None else defconfig_text)
        cmd = [sys.executable, str(CHECKER), str(dc)]
        if fragments is not None:
            fdir = td / "frags"
            fdir.mkdir()
            for name, text in fragments.items():
                (fdir / name).write_text(text)
            cmd += ["--fragments", str(fdir)]
        r = subprocess.run(cmd, capture_output=True, text=True,
                           timeout=30)
        return r.returncode, r.stdout + r.stderr


def mutate(old, new):
    assert old in GOOD, old
    return GOOD.replace(old, new, 1)


class TestPowerPurge(unittest.TestCase):
    def test_good_defconfig_passes(self):
        rc, out = run()
        self.assertEqual(rc, 0, out)
        self.assertIn("PASS", out)

    def test_staging_fragments_pass(self):
        frags = {p.name: p.read_text() for p in
                 (ROOT / "arch/arm64/configs").glob("*.config")}
        self.assertIn("rodin-73-power-failclosed.config", frags)
        self.assertIn("rodin-73-pcie.config", frags)
        rc, out = run(fragments=frags)
        self.assertEqual(rc, 0, out)

    def test_full_fragment_set_if_provided(self):
        src = os.environ.get("RODIN_FRAGMENTS_SRC")
        if not src:
            self.skipTest("RODIN_FRAGMENTS_SRC not set")
        frags = {p.name: p.read_text()
                 for p in pathlib.Path(src).glob("*.config")}
        # Overlay corrected fragments (path-final staging wins).
        for p in (ROOT / "arch/arm64/configs").glob("*.config"):
            frags[p.name] = p.read_text()
        rc, out = run(fragments=frags)
        self.assertEqual(rc, 0, out)
        self.assertIn("WARN", out)  # infra divergences stay visible

    def test_each_actuation_resurrection_fails(self):
        for sym in ("THERMAL_EMULATION", "THERMAL_GOV_USER_SPACE",
                    "CHARGER_BQ25980", "CPUFREQ_DT", "REMOTEPROC",
                    "REMOTEPROC_CDEV", "PSTORE_RAM", "BT", "CFG80211",
                    "MAC80211", "POWERCAP", "IDLE_INJECT", "MTK_SVS",
                    "MTK_PMIC_WRAP", "I2C_CHARDEV", "SPI_SPIDEV",
                    "UIO", "CMA", "USB_DWC3", "TOUCHSCREEN_GOODIX",
                    "CPU_FREQ_GOV_USERSPACE", "PM_USERSPACE_AUTOSLEEP",
                    "HIBERNATION", "REGULATOR_MT6359", "MFD_MT6360",
                    "ARM_SCMI_CPUFREQ", "ARM_MEDIATEK_CPUFREQ"):
            with self.subTest(sym=sym):
                rc, out = run(mutate(f"# CONFIG_{sym} is not set",
                                     f"CONFIG_{sym}=y"))
                self.assertEqual(rc, 1, out)

    def test_new_family_member_fails(self):
        # A charger/regulator part nobody listed yet is still FAIL.
        for sym in ("CHARGER_BQ25985", "REGULATOR_MT6375",
                    "BT_HCIUART_MTK", "POWER_RESET_MTK"):
            with self.subTest(sym=sym):
                rc, out = run(GOOD + f"CONFIG_{sym}=m\n")
                self.assertEqual(rc, 1, out)

    def test_gauge_without_transport_fails(self):
        rc, out = run(mutate("CONFIG_BATTERY_BQ27XXX=m",
                             "CONFIG_BATTERY_BQ27XXX=y"))
        self.assertEqual(rc, 1, out)
        rc, out = run(mutate("CONFIG_BATTERY_BQ27XXX_I2C=m\n", ""))
        self.assertEqual(rc, 1, out)

    def test_absent_hard_off_fails(self):
        rc, out = run(mutate("# CONFIG_THERMAL_EMULATION is not set\n",
                             ""))
        self.assertEqual(rc, 1, out)

    def test_orphan_child_fails(self):
        rc, out = run(GOOD + "CONFIG_BT_RFCOMM=m\n")
        self.assertEqual(rc, 1, out)

    def test_local_symbol_built_in_fails(self):
        rc, out = run(GOOD + "CONFIG_ARM_MEDIATEK_CPUFREQ_HW=y\n")
        self.assertEqual(rc, 1, out)
        rc, out = run(GOOD + "CONFIG_ARM_MEDIATEK_CPUFREQ_HW=m\n")
        self.assertEqual(rc, 0, out)

    def test_malformed_duplicate_empty_fail(self):
        for bad in ("", "  \n", GOOD + "CONFIG_BT=false\n",
                    GOOD + "CONFIG_BT=2\n", GOOD + "CONFIG_BT\n",
                    GOOD + "CONFIG_CPU_FREQ=y\n",
                    GOOD.replace("NAO-FLASHABLE", "FLASHABLE", 1)):
            with self.subTest(bad=bad[:40]):
                rc, out = run(bad)
                self.assertEqual(rc, 1, out)

    def test_fragment_resurrection_and_conflict_fail(self):
        rc, out = run(fragments={"x.config": "CONFIG_BT=m\n"})
        self.assertEqual(rc, 1, out)
        rc, out = run(fragments={
            "a.config": "CONFIG_PCI=y\n",
            "b.config": "# CONFIG_PCI is not set\n"})
        self.assertEqual(rc, 1, out)  # merge order must not decide

    def test_missing_inputs_fail_closed(self):
        r = subprocess.run([sys.executable, str(CHECKER),
                            "/nonexistent/rodin_defconfig"],
                           capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 2)
        rc, out = run(fragments={})
        self.assertEqual(rc, 1, out)


    # --- mutantes orch4b-checkers (fail-open cacados) ---

    def test_suspend_pm_sleep_on_fails(self):
        for sym in ("SUSPEND", "PM_SLEEP"):
            rc, out = run(mutate(f"# CONFIG_{sym} is not set",
                                 f"CONFIG_{sym}=y"))
            self.assertEqual(rc, 1, out)

    def test_fragment_unaudited_and_required_divergence_fail(self):
        # Fragment introducing a symbol absent in defconfig, and
        # fragment disabling a REQUIRED symbol (was WARN-only).
        rc, out = run(fragments={"x.config": "CONFIG_SUSPEND=y\n"})
        self.assertEqual(rc, 1, out)
        rc, out = run(fragments={
            "x.config": "# CONFIG_MEDIATEK_WATCHDOG is not set\n"})
        self.assertEqual(rc, 1, out)
        rc, out = run(fragments={
            "x.config": 'CONFIG_LOCALVERSION="-evil"\n'})
        self.assertEqual(rc, 1, out)

if __name__ == "__main__":
    unittest.main()
