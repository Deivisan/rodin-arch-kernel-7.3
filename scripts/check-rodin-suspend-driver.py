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
  * the mediatek,mt6899-suspend node in mt6899.dtsi is missing,
    duplicated, gains a property, or stops being exactly
    status = "disabled" (probe must stay unbindable until the
    flip conditions in the .c);
  * the power/mediatek,mt6899-suspend.yaml binding (compatible
    + status const disabled, required exactly
    [compatible, status], unevaluatedProperties false) or
    its dt-binding-expected.txt entry disappears;
  * the mini-build compile-only wiring (checker call, source
    copy, OBJECTS entry, exact probe symbol, post-Image
    System.map/.ko guard, checkpatch entry) or the overlay
    inject of the Kconfig/Makefile fragments disappears, so
    the .c stops compiling while CI stays green;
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
H_REL = "drivers/misc/mediatek/suspend/mt6899-suspend-gate.h"
K_REL = "drivers/misc/mediatek/suspend/Kconfig.mt6899-suspend"
M_REL = "drivers/misc/mediatek/suspend/Makefile.mt6899-suspend"
DEFCONFIG = "arch/arm64/configs/rodin_defconfig"
FRAGMENT = "arch/arm64/configs/rodin-73-power-failclosed.config"
DTSI = "arch/arm64/boot/dts/mediatek/mt6899.dtsi"
BINDING = ("Documentation/devicetree/bindings/power/"
           "mediatek,mt6899-suspend.yaml")
EXPECTED = "scripts/ci/dt-binding-expected.txt"
MINI_BUILD = "scripts/ci/mini-build.sh"
INJECT = "scripts/ci/inject_mt6899_overlay.py"
RUN_LANE = "scripts/ci/run-lane-tests.sh"
GUARDAS = ".github/workflows/ci-guardas.yml"
WIRING = {
    BINDING: ["const: mediatek,mt6899-suspend",
              "const: disabled",
              "unevaluatedProperties: false"],
    EXPECTED: ["power/mediatek,mt6899-suspend.yaml"],
    MINI_BUILD: [
        'check-rodin-suspend-driver.py" --root "$ROOT"',
        "drivers/misc/mediatek/suspend/mt6899-suspend-rodin.c",
        "drivers/misc/mediatek/suspend/mt6899-suspend-gate.h",
        "\tdrivers/misc/mediatek/suspend/"
        "mt6899-suspend-rodin.o\n",
        "mt6899_suspend_probe$",
        "mt6899-suspend-rodin.ko",
        "# CONFIG_MTK_MT6899_SUSPEND_RODIN is not set"],
    INJECT: ["Kconfig.mt6899-suspend",
             "MTK_MT6899_SUSPEND_RODIN",
             '"obj-y += suspend/" not in'],
    RUN_LANE: ["tests/test_rodin_suspend_driver.py tests/test_rodin_termica_doc_cells.py tests/test_rodin_charger_doc_cells.py"],
    GUARDAS: ["python3 scripts/check-rodin-suspend-resume-policy.py",
              "python3 tests/test_73_real_suspend_resume_policy.py"],
}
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
    h = read(root, overlay, H_REL, errors)
    if c:
        # Refusal logic lives in the pure gate header (lane30);
        # the .c must delegate every entry point to it.
        for fn in ("valid", "begin", "prepare", "enter", "probe"):
            if f"return mt6899_suspend_gate_{fn}(" not in c:
                errors.append(f"{C_REL}: {fn} must delegate to "
                              f"mt6899_suspend_gate_{fn}()")
        if '#include "mt6899-suspend-gate.h"' not in c:
            errors.append(f"{C_REL}: gate header include missing")
    if h:
        if "#define MT6899_SUSPEND_ENABLED 0" not in h:
            errors.append(f"{H_REL}: suspend lock must stay 0")
        if h.count("return -EOPNOTSUPP;") < 2 or \
                "-EOPNOTSUPP : -EINVAL" not in h:
            errors.append(f"{H_REL}: gate must refuse known "
                          "states -EOPNOTSUPP, garbage -EINVAL")
        if not re.search(r"mt6899_suspend_gate_valid\(int state\)"
                         r"\s*\{\s*\(void\)state;\s*return 0;",
                         h):
            errors.append(f"{H_REL}: gate valid must reject "
                          "every state (return 0)")
        for bad in FORBIDDEN_C:
            code = re.sub(r"/\*.*?\*/", "", h, flags=re.S)
            if bad in code:
                errors.append(f"{H_REL}: forbidden actuation "
                              f"call {bad!r}")
    if c:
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
        nodes = re.findall(
            r"suspend\s*\{\s*compatible = "
            r'"mediatek,mt6899-suspend";\s*'
            r'status = "disabled";\s*\};', dtsi)
        # Segundo no okay ao lado do disabled passava: contar o
        # compatible inteiro, nao so o padrao disabled exato.
        if dtsi.count('"mediatek,mt6899-suspend"') != 1:
            errors.append(f"{DTSI}: mediatek,mt6899-suspend "
                          "compatible count != 1 (duplicate/okay "
                          "node evades the disabled pin, HW=0)")
        if len(nodes) != 1:
            errors.append(f"{DTSI}: expected exactly 1 disabled "
                          "mediatek,mt6899-suspend node with no "
                          f"extra property, found {len(nodes)} "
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

    for rel, needles in WIRING.items():
        text = read(root, overlay, rel, errors)
        for needle in needles:
            if needle not in text:
                errors.append(f"{rel}: wiring pin missing: {needle!r}")
        if rel == BINDING and text:
            # required exato: sem status no required, no sem
            # status passaria no dtbs_check apesar do const
            items, inside = [], False
            for ln in text.splitlines():
                if re.match(r"required:\s*$", ln):
                    inside = True; continue
                if inside:
                    m = re.match(r"\s+-\s+(\S+)\s*$", ln)
                    if m: items.append(m.group(1)); continue
                    if ln.strip(): break
            if items != ["compatible", "status"]:
                errors.append(f"{BINDING}: required {items} != "
                              "['compatible', 'status'] (exact)")

    if errors:
        for e in errors:
            print(f"FAIL: {e}")
        return 1
    print("PASS: rodin suspend skeleton fail-closed "
          "(probe -EOPNOTSUPP, configs off, node+binding "
          "disabled, compile-only object wired)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
