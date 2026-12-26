#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Foreign cpufreq fail-closed, rodin MT6899 7.3. NAO-FLASHABLE, HW=0.

Only ARM_MEDIATEK_CPUFREQ_HW=m (node disabled) is the rodin path.
Every foreign-SoC/generic cpufreq driver in the pinned tree
(drivers/cpufreq/Kconfig{,.arm}) must stay explicitly not-set in
BOTH rodin_defconfig (what mini-build resolves) and the
cpufreq-cooling fragment (checker explicit mode), and must be in
the checker's FORBIDDEN_ON. Absent is not off: COMPILE_TEST, a
foreign ARCH_*, RUST (CPUFREQ_DT_RUST) or GENERIC_ARCH_TOPOLOGY
(CPUFREQ_VIRT, selected by arm64) would make them selectable
while checker/mini-build stayed green. Exact anchored lines only:
a pin in a comment, a duplicate, or =m/=y each FAIL.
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
FOREIGN = [
    "CPUFREQ_DT_RUST", "CPUFREQ_VIRT", "ACPI_CPPC_CPUFREQ_FIE",
    "ARM_ALLWINNER_SUN50I_CPUFREQ_NVMEM", "ARM_AIROHA_SOC_CPUFREQ",
    "ARM_APPLE_SOC_CPUFREQ", "ARM_ARMADA_37XX_CPUFREQ",
    "ARM_ARMADA_8K_CPUFREQ", "ARM_VEXPRESS_SPC_CPUFREQ",
    "ARM_BRCMSTB_AVS_CPUFREQ", "ARM_HIGHBANK_CPUFREQ",
    "ARM_IMX_CPUFREQ_DT", "ARM_QCOM_CPUFREQ_NVMEM",
    "ARM_QCOM_CPUFREQ_HW", "ARM_RASPBERRYPI_CPUFREQ",
    "ARM_STI_CPUFREQ", "ARM_TEGRA20_CPUFREQ",
    "ARM_TEGRA124_CPUFREQ", "ARM_TEGRA186_CPUFREQ",
    "ARM_TEGRA194_CPUFREQ", "ARM_TI_CPUFREQ",
]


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


def foreign_fails(name, text):
    cfg, fails = parse(text), []
    for sym in FOREIGN:
        got = cfg.get(sym, [])
        if got != [None]:
            fails.append(f"{name}: CONFIG_{sym}={got} want exactly "
                         f"one '# CONFIG_{sym} is not set'")
    return fails


class ForeignCpufreq(unittest.TestCase):
    def read(self, rel):
        p = BASE / rel
        self.assertTrue(p.is_file(), f"missing {rel}")
        return p.read_text(errors="strict")

    def test_pins_exact_in_defconfig_and_fragment(self):
        for rel in (DEF, FRAG):
            self.assertEqual(foreign_fails(rel, self.read(rel)), [])

    def test_checker_forbids_all_and_keeps_hw_module(self):
        tree = ast.parse(self.read(CHECKER))
        lists = {n.targets[0].id: ast.literal_eval(n.value)
                 for n in tree.body if isinstance(n, ast.Assign)
                 and getattr(n.targets[0], "id", "") in
                 ("FORBIDDEN_ON", "REQUIRED")}
        self.assertEqual(set(FOREIGN) - set(lists["FORBIDDEN_ON"]),
                         set())
        # Lane 1768 decision untouched: MTK cpufreq-hw stays =m.
        self.assertEqual(lists["REQUIRED"]["ARM_MEDIATEK_CPUFREQ_HW"],
                         "m")
        self.assertEqual(parse(self.read(FRAG))
                         ["ARM_MEDIATEK_CPUFREQ_HW"], ["m"])

    def test_mutations_fail(self):
        good = "\n".join(f"# CONFIG_{s} is not set" for s in FOREIGN)
        self.assertEqual(foreign_fails("synthetic", good), [])
        for sym in ("CPUFREQ_VIRT", "ARM_QCOM_CPUFREQ_HW",
                    "CPUFREQ_DT_RUST"):
            pin = f"# CONFIG_{sym} is not set"
            for bad in (good.replace(pin, f"CONFIG_{sym}=m"),
                        good.replace(pin, f"CONFIG_{sym}=y"),
                        good.replace(pin + "\n", ""),
                        good.replace(pin, pin + " # foreign"),
                        good + f"\nCONFIG_{sym}=m"):
                self.assertTrue(foreign_fails("mutated", bad),
                                f"mutation passed for {sym}: {bad}")

    def test_checker_itself_rejects_foreign_module(self):
        tmp = pathlib.Path(tempfile.mkdtemp(prefix="cpufreq-ext-"))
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
        frag.write_text(frag.read_text().replace(
            "# CONFIG_ARM_QCOM_CPUFREQ_HW is not set",
            "CONFIG_ARM_QCOM_CPUFREQ_HW=m", 1))
        r = run()
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("ARM_QCOM_CPUFREQ_HW", r.stderr)


if __name__ == "__main__":
    unittest.main()
