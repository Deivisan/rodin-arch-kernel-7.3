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
  * the ops assignments are not exactly the four gate-delegating
    callbacks, in order, with no duplicates -- pinning only the
    field-name set and the begin/prepare bodies let a mutant
    repoint .valid/.begin/.prepare/.enter at permissive stubs
    (valid=true, begin/prepare/enter=0) while the real
    delegating functions sat dead and unused (vigia-1853
    lane10 / vigia-1903 lane3); .valid/.enter delegation is
    pinned too, and #define/#undef of any pinned callback or
    gate name is banned so the pinned text cannot be macro-
    redirected to a stub;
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

Codigo12 lane4 (gate morto: this checker only ran inside the
synthetic-tree test, never against the real tree in CI, so a
real-tree drift in config/DTSI/Kconfig/Makefile was invisible):
wired directly into ci-guardas.yml and pinned against the real
tree by test_real_tree_passes.  New fail-closed pins, each with
a mutant that passed the previous checker:
  * any overlay Kconfig* (lab/ excluded) select/imply of
    PM_AUTOSLEEP/CPU_PM, or a config PM_AUTOSLEEP/CPU_PM block
    carrying def_bool/default (enables autosleep/cpu-pm behind
    the defconfig's back);
  * CONFIG_PM_AUTOSLEEP/CPU_PM=[ym] in ANY file under
    arch/arm64/configs/, not only the two named fragments;
  * the suspend Makefile fragment gaining an extra obj-y/obj-m
    (or any non-comment line beyond the single
    obj-$(CONFIG_MTK_MT6899_SUSPEND_RODIN) line): unconditional
    linkage bypasses the config gate;
  * #define/#undef of EINVAL/EOPNOTSUPP in gate header or .c
    (EINVAL=0 keeps the "-EOPNOTSUPP : -EINVAL" text while
    making garbage states succeed), and the begin/enter
    ternary pin counted twice (flipping only .begin to 0
    passed the old substring check via .enter).

Usage: check-rodin-suspend-resume-policy.py [--root DIR]
"""
import argparse
import re
import sys
from pathlib import Path

C_REL = "drivers/misc/mediatek/suspend/mt6899-suspend-rodin.c"
H_REL = "drivers/misc/mediatek/suspend/mt6899-suspend-gate.h"
K_REL = "drivers/misc/mediatek/suspend/Kconfig.mt6899-suspend"
M_REL = "drivers/misc/mediatek/suspend/Makefile.mt6899-suspend"
DTSI = "arch/arm64/boot/dts/mediatek/mt6899.dtsi"
CONFIGS = ["arch/arm64/configs/rodin_defconfig",
           "arch/arm64/configs/rodin-73-power-failclosed.config"]
CONFIG_DIR = "arch/arm64/configs"
MAKEFILE_PIN = ("obj-$(CONFIG_MTK_MT6899_SUSPEND_RODIN) += "
                "mt6899-suspend-rodin.o")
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
        if len(re.findall(r"#\s*define\s+MT6899_SUSPEND_ENABLED\b",
                          hcode)) != 1:
            errors.append(f"{H_REL}: suspend lock defined "
                          "exactly once (redefine flips it)")
        # begin AND enter: a single surviving substring let a
        # mutant flip only .begin's garbage arm to 0 (success).
        if hcode.count("-EOPNOTSUPP : -EINVAL") < 2:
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
        # EINVAL=0 / EOPNOTSUPP=0 keep every pinned string while
        # turning refusal into success; errno values are not
        # ours to redefine.
        if re.search(r"^\s*#\s*(?:define|undef)\s+"
                     r"(?:EINVAL|EOPNOTSUPP)\b", hcode, re.M):
            errors.append(f"{H_REL}: EINVAL/EOPNOTSUPP must not "
                          "be redefined (refusal must not "
                          "become 0)")
        if re.search(r"^\s*#\s*(?:define|undef)\s+"
                     r"mt6899_suspend_(?:gate_)?"
                     r"(?:valid|begin|prepare|enter)\b",
                     hcode, re.M):
            errors.append(f"{H_REL}: pinned suspend callback/"
                          "gate names must not be macro-"
                          "redefined (refusal must not be "
                          "redirected to a stub)")
    if c:
        code = strip_comments(c)
        # All four callbacks, not just begin/prepare: an
        # unpinned .valid/.enter body could accept/enter while
        # the pinned pair kept refusing on paper.
        for fn, sig in [("mt6899_suspend_valid",
                         r"mt6899_suspend_valid\(suspend_state_t state\)"),
                        ("mt6899_suspend_begin",
                         r"mt6899_suspend_begin\(suspend_state_t state\)"),
                        ("mt6899_suspend_prepare",
                         r"mt6899_suspend_prepare\(void\)"),
                        ("mt6899_suspend_enter",
                         r"mt6899_suspend_enter\(suspend_state_t state\)")]:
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
            # Exact (field, callback) sequence: the field-name
            # set alone let .valid/.begin/.prepare/.enter be
            # repointed at permissive stubs (or duplicated, the
            # later assignment winning in C) while the real
            # gate-delegating functions sat dead.
            assigns = re.findall(r"\.(\w+)\s*=\s*(\w+)\s*,",
                                 ops.group(1))
            want = [("valid", "mt6899_suspend_valid"),
                    ("begin", "mt6899_suspend_begin"),
                    ("prepare", "mt6899_suspend_prepare"),
                    ("enter", "mt6899_suspend_enter")]
            if assigns != want:
                errors.append(
                    f"{C_REL}: ops assignments {assigns} != "
                    f"{want} (callbacks must be the gate-"
                    "delegating functions, exactly once each; "
                    "repointing at a stub leaves the refusal "
                    "gates dead, HW=0)")
        # A macro with a pinned name would keep every pinned
        # string while expanding the ops table / delegation
        # to a permissive stub.
        if re.search(r"^\s*#\s*(?:define|undef)\s+"
                     r"mt6899_suspend_(?:gate_)?"
                     r"(?:valid|begin|prepare|enter)\b",
                     code, re.M):
            errors.append(f"{C_REL}: pinned suspend callback/"
                          "gate names must not be macro-"
                          "redefined (refusal must not be "
                          "redirected to a stub)")
        for bad in FORBIDDEN_C:
            if bad in code:
                errors.append(f"{C_REL}: forbidden wakeup/resume "
                              f"actuation {bad!r}")
        if re.search(r"^\s*#\s*(?:define|undef)\s+"
                     r"(?:EINVAL|EOPNOTSUPP)\b", code, re.M):
            errors.append(f"{C_REL}: EINVAL/EOPNOTSUPP must not "
                          "be redefined (refusal must not "
                          "become 0)")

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

    # Codigo12 lane4 rebase @5317155: keep the stronger
    # is-not-set pin above, add scans it cannot see: any
    # fragment under arch/arm64/configs/, overlay Kconfig
    # select/imply/def_bool/default, suspend Makefile body.
    cfg_dir = root / CONFIG_DIR
    cfg_files = sorted(q for q in cfg_dir.iterdir()
                       if q.is_file()) if cfg_dir.is_dir() else []
    if not cfg_files:
        errors.append(f"{CONFIG_DIR}: no config fragments found")
    for q in cfg_files:
        text = q.read_text(errors="replace")
        for sym in OFF_SYMBOLS:
            if re.search(rf"^CONFIG_{sym}=[ym]\b", text, re.M):
                errors.append(f"{CONFIG_DIR}/{q.name}: "
                              f"CONFIG_{sym} enabled "
                              "(must stay off, HW=0)")
    kfiles = [q for q in sorted(root.rglob("Kconfig*"))
              if q.is_file()
              and not {"lab", ".git"} & set(q.relative_to(root).parts)]
    if not kfiles:
        errors.append("no overlay Kconfig* found (checker not "
                      "running against a real tree)")
    if not (root / K_REL).is_file():
        errors.append(f"missing file: {K_REL}")
    for q in kfiles:
        rel = q.relative_to(root).as_posix()
        lines = [ln for ln in
                 q.read_text(errors="replace").splitlines()
                 if not ln.lstrip().startswith("#")]
        blk = None
        for ln in lines:
            m = re.match(r"(?:menu)?config\s+(\w+)\s*$", ln)
            if m:
                blk = m.group(1)
            m = re.match(r"\s*(select|imply)\s+"
                         r"(PM_AUTOSLEEP|CPU_PM)\b", ln)
            if m:
                errors.append(f"{rel}: {m.group(1)} "
                              f"{m.group(2)} enables autosleep/"
                              "cpu-pm behind the defconfig "
                              "(must stay off, HW=0)")
            if blk in OFF_SYMBOLS and re.match(
                    r"\s*(def_bool|default)\b", ln):
                errors.append(f"{rel}: config {blk} carries "
                              f"{ln.strip()!r} (redefining it "
                              "in the overlay enables it; must "
                              "stay off, HW=0)")
    mtext = read(M_REL)
    if mtext:
        body = [ln.strip() for ln in mtext.splitlines()
                if ln.strip() and not ln.lstrip().startswith("#")]
        if body != [MAKEFILE_PIN]:
            errors.append(f"{M_REL}: body {body} != "
                          f"[{MAKEFILE_PIN!r}] (extra obj-y/"
                          "obj-m links suspend unconditionally)")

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
