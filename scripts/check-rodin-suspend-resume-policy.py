#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Pin rodin MT6899 resume/wakeup policy fail-closed (HW=0).

Delta over check-rodin-suspend-driver.py (which pins probe/enter
refusal, configs off, idle-states disabled) and over the
lanes-2105 suspend binding+build package (binding, disabled DTS
node, compile-only object): neither pinned the resume side.  A
mutant adding a .wake callback plus wakeup_source_register() /
device_init_wakeup() / enable_irq_wake() / pm_stay_awake() /
register_pm_notifier() to the skeleton passed the old checker.

This checker fails (exit 1) if:
  * the ops struct field set is not exactly
    {valid, begin, prepare, enter} -- in particular any resume
    callback (.wake/.finish/.end/.recover/.prepare_late/
    .suspend_again) appears, faking a resume path that has
    never been measured;
  * .begin or .prepare stops refusing with -EOPNOTSUPP (the
    earliest gates must abort before devices are suspended,
    even if .valid were ever flipped by a stray edit);
  * wakeup-source / wakelock / pm-notifier / syscore / cpuidle
    registration actuation appears in skeleton code (comments
    may name them): no EINT/RTC/modem wakeup routing is proven,
    so nothing may arm a wakeup for a suspend that must not
    happen;
  * rodin_defconfig or the power-failclosed fragment enables
    PM_AUTOSLEEP/CPU_PM, or drops the explicit not-set pin of
    either symbol (autosleep/wakelock-adjacent actuation the
    old pin list did not name; PM_WAKELOCKS itself stays
    pinned by check-rodin-suspend-driver.py).  Absence is a
    FAIL, not a pass: the real configs carried no such pin
    while the synthetic mutant test wrote one into its tree,
    and this checker was never run on the real root in CI,
    so the missing pin was invisible (vigia-0348 lane4);
  * the idle-states block in mt6899.dtsi gains a wakeup-source
    property (a state that cannot be entered must not claim a
    wakeup route).

Usage: check-rodin-suspend-resume-policy.py [--root DIR]
"""
import argparse
import re
import sys
from pathlib import Path

C_REL = "drivers/misc/mediatek/suspend/mt6899-suspend-rodin.c"
H_REL = "drivers/misc/mediatek/suspend/mt6899-suspend-gate.h"
DTSI = "arch/arm64/boot/dts/mediatek/mt6899.dtsi"
CONFIGS = ["arch/arm64/configs/rodin_defconfig",
           "arch/arm64/configs/rodin-73-power-failclosed.config"]
OPS_FIELDS = {"valid", "begin", "prepare", "enter"}
RESUME_FIELDS = {"wake", "finish", "end", "recover",
                 "prepare_late", "suspend_again"}
FORBIDDEN_C = [
    # wakeup sources / wakelocks: nothing may arm a wakeup
    "wakeup_source_register", "wakeup_source_create",
    "wakeup_source_add", "device_init_wakeup",
    "device_set_wakeup_enable", "device_set_wakeup_capable",
    "dev_pm_set_wake_irq", "enable_irq_wake", "disable_irq_wake",
    "irq_set_irq_wake", "pm_wakeup_event", "pm_stay_awake",
    "pm_relax", "pm_system_wakeup", "wake_lock",
    # resume hooks outside platform_suspend_ops
    "register_pm_notifier", "cpu_pm_register_notifier",
    "register_syscore_ops",
    # cpuidle registration variants the old list did not name
    "cpuidle_register_driver", "cpuidle_register_device",
]
OFF_SYMBOLS = ["PM_AUTOSLEEP", "CPU_PM"]


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root",
                    default=str(Path(__file__).resolve().parent.parent))
    args = ap.parse_args()
    root = Path(args.root)
    errors = []

    def read(rel):
        p = root / rel
        if not p.is_file():
            errors.append(f"missing file: {rel}")
            return ""
        return p.read_text(errors="replace")

    c = read(C_REL)
    h = read(H_REL)
    if h:
        hcode = strip_comments(h)
        # Earliest gates live in the pure header (lane30): begin
        # refuses known states -EOPNOTSUPP / garbage -EINVAL,
        # prepare refuses -EOPNOTSUPP, lock stays 0.
        if "#define MT6899_SUSPEND_ENABLED 0" not in hcode:
            errors.append(f"{H_REL}: suspend lock must stay 0")
        if "-EOPNOTSUPP : -EINVAL" not in hcode:
            errors.append(f"{H_REL}: gate begin/enter must "
                          "refuse -EOPNOTSUPP/-EINVAL")
        if not re.search(r"mt6899_suspend_gate_prepare\(void\)"
                         r"\s*\{\s*return -EOPNOTSUPP;\s*\}",
                         hcode):
            errors.append(f"{H_REL}: gate prepare must refuse "
                          "-EOPNOTSUPP at the earliest gate")
        for bad in FORBIDDEN_C:
            if bad in hcode:
                errors.append(f"{H_REL}: forbidden wakeup/resume "
                              f"actuation {bad!r}")
    if c:
        code = strip_comments(c)
        for fn, sig in [("mt6899_suspend_begin",
                         r"mt6899_suspend_begin\(suspend_state_t state\)"),
                        ("mt6899_suspend_prepare",
                         r"mt6899_suspend_prepare\(void\)")]:
            gate = fn.replace("mt6899_suspend_",
                              "mt6899_suspend_gate_")
            if not re.search(sig + r"\s*\{\s*return " + gate +
                             r"\([^)]*\);\s*\}", code):
                errors.append(f"{C_REL}: {fn} must delegate to "
                              f"{gate}() at the earliest gate")
        ops = re.search(r"mt6899_suspend_ops[^=]*=\s*\{(.*?)\};",
                        code, re.S)
        if not ops:
            errors.append(f"{C_REL}: mt6899_suspend_ops not found")
        else:
            fields = set(re.findall(r"\.(\w+)\s*=", ops.group(1)))
            if fields != OPS_FIELDS:
                errors.append(
                    f"{C_REL}: ops fields {sorted(fields)} != "
                    f"{sorted(OPS_FIELDS)} (resume callbacks "
                    f"{sorted(fields & RESUME_FIELDS)} fake an "
                    "unmeasured resume path)")
        for bad in FORBIDDEN_C:
            if bad in code:
                errors.append(f"{C_REL}: forbidden wakeup/resume "
                              f"actuation {bad!r}")

    for rel in CONFIGS:
        text = read(rel)
        for sym in OFF_SYMBOLS:
            if re.search(rf"^CONFIG_{sym}=", text, re.M):
                errors.append(f"{rel}: CONFIG_{sym} enabled "
                              "(must stay off, HW=0)")
            if not re.search(rf"^# CONFIG_{sym} is not set$",
                             text, re.M):
                errors.append(f"{rel}: '# CONFIG_{sym} is not "
                              "set' pin missing (absence is not "
                              "off, HW=0)")

    dtsi = read(DTSI)
    if dtsi:
        block = re.search(r"idle-states\s*\{(.*?)\n\t\t\};",
                          dtsi, re.S)
        if not block:
            errors.append(f"{DTSI}: idle-states block not found")
        elif "wakeup-source" in block.group(1):
            errors.append(f"{DTSI}: idle-state claims a "
                          "wakeup-source (no wakeup routing "
                          "is proven, HW=0)")

    if errors:
        for e in errors:
            print(f"FAIL: {e}")
        return 1
    print("PASS: rodin suspend resume/wakeup policy fail-closed "
          "(begin/prepare refuse, no resume callback, "
          "no wakeup source armed)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
