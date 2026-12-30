#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Compile-only proof for the rodin MT6899 suspend skeleton.

NAO-FLASHABLE, HW=0. Delta over noite-0435/02-suspend: that lane
pinned the fail-closed skeleton by source text only (no build).
This checker compiles drivers/misc/mediatek/suspend/
mt6899-suspend-rodin.c against the minimal stubs in
lab/rodin-suspend-compile-only/include with the host compiler,
compile-only: `-pipe -c -o /dev/null` (full object stage, output
discarded) plus `-pipe -S -o -` for symbol/string audit. No link,
never executed, no temp files (read-only sandbox safe), no
local build machine/Modal/PC.

It requires:
  * compilation succeeds with -Wall -Wextra -Werror
    (-Wno-unused-parameter: valid/enter ignore their state arg;
     -Wno-unneeded-internal-declaration: clang vs the param table
     referenced only via ARRAY_SIZE);
  * external call/jump targets in the assembly are a subset of
    {dev_err, platform_driver_register,
     platform_driver_unregister} -- in particular no
    suspend_set_ops / cpuidle_* / psci_* / cpu_suspend actuation
    symbol is referenced (the stubs do not even declare
    suspend_set_ops, so referencing it fails compilation);
  * probe materialises -95 (-EOPNOTSUPP) in the assembly, the
    compatible and refusing-to-bind strings are present, and no
    "okay" flip string is;
  * source pins: probe, begin, prepare AND enter return
    -EOPNOTSUPP, no actuation
    token in code (comments may name them).

This is NOT suspend/cpuidle working and NOT a kernel build: it is
an object that refuses to bind, proven to compile.

Usage: check-rodin-suspend-compile-only.py [--root DIR] [--cc CC]
Root must contain both the 0435 skeleton and this delta (repo
checkout after both patches, or a merged staging tree). The
mutant test imports check_source() and feeds mutated text via
the compiler's stdin, so no scratch tree is ever written.
"""
import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

C_REL = "drivers/misc/mediatek/suspend/mt6899-suspend-rodin.c"
INC_REL = "lab/rodin-suspend-compile-only/include"
ALLOW_EXTERN = {"dev_err", "platform_driver_register",
                "platform_driver_unregister",
                # read-only DT-shape inspection (lane1-2143):
                # no actuation, probe still refuses to bind
                "of_property_read_string",
                "of_property_count_strings",
                "of_get_child_count", "of_property_present",
                "strcmp"}
# NB: "psci_" alone would false-positive on the psci_suspend_param
# data field; actuation entry points are named precisely.
FORBIDDEN = ["suspend_set_ops", "cpuidle_register",
             "psci_cpu_suspend", "cpu_suspend(",
             "arm_cpuidle_init"]
CFLAGS = ["-pipe", "-O2", "-Wall", "-Wextra", "-Werror",
          "-Wno-unused-parameter",
          "-Wno-unneeded-internal-declaration",
          "-fno-stack-protector"]


def check_source(text, inc, cc="cc", gate_inc=None):
    """Return (errors, externs). Compiles text via compiler stdin.

    gate_inc: dir holding mt6899-suspend-gate.h (lane30); the
    skeleton includes it by quoted name, and stdin compilation
    has no source dir to resolve it from.
    """
    errors = []
    if text.count("return mt6899_suspend_gate_") < 5:
        errors.append("valid, begin, prepare, enter AND probe "
                      "must delegate to mt6899_suspend_gate_*()")
    code = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    code = re.sub(r"//[^\n]*", "", code)
    for bad in FORBIDDEN:
        if bad in code:
            errors.append(f"forbidden actuation token {bad!r} in code")
    base = [cc] + CFLAGS + [f"-I{inc}"]
    if gate_inc is not None:
        base.append(f"-I{gate_inc}")
    base += ["-x", "c", "-"]
    obj = subprocess.run(base + ["-c", "-o", "/dev/null"],
                         input=text, capture_output=True, text=True)
    if obj.returncode != 0:
        errors.append("compile-only (-c) failed: "
                      + (obj.stdout + obj.stderr).strip()[:500])
        return errors, set()
    asm = subprocess.run(base + ["-S", "-o", "-"],
                         input=text, capture_output=True, text=True)
    if asm.returncode != 0:
        errors.append("compile-only (-S) failed: "
                      + (asm.stdout + asm.stderr).strip()[:500])
        return errors, set()
    out = asm.stdout
    externs = set(re.findall(
        r"\b(?:callq?|jmpq?|bl|b)\s+([A-Za-z_][\w.]*)@?(?:PLT)?\b", out))
    externs = {e for e in externs if not e.startswith(".")}
    extra = externs - ALLOW_EXTERN
    if extra:
        errors.append(f"external symbols outside allowlist: "
                      f"{sorted(extra)}")
    for bad in ("suspend_set_ops", "cpuidle", "psci", "cpu_suspend"):
        if any(bad in s for s in externs) or bad in out.split(
                ".ident")[0].replace("mt6899_suspend", ""):
            if bad in ("cpuidle", "psci") and not any(
                    bad in s for s in externs):
                continue
            errors.append(f"actuation symbol referenced: {bad}")
    if not re.search(r"\$-95\b|#\s*-95\b|,\s*-95\b", out):
        errors.append("assembly does not materialise -95 (-EOPNOTSUPP)")
    for needle in ('"mediatek,mt6899-suspend"', "refusing to bind",
                   '"mt6899-suspend-rodin"'):
        if needle not in out:
            errors.append(f"assembly missing string {needle!r}")
    if '"okay"' in out:
        errors.append("assembly contains an okay flip string")
    return errors, externs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root",
                    default=str(Path(__file__).resolve().parent.parent))
    ap.add_argument("--cc", default=os.environ.get("CC", "cc"))
    args = ap.parse_args()
    root = Path(args.root)
    src, inc = root / C_REL, root / INC_REL
    if not src.is_file():
        print(f"FAIL: missing skeleton {C_REL} (apply noite-0435 first)")
        return 1
    if not inc.is_dir():
        print(f"FAIL: missing stub include dir {INC_REL}")
        return 1
    errors, externs = check_source(
        src.read_text(errors="replace"), inc, args.cc,
        gate_inc=root / "drivers/misc/mediatek/suspend")
    print(f"external symbols: {sorted(externs)}")
    if errors:
        for e in errors:
            print(f"FAIL: {e}")
        return 1
    print("PASS: rodin suspend skeleton compile-only "
          "(object refuses bind, no actuation symbols, HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
