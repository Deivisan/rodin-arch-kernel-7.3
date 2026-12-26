#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""CPU_FREQ_* mirror fail-closed, rodin MT6899 7.3. NAO-FLASHABLE, HW=0.

Residual after lane 1850 (foreign drivers): the 16 CPU_FREQ_* symbols
of the pinned tree (drivers/cpufreq/Kconfig, gregkh v7.3.11) were
mirrored 7/16 in rodin_defconfig, 6/16 in the cpufreq-cooling
fragment and 6/16 in check-rodin-cpufreq-cooling.py, and that checker
is orphan (CI runs only tests/test_73_real_*). Holes proven pre-patch:
CPU_FREQ_STAT=y pinned only in defconfig (fragment/checker silent, a
flip passed both); CPU_FREQ_DEFAULT_GOV_*/GOV_PERFORMANCE/GOV_COMMON/
GOV_ATTR_SET pinned nowhere, so appending DEFAULT_GOV_PERFORMANCE=y +
GOV_PERFORMANCE=y + GOV_COMMON=y to the fragment passed the checker
explicit mode with 0 fails, and mini-build only validates defconfig
lines that are present. Worse, the ARM64 choice default
(DEFAULT_GOV_SCHEDUTIL) selects GOV_PERFORMANCE=y (fallback governor,
statically highest frequency) with no mirror anywhere: the effective
config already carried it invisibly.

Contract: every CPU_FREQ_* symbol explicit, exact anchored line, in
BOTH defconfig and fragment, and in checker REQUIRED (want y) or
FORBIDDEN_ON (want not-set). GOV_PERFORMANCE=y and GOV_ATTR_SET=y are
pinned as-is because DEFAULT_GOV_SCHEDUTIL/GOV_SCHEDUTIL select them;
pinning them off would be a lie the resolver overrides. Only
ARM_MEDIATEK_CPUFREQ_HW=m (node disabled, lane 1768) is the rodin
driver path; untouched. No skip: missing file is a failure.
"""
import ast
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

BASE = pathlib.Path(os.environ.get(
    "RODIN_BASE", pathlib.Path(__file__).resolve().parent.parent))
DEF = "arch/arm64/configs/rodin_defconfig"
FRAG = "arch/arm64/configs/rodin-73-cpufreq-cooling.config"
CHECKER = "scripts/check-rodin-cpufreq-cooling.py"
# symbol -> exact value; None = "# CONFIG_<sym> is not set".
WANT = {
    "CPU_FREQ": "y",
    "CPU_FREQ_STAT": "y",
    "CPU_FREQ_DEFAULT_GOV_SCHEDUTIL": "y",
    "CPU_FREQ_GOV_SCHEDUTIL": "y",
    # Selected by DEFAULT_GOV_SCHEDUTIL / GOV_SCHEDUTIL: pin the
    # resolved truth instead of letting select arm it invisibly.
    "CPU_FREQ_GOV_PERFORMANCE": "y",
    "CPU_FREQ_GOV_ATTR_SET": "y",
    # Choice alternatives + legacy/manual governors + hidden common
    # (selected only by ondemand/conservative): explicitly off, so a
    # DEFAULT_GOV_* flip cannot select one past the governor pins.
    "CPU_FREQ_DEFAULT_GOV_PERFORMANCE": None,
    "CPU_FREQ_DEFAULT_GOV_POWERSAVE": None,
    "CPU_FREQ_DEFAULT_GOV_USERSPACE": None,
    "CPU_FREQ_DEFAULT_GOV_ONDEMAND": None,
    "CPU_FREQ_DEFAULT_GOV_CONSERVATIVE": None,
    "CPU_FREQ_GOV_POWERSAVE": None,
    "CPU_FREQ_GOV_USERSPACE": None,
    "CPU_FREQ_GOV_ONDEMAND": None,
    "CPU_FREQ_GOV_CONSERVATIVE": None,
    "CPU_FREQ_GOV_COMMON": None,
}


def parse(text):
    """symbol -> [values]; None = exact not-set line. Anchored."""
    out = {}
    for line in text.splitlines():
        m = re.match(r"CONFIG_(\w+)=(\S+)$", line) or \
            re.match(r"# CONFIG_(\w+) is not set$", line)
        if m:
            val = m.group(2) if m.lastindex == 2 else None
            out.setdefault(m.group(1), []).append(val)
    return out


def mirror_fails(name, text):
    cfg, fails = parse(text), []
    for sym, want in WANT.items():
        if cfg.get(sym, []) != [want]:
            fails.append(f"{name}: CONFIG_{sym}={cfg.get(sym, [])} "
                         f"want exactly [{want!r}]")
    return fails


def line(sym, val):
    return (f"CONFIG_{sym}={val}" if val
            else f"# CONFIG_{sym} is not set")


class CpufreqGovernors(unittest.TestCase):
    def read(self, rel):
        p = BASE / rel
        self.assertTrue(p.is_file(), f"missing {rel}")
        return p.read_text(errors="strict")

    def test_all_16_mirrored_in_defconfig_and_fragment(self):
        self.assertEqual(len(WANT), 16)
        for rel in (DEF, FRAG):
            self.assertEqual(mirror_fails(rel, self.read(rel)), [])

    def test_checker_mirrors_all_and_keeps_hw_module(self):
        tree = ast.parse(self.read(CHECKER))
        lists = {n.targets[0].id: ast.literal_eval(n.value)
                 for n in tree.body if isinstance(n, ast.Assign)
                 and getattr(n.targets[0], "id", "") in
                 ("FORBIDDEN_ON", "REQUIRED")}
        for sym, want in WANT.items():
            if want is None:
                self.assertIn(sym, lists["FORBIDDEN_ON"], sym)
                self.assertNotIn(sym, lists["REQUIRED"], sym)
            else:
                self.assertEqual(lists["REQUIRED"].get(sym), want, sym)
                self.assertNotIn(sym, lists["FORBIDDEN_ON"], sym)
        # Lane 1768 decision untouched: MTK cpufreq-hw stays =m.
        self.assertEqual(lists["REQUIRED"]["ARM_MEDIATEK_CPUFREQ_HW"],
                         "m")
        self.assertEqual(parse(self.read(FRAG))
                         ["ARM_MEDIATEK_CPUFREQ_HW"], ["m"])

    def test_mutations_fail(self):
        good = "\n".join(line(s, v) for s, v in WANT.items()) + "\n"
        self.assertEqual(mirror_fails("synthetic", good), [])
        for sym in ("CPU_FREQ_STAT", "CPU_FREQ_GOV_PERFORMANCE",
                    "CPU_FREQ_DEFAULT_GOV_PERFORMANCE",
                    "CPU_FREQ_DEFAULT_GOV_SCHEDUTIL",
                    "CPU_FREQ_GOV_COMMON"):
            pin = line(sym, WANT[sym])
            flipped = line(sym, None if WANT[sym] else "y")
            for bad in (good.replace(pin, flipped),
                        good.replace(pin + "\n", ""),
                        good.replace(pin, pin + " # mirror"),
                        good + f"{flipped}\n"):
                self.assertTrue(mirror_fails("mutated", bad),
                                f"mutation passed for {sym}")

    def test_checker_itself_rejects_default_gov_flip(self):
        tmp = pathlib.Path(tempfile.mkdtemp(prefix="cpufreq-gov-"))
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        shutil.copytree(BASE / "arch/arm64/boot/dts/mediatek",
                        tmp / "arch/arm64/boot/dts/mediatek")
        for rel in ("drivers/cpufreq/mediatek-cpufreq-hw.c",
                    CHECKER, FRAG, DEF):
            dst = tmp / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(BASE / rel, dst)

        def run():
            return subprocess.run(
                [sys.executable, str(tmp / CHECKER), str(tmp),
                 "--fragment", str(tmp / FRAG),
                 "--defconfig", str(tmp / DEF)],
                capture_output=True, text=True, timeout=60)

        r = run()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        frag = tmp / FRAG
        orig = frag.read_text()
        # The pre-patch hole: default-governor flip selecting the
        # performance governor past every mirror.
        frag.write_text(orig.replace(
            "# CONFIG_CPU_FREQ_DEFAULT_GOV_PERFORMANCE is not set",
            "CONFIG_CPU_FREQ_DEFAULT_GOV_PERFORMANCE=y", 1))
        r = run()
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("CPU_FREQ_DEFAULT_GOV_PERFORMANCE", r.stderr)
        # Orphan pin: dropping CPU_FREQ_STAT from the fragment.
        frag.write_text(orig.replace("CONFIG_CPU_FREQ_STAT=y\n", "", 1))
        r = run()
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("CPU_FREQ_STAT", r.stderr)


if __name__ == "__main__":
    unittest.main()
