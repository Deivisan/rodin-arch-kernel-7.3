#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Pin the rodin MT6899 suspend skeleton fail-closed (NAO-FLASHABLE, HW=0).

Fails (exit 1) if any of these regress:
  * skeleton .c/Kconfig/Makefile fragments missing or probe stops
    refusing with -EOPNOTSUPP, or suspend ops .valid starts
    accepting a state (must return 0 for every state);
  * skeleton registers suspend ops / cpuidle / issues PSCI suspend;
  * Kconfig gains default y/m or selects SUSPEND/PM_SLEEP/CPU_IDLE/
    ARM_PSCI_CPUIDLE/HIBERNATION/PM_USERSPACE_AUTOSLEEP;
  * rodin_defconfig or rodin-73-power-failclosed.config enables or
    drops the explicit not-set pin of SUSPEND/PM_SLEEP/CPU_IDLE/
    ARM_PSCI_CPUIDLE/MTK_MT6899_SUSPEND_RODIN/HIBERNATION/
    PM_USERSPACE_AUTOSLEEP/PM_WAKELOCKS/CPU_IDLE_GOV_MENU/
    CPU_IDLE_GOV_TEO/CPU_IDLE_THERMAL/IDLE_INJECT (suspend- and
    cpuidle-adjacent actuation stays off until a measured port);
  * a mediatek,mt6899-suspend node appears in mt6899.dtsi (probe
    must stay unbindable until the flip conditions in the .c);
  * any idle-state in mt6899.dtsi stops being status = "disabled"
    (in particular a flip to "okay"), or the vendor psci params in
    the DTS and in the skeleton table diverge.

Usage: check-rodin-suspend-driver.py [--root DIR] [--overlay DIR]
Overlay files shadow root files (staging lanes check unmerged files
against a pristine checkout without modifying it).
"""
import argparse
import re
import sys
from pathlib import Path

C_REL = "drivers/misc/mediatek/suspend/mt6899-suspend-rodin.c"
K_REL = "drivers/misc/mediatek/suspend/Kconfig.mt6899-suspend"
M_REL = "drivers/misc/mediatek/suspend/Makefile.mt6899-suspend"
DEFCONFIG = "arch/arm64/configs/rodin_defconfig"
FRAGMENT = "arch/arm64/configs/rodin-73-power-failclosed.config"
DTSI = "arch/arm64/boot/dts/mediatek/mt6899.dtsi"
OFF_SYMBOLS = ["SUSPEND", "PM_SLEEP", "CPU_IDLE", "ARM_PSCI_CPUIDLE",
               "MTK_MT6899_SUSPEND_RODIN", "HIBERNATION",
               "PM_USERSPACE_AUTOSLEEP", "PM_WAKELOCKS",
               "CPU_IDLE_GOV_MENU", "CPU_IDLE_GOV_TEO",
               "CPU_IDLE_THERMAL", "IDLE_INJECT"]
FORBIDDEN_C = ["suspend_set_ops", "cpuidle_register",
               "psci_cpu_suspend", "cpu_suspend(", "arm_cpuidle_init"]
EXPECTED_PARAMS = {
    "cpuoff-l": 0x00010000, "cpuoff-m": 0x00010000, "cpuoff-b": 0x00010000,
    "clusteroff-l": 0x01010001, "clusteroff-m": 0x01010001,
    "clusteroff-b": 0x01010001, "mcusysoff-l": 0x02010007,
    "mcusysoff-m": 0x02010007, "mcusysoff-b": 0x02010007,
    "system-vcore": 0x020100FF, "s2idle": 0x020180FF,
}


def read(root, overlay, rel, errors):
    for base in (overlay, root):
        if base is not None and (base / rel).is_file():
            return (base / rel).read_text(errors="replace")
    errors.append(f"missing file: {rel}")
    return ""


def check_config_off(text, rel, errors, required):
    for sym in OFF_SYMBOLS:
        if re.search(rf"^CONFIG_{sym}=[ym]\b", text, re.M):
            errors.append(f"{rel}: CONFIG_{sym} enabled (must stay off)")
        if sym in required and f"# CONFIG_{sym} is not set" not in text:
            errors.append(f"{rel}: '# CONFIG_{sym} is not set' pin missing")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    ap.add_argument("--overlay", default=None)
    args = ap.parse_args()
    root = Path(args.root)
    overlay = Path(args.overlay) if args.overlay else None
    errors = []

    c = read(root, overlay, C_REL, errors)
    if c:
        if c.count("return -EOPNOTSUPP;") < 2:
            errors.append(f"{C_REL}: probe AND enter must refuse -EOPNOTSUPP")
        if not re.search(r"mt6899_suspend_valid\(suspend_state_t state\)\s*"
                         r"\{\s*return 0;\s*\}", c):
            errors.append(f"{C_REL}: .valid must reject every state "
                          "(return 0)")
        if 'compatible = "mediatek,mt6899-suspend"' not in c:
            errors.append(f"{C_REL}: of_match compatible missing")
        for bad in FORBIDDEN_C:
            # comments may name the forbidden calls; code may not
            code = re.sub(r"/\*.*?\*/", "", c, flags=re.S)
            code = re.sub(r"//[^\n]*", "", code)
            if bad in code:
                errors.append(f"{C_REL}: forbidden actuation call {bad!r}")
        table = {name: int(val, 16) for name, val in re.findall(
            r'\{\s*"([a-z0-9-]+)",\s*(0x[0-9a-fA-F]+)\s*\}', c)}
        if table != EXPECTED_PARAMS:
            errors.append(f"{C_REL}: idle param table {table} != expected")

    k = read(root, overlay, K_REL, errors)
    if k:
        if "config MTK_MT6899_SUSPEND_RODIN" not in k:
            errors.append(f"{K_REL}: symbol missing")
        if re.search(r"^\s*default\s+[ym]\b", k, re.M):
            errors.append(f"{K_REL}: default y/m forbidden (default n)")
        if re.search(r"^\s*select\s+(SUSPEND|PM_SLEEP|CPU_IDLE|"
                     r"ARM_PSCI_CPUIDLE|HIBERNATION|"
                     r"PM_USERSPACE_AUTOSLEEP)\b", k, re.M):
            errors.append(f"{K_REL}: select of suspend/cpuidle forbidden")

    m = read(root, overlay, M_REL, errors)
    if m and "obj-$(CONFIG_MTK_MT6899_SUSPEND_RODIN) += mt6899-suspend-rodin.o" not in m:
        errors.append(f"{M_REL}: obj- line missing")

    check_config_off(read(root, overlay, DEFCONFIG, errors), DEFCONFIG,
                     errors, required=set(OFF_SYMBOLS))
    check_config_off(read(root, overlay, FRAGMENT, errors), FRAGMENT,
                     errors, required=set(OFF_SYMBOLS))

    dtsi = read(root, overlay, DTSI, errors)
    if dtsi:
        if '"mediatek,mt6899-suspend"' in dtsi:
            errors.append(f"{DTSI}: mediatek,mt6899-suspend node present "
                          "(probe must stay unbindable, HW=0)")
        block = re.search(r"idle-states\s*\{(.*?)\n\t\t\};", dtsi, re.S)
        if not block:
            errors.append(f"{DTSI}: idle-states block not found")
        else:
            body = block.group(1)
            if '"okay"' in body:
                errors.append(f"{DTSI}: idle-state flipped to status okay")
            states = re.findall(
                r"(\w+):\s*([a-z0-9-]+)\s*\{(.*?)\};", body, re.S)
            seen = {}
            for _label, name, inner in states:
                if 'status = "disabled"' not in inner:
                    errors.append(f"{DTSI}: idle-state {name} not disabled")
                pm = re.search(r"arm,psci-suspend-param = <(0x[0-9a-fA-F]+)>",
                               inner)
                if not pm:
                    errors.append(f"{DTSI}: idle-state {name} param missing")
                else:
                    seen[name] = int(pm.group(1), 16)
            if seen != EXPECTED_PARAMS:
                errors.append(f"{DTSI}: idle params {seen} != expected")

    if errors:
        for e in errors:
            print(f"FAIL: {e}")
        return 1
    print("PASS: rodin suspend skeleton fail-closed "
          "(probe -EOPNOTSUPP, configs off, idle-states disabled)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
