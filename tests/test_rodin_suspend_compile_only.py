#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Mutants for check-rodin-suspend-compile-only.py (HW=0).

Clean skeleton (noite-0435) + this delta's stubs must pass; every
mutant must be rejected by check_source(). Mutants are fed to the
compiler via stdin in memory -- no scratch tree is written, so
this runs in a read-only sandbox.

  probe-binds      probe returns 0 instead of -EOPNOTSUPP
  enter-binds      enter returns 0 instead of -EOPNOTSUPP
  ops-registered   suspend_set_ops() called (undeclared in stubs)
  cpuidle-reg      cpuidle_register_driver referenced
  psci-call        psci_cpu_suspend() called from enter
  compatible-drift compatible renamed away from mediatek,mt6899-*
  syntax-break     skeleton no longer compiles
  extra-undef      declared helper called from probe (allowlist)

Env: RODIN_SUSPEND_ROOT = tree with skeleton+delta (default: repo
root relative to this file); RODIN_SUSPEND_SRC = skeleton path
override (staging: point at noite-0435 files/ skeleton while the
delta stubs/checker live in this tree); CC = compiler.
"""
import importlib.util
import os
import sys
from pathlib import Path

ROOT = Path(os.environ.get(
    "RODIN_SUSPEND_ROOT",
    Path(__file__).resolve().parent.parent))
SRC = Path(os.environ.get(
    "RODIN_SUSPEND_SRC",
    ROOT / "drivers/misc/mediatek/suspend/mt6899-suspend-rodin.c"))
INC = ROOT / "lab/rodin-suspend-compile-only/include"
CC = os.environ.get("CC", "cc")

spec = importlib.util.spec_from_file_location(
    "check_compile_only",
    ROOT / "scripts/check-rodin-suspend-compile-only.py")
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)

MUTANTS = {
    "probe-binds": lambda t: t.replace(
        "\t\tARRAY_SIZE(mt6899_idle_params), shape);\n"
        "\treturn mt6899_suspend_gate_probe(shape);",
        "\t\tARRAY_SIZE(mt6899_idle_params));\n\treturn 0;"),
    "enter-binds": lambda t: t.replace(
        "mt6899_suspend_enter(suspend_state_t state)\n{\n"
        "\treturn mt6899_suspend_gate_enter(state);",
        "mt6899_suspend_enter(suspend_state_t state)\n{\n\treturn 0;"),
    "ops-registered": lambda t: t.replace(
        "\treturn mt6899_suspend_gate_probe(shape);\n}\n\n"
        "static const struct of_device_id",
        "\tsuspend_set_ops(&mt6899_suspend_ops);\n"
        "\treturn mt6899_suspend_gate_probe(shape);\n}\n\n"
        "static const struct of_device_id"),
    "cpuidle-reg": lambda t: t.replace(
        "module_platform_driver(mt6899_suspend_driver);",
        "extern int cpuidle_register_driver(void *);\n"
        "int (*const cpuidle_hook)(void *) = cpuidle_register_driver;\n"
        "module_platform_driver(mt6899_suspend_driver);"),
    "psci-call": lambda t: t.replace(
        "\treturn mt6899_suspend_gate_enter(state);\n}\n\n"
        "static const struct platform_suspend_ops",
        "\treturn psci_cpu_suspend(0x020180ff);\n}\n\n"
        "static const struct platform_suspend_ops"),
    "compatible-drift": lambda t: t.replace(
        '"mediatek,mt6899-suspend"', '"mediatek,mt6899-suspend-x"'),
    "syntax-break": lambda t: t + "\nthis is not C;\n",
    "extra-undef": lambda t: t.replace(
        "\treturn mt6899_suspend_gate_probe(shape);\n}\n\n"
        "static const struct of_device_id",
        "\t(void)rodin_helper();\n"
        "\treturn mt6899_suspend_gate_probe(shape);\n}\n\n"
        "static const struct of_device_id").replace(
        "static int mt6899_suspend_probe",
        "extern int rodin_helper(void);\n"
        "static int mt6899_suspend_probe"),
}


def main():
    if not SRC.is_file():
        print(f"FAIL: skeleton missing at {SRC} "
              "(apply noite-0435/02-suspend first)")
        return 1
    if not INC.is_dir():
        print(f"FAIL: stub include dir missing at {INC}")
        return 1
    orig = SRC.read_text()
    gate_inc = ROOT / "drivers/misc/mediatek/suspend"
    errors, externs = checker.check_source(orig, INC, CC,
                                           gate_inc=gate_inc)
    print(f"clean: errors={errors} externs={sorted(externs)}")
    if errors:
        return 1
    for name, fn in MUTANTS.items():
        mutated = fn(orig)
        if mutated == orig:
            print(f"FAIL: mutant {name} did not change the source")
            return 1
        errors, _ = checker.check_source(mutated, INC, CC,
                                         gate_inc=gate_inc)
        print(f"mutant {name}: rejected={bool(errors)} "
              f"({errors[0][:90] if errors else 'ACCEPTED'})")
        if not errors:
            print(f"FAIL: mutant {name} accepted")
            return 1
    print("PASS: clean skeleton accepted, all mutants rejected")
    return 0


if __name__ == "__main__":
    sys.exit(main())
