#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Mutant tests for scripts/check-rodin-suspend-resume-policy.py.

The resume/wakeup side of the MT6899 suspend skeleton was not
pinned before: a .wake callback plus wakeup_source_register()
passed check-rodin-suspend-driver.py.  Builds a synthetic tree
(skeleton copied from this repo, minimal config/DTSI pins),
proves the policy checker passes on it, then proves each mutant
is rejected.  No hardware, no build: NAO-FLASHABLE, HW=0.
Run: python3 -m unittest tests.test_73_real_suspend_resume_policy
(or via scripts/ci/run-lane-tests.sh glob test_73_real_*).

Codigo12 lane4: the checker was a dead gate -- it only ever ran
against this synthetic tree, never against the real tree in CI
(zero mentions in any workflow), so real config/DTSI/Kconfig/
Makefile drift was invisible.  It is now wired directly into
ci-guardas.yml, test_real_tree_passes pins it against ROOT, and
the mutant list covers select/imply/def_bool/default of
PM_AUTOSLEEP/CPU_PM, extra obj-y/obj-m, EINVAL/EOPNOTSUPP=0
redefines and PM_AUTOSLEEP=y in a third config fragment (all
13 passed the previous checker).
"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts/check-rodin-suspend-resume-policy.py"
C_REL = "drivers/misc/mediatek/suspend/mt6899-suspend-rodin.c"
H_REL = "drivers/misc/mediatek/suspend/mt6899-suspend-gate.h"
K_REL = "drivers/misc/mediatek/suspend/Kconfig.mt6899-suspend"
M_REL = "drivers/misc/mediatek/suspend/Makefile.mt6899-suspend"


def make_tree(base: Path) -> Path:
    for rel in (C_REL, H_REL, K_REL, M_REL):
        dst = base / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / rel, dst)
    for rel in ["arch/arm64/configs/rodin_defconfig",
                "arch/arm64/configs/rodin-73-power-failclosed.config",
                "arch/arm64/configs/rodin-73-power-fonte-unica.config"]:
        p = base / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("# CONFIG_PM_AUTOSLEEP is not set\n"
                     "# CONFIG_CPU_PM is not set\n")
    dtsi = base / "arch/arm64/boot/dts/mediatek/mt6899.dtsi"
    dtsi.parent.mkdir(parents=True, exist_ok=True)
    dtsi.write_text(
        '\t\tidle-states {\n'
        '\t\t\ts2idle: s2idle {\n'
        '\t\t\t\tstatus = "disabled";\n'
        "\t\t\t\tarm,psci-suspend-param = <0x020180ff>;\n"
        "\t\t\t};\n\t\t};\n")
    return base


def run_checker(root: Path) -> int:
    return subprocess.run(
        [sys.executable, str(CHECKER), "--root", str(root)],
        capture_output=True, text=True).returncode


def mutate(root: Path, rel: str, old: str, new: str):
    p = root / rel
    text = p.read_text()
    assert old in text, f"mutant anchor missing in {rel}: {old!r}"
    p.write_text(text.replace(old, new, 1))


MUTANTS = [
    ("wake-callback", C_REL,
     "\t.enter = mt6899_suspend_enter,",
     "\t.enter = mt6899_suspend_enter,\n"
     "\t.wake = mt6899_suspend_valid,"),
    ("recover-callback", C_REL,
     "\t.enter = mt6899_suspend_enter,",
     "\t.enter = mt6899_suspend_enter,\n"
     "\t.recover = mt6899_suspend_valid,"),
    ("begin-accepts", C_REL,
     "mt6899_suspend_begin(suspend_state_t state)\n{\n"
     "\treturn mt6899_suspend_gate_begin(state);",
     "mt6899_suspend_begin(suspend_state_t state)\n{\n"
     "\treturn 0;"),
    ("prepare-accepts", C_REL,
     "mt6899_suspend_prepare(void)\n{\n"
     "\treturn mt6899_suspend_gate_prepare();",
     "mt6899_suspend_prepare(void)\n{\n\treturn 0;"),
    ("gate-prepare-accepts", H_REL,
     "mt6899_suspend_gate_prepare(void)\n{\n"
     "\treturn -EOPNOTSUPP;",
     "mt6899_suspend_gate_prepare(void)\n{\n\treturn 0;"),
    ("gate-lock-flip", H_REL,
     "#define MT6899_SUSPEND_ENABLED 0",
     "#define MT6899_SUSPEND_ENABLED 1"),
    ("begin-dropped", C_REL,
     "\t.begin = mt6899_suspend_begin,\n", ""),
    ("wakeup-source-register", C_REL,
     "module_platform_driver(mt6899_suspend_driver);",
     "static void *ws = wakeup_source_register(0, \"x\");\n"
     "module_platform_driver(mt6899_suspend_driver);"),
    ("device-init-wakeup", C_REL,
     "module_platform_driver(mt6899_suspend_driver);",
     "static int f(void) { return device_init_wakeup(0, 1); }\n"
     "module_platform_driver(mt6899_suspend_driver);"),
    ("enable-irq-wake", C_REL,
     "module_platform_driver(mt6899_suspend_driver);",
     "static int f(void) { return enable_irq_wake(1); }\n"
     "module_platform_driver(mt6899_suspend_driver);"),
    ("pm-stay-awake", C_REL,
     "module_platform_driver(mt6899_suspend_driver);",
     "static void f(void) { pm_stay_awake(0); }\n"
     "module_platform_driver(mt6899_suspend_driver);"),
    ("pm-notifier", C_REL,
     "module_platform_driver(mt6899_suspend_driver);",
     "static int f(void) { return register_pm_notifier(0); }\n"
     "module_platform_driver(mt6899_suspend_driver);"),
    ("cpuidle-register-driver", C_REL,
     "module_platform_driver(mt6899_suspend_driver);",
     "static int f(void) { return cpuidle_register_driver(0); }\n"
     "module_platform_driver(mt6899_suspend_driver);"),
    ("autosleep-y", "arch/arm64/configs/rodin_defconfig",
     "# CONFIG_PM_AUTOSLEEP is not set", "CONFIG_PM_AUTOSLEEP=y"),
    ("cpu-pm-y",
     "arch/arm64/configs/rodin-73-power-failclosed.config",
     "# CONFIG_CPU_PM is not set", "CONFIG_CPU_PM=y"),
    ("idle-wakeup-source",
     "arch/arm64/boot/dts/mediatek/mt6899.dtsi",
     '\t\t\t\tstatus = "disabled";',
     '\t\t\t\tstatus = "disabled";\n\t\t\t\twakeup-source;'),
    # codigo12 lane4: Kconfig actuation behind the defconfig
    ("select-autosleep", K_REL, "\tdepends on OF\n",
     "\tdepends on OF\n\tselect PM_AUTOSLEEP\n"),
    ("imply-autosleep", K_REL, "\tdepends on OF\n",
     "\tdepends on OF\n\timply PM_AUTOSLEEP\n"),
    ("select-cpu-pm", K_REL, "\tdepends on OF\n",
     "\tdepends on OF\n\tselect CPU_PM\n"),
    ("imply-cpu-pm", K_REL, "\tdepends on OF\n",
     "\tdepends on OF\n\timply CPU_PM\n"),
    ("def-bool-autosleep", K_REL, "\t  If unsure, say N.\n",
     "\t  If unsure, say N.\n\nconfig PM_AUTOSLEEP\n\tdef_bool y\n"),
    ("def-bool-cpu-pm", K_REL, "\t  If unsure, say N.\n",
     "\t  If unsure, say N.\n\nconfig CPU_PM\n\tdef_bool y\n"),
    ("default-y-cpu-pm", K_REL, "\t  If unsure, say N.\n",
     "\t  If unsure, say N.\n\nconfig CPU_PM\n\tbool\n\tdefault y\n"),
    # codigo12 lane4: unconditional linkage bypasses config gate
    ("obj-y-extra", M_REL,
     "obj-$(CONFIG_MTK_MT6899_SUSPEND_RODIN) += "
     "mt6899-suspend-rodin.o\n",
     "obj-$(CONFIG_MTK_MT6899_SUSPEND_RODIN) += "
     "mt6899-suspend-rodin.o\nobj-y += mt6899-suspend-rodin.o\n"),
    ("obj-m-extra", M_REL,
     "obj-$(CONFIG_MTK_MT6899_SUSPEND_RODIN) += "
     "mt6899-suspend-rodin.o\n",
     "obj-$(CONFIG_MTK_MT6899_SUSPEND_RODIN) += "
     "mt6899-suspend-rodin.o\nobj-m += mt6899-suspend-rodin.o\n"),
    # codigo12 lane4: errno redefined to 0 = refusal succeeds
    ("einval-define-zero", H_REL,
     "#define MT6899_SUSPEND_ENABLED 0\n",
     "#define MT6899_SUSPEND_ENABLED 0\n#define EINVAL 0\n"),
    ("eopnotsupp-define-zero", H_REL,
     "#define MT6899_SUSPEND_ENABLED 0\n",
     "#define MT6899_SUSPEND_ENABLED 0\n#define EOPNOTSUPP 0\n"),
    ("einval-return-zero", H_REL, "-EOPNOTSUPP : -EINVAL",
     "-EOPNOTSUPP : 0"),
    # codigo12 lane4: third config fragment was not scanned
    ("autosleep-outro-fragmento",
     "arch/arm64/configs/rodin-73-power-fonte-unica.config",
     "# CONFIG_PM_AUTOSLEEP is not set", "CONFIG_PM_AUTOSLEEP=y"),
]


class SuspendResumePolicyTest(unittest.TestCase):
    def test_real_tree_passes(self):
        # Gate morto fix: the checker must pass against the
        # real tree (ROOT), not only the synthetic one; wired
        # directly in ci-guardas.yml as well.
        self.assertEqual(run_checker(ROOT), 0,
                         "checker must pass on the real tree")

    def test_clean_tree_passes_and_mutants_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            clean = make_tree(base / "clean")
            self.assertEqual(run_checker(clean), 0,
                             "clean tree must pass (exit 0)")
            for name, rel, old, new in MUTANTS:
                with self.subTest(mutant=name):
                    tree = make_tree(base / name)
                    mutate(tree, rel, old, new)
                    self.assertNotEqual(
                        run_checker(tree), 0,
                        f"mutant {name} not rejected")


if __name__ == "__main__":
    unittest.main()
