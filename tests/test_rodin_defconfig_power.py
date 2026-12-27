#!/usr/bin/env python3
"""Fail-closed tests: rodin defconfig power purge (NAO-FLASHABLE).

Lane 27-placar4: mesma cobertura do teste anterior, sem
tempfile/subprocess por mutacao -- importa parse()/check_cfg()
do checker e muta o defconfig real em memoria. O positivo e o
fail-closed de entrada ausente seguem via CLI (somente leitura).
Roda: python3 -B -m unittest tests.test_rodin_defconfig_power
"""
import importlib.util
import os
import pathlib
import subprocess
import sys
import unittest

HERE = pathlib.Path(__file__).resolve()
CHECKER_REL = "scripts/check-rodin-defconfig-power.py"
DEFCONFIG_REL = "arch/arm64/configs/rodin_defconfig"


def _root():
    cands = [os.environ.get("RODIN73_ROOT"), str(HERE.parents[1]),
             str(HERE.parents[4] / "73-consolidado-local" / "repo")]
    for c in cands:
        if c and (pathlib.Path(c) / CHECKER_REL).is_file():
            return pathlib.Path(c)
    raise AssertionError(f"arvore rodin nao achada: {cands}")


ROOT = _root()
_spec = importlib.util.spec_from_file_location(
    "powerchk", ROOT / CHECKER_REL)
CHK = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(CHK)
GOOD = (ROOT / DEFCONFIG_REL).read_text()


def errors_of(text, fragments=None):
    """Replica main() sem IO: header, parse, check_cfg, REQUIRED,
    LOCALVERSION e fragmentos (ressurreicao/conflito)."""
    errors = []
    if "NAO-FLASHABLE" not in text:
        errors.append("defconfig: NAO-FLASHABLE header missing")
    cfg = CHK.parse(text, "rodin_defconfig", errors)
    CHK.check_cfg(cfg, "rodin_defconfig", errors,
                  require_explicit_off=True)
    for sym, want in sorted(CHK.REQUIRED.items()):
        if cfg.get(sym) != want:
            errors.append(f"defconfig: CONFIG_{sym}={cfg.get(sym)} "
                          f"want ={want}")
    if cfg.get("LOCALVERSION") != '"-rodin-7.3-nao-flashable"':
        errors.append("defconfig: LOCALVERSION divergente")
    if fragments is not None:
        if not fragments:
            errors.append("fragments: no *.config")
        seen = {}
        for name in sorted(fragments):
            fcfg = CHK.parse(fragments[name], name, errors)
            CHK.check_cfg(fcfg, name, errors,
                          require_explicit_off=False)
            for sym, val in sorted(fcfg.items()):
                if sym in seen and seen[sym][1] != val:
                    errors.append(f"fragments: CONFIG_{sym} conflito")
                seen.setdefault(sym, (name, val))
                if sym in cfg and cfg[sym] != val and (
                        sym in CHK.HARD_OFF or
                        sym.startswith(CHK.FAMILY_PREFIXES)):
                    errors.append(f"fragment {name}: CONFIG_{sym} "
                                  "power actuation")
    return errors


def mutate(old, new):
    assert old in GOOD, old
    return GOOD.replace(old, new, 1)


class TestPowerPurge(unittest.TestCase):
    def test_good_defconfig_passes(self):
        self.assertEqual(errors_of(GOOD), [])
        r = subprocess.run([sys.executable, "-B",
                            str(ROOT / CHECKER_REL)],
                           capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("PASS", r.stdout)

    def test_staging_fragments_pass(self):
        # So fragmentos rodin-73-*: seed-off.config e seed integral,
        # nao fragmento -- inclui-lo (glob antigo) gera conflito
        # real (THERMAL_STATISTICS) e reprova o checker com razao.
        frags = {p.name: p.read_text() for p in
                 (ROOT / "arch/arm64/configs").glob("rodin-73-*.config")}
        self.assertIn("rodin-73-power-failclosed.config", frags)
        self.assertIn("rodin-73-pcie.config", frags)
        self.assertEqual(errors_of(GOOD, frags), [])

    def test_each_actuation_resurrection_fails(self):
        for sym in ("THERMAL_EMULATION", "THERMAL_GOV_USER_SPACE",
                    "CHARGER_BQ25980", "CPUFREQ_DT", "REMOTEPROC",
                    "REMOTEPROC_CDEV", "PSTORE_RAM", "BT", "CFG80211",
                    "MAC80211", "POWERCAP", "IDLE_INJECT", "MTK_SVS",
                    "MTK_PMIC_WRAP", "I2C_CHARDEV", "SPI_SPIDEV",
                    "UIO", "USB_DWC3", "TOUCHSCREEN_GOODIX",
                    "CPU_FREQ_GOV_USERSPACE", "PM_USERSPACE_AUTOSLEEP",
                    "HIBERNATION", "REGULATOR_MT6359", "MFD_MT6360",
                    "ARM_SCMI_CPUFREQ", "ARM_MEDIATEK_CPUFREQ"):
            with self.subTest(sym=sym):
                self.assertTrue(errors_of(mutate(
                    f"# CONFIG_{sym} is not set", f"CONFIG_{sym}=y")))

    def test_new_family_member_fails(self):
        for sym in ("CHARGER_BQ25985", "REGULATOR_MT6375",
                    "BT_HCIUART_MTK", "POWER_RESET_MTK"):
            with self.subTest(sym=sym):
                self.assertTrue(errors_of(GOOD + f"CONFIG_{sym}=m\n"))

    def test_gauge_without_transport_fails(self):
        self.assertTrue(errors_of(mutate(
            "CONFIG_BATTERY_BQ27XXX=m", "CONFIG_BATTERY_BQ27XXX=y")))
        self.assertTrue(errors_of(mutate(
            "CONFIG_BATTERY_BQ27XXX_I2C=m\n", "")))

    def test_absent_hard_off_fails(self):
        self.assertTrue(errors_of(mutate(
            "# CONFIG_THERMAL_EMULATION is not set\n", "")))

    def test_orphan_child_fails(self):
        self.assertTrue(errors_of(GOOD + "CONFIG_BT_RFCOMM=m\n"))

    def test_local_symbol_built_in_fails(self):
        # ja =m no defconfig: builtin reprova, =m e o pin atual
        self.assertIn("CONFIG_ARM_MEDIATEK_CPUFREQ_HW=m\n", GOOD)
        self.assertTrue(errors_of(mutate(
            "CONFIG_ARM_MEDIATEK_CPUFREQ_HW=m",
            "CONFIG_ARM_MEDIATEK_CPUFREQ_HW=y")))
        self.assertEqual(errors_of(GOOD), [])

    def test_malformed_duplicate_empty_fail(self):
        for bad in ("", "  \n", GOOD + "CONFIG_BT=false\n",
                    GOOD + "CONFIG_BT=2\n", GOOD + "CONFIG_BT\n",
                    GOOD + "CONFIG_CPU_FREQ=y\n",
                    GOOD.replace("NAO-FLASHABLE", "FLASHABLE")):
            with self.subTest(bad=bad[:40]):
                self.assertTrue(errors_of(bad))

    def test_fragment_resurrection_and_conflict_fail(self):
        self.assertTrue(errors_of(GOOD, {"x.config": "CONFIG_BT=m\n"}))
        self.assertTrue(errors_of(GOOD, {
            "a.config": "CONFIG_PCI=y\n",
            "b.config": "# CONFIG_PCI is not set\n"}))
        self.assertTrue(errors_of(GOOD, {}))

    def test_missing_inputs_fail_closed(self):
        r = subprocess.run([sys.executable, "-B",
                            str(ROOT / CHECKER_REL),
                            "/nonexistent/rodin_defconfig"],
                           capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 2)


if __name__ == "__main__":
    unittest.main()
