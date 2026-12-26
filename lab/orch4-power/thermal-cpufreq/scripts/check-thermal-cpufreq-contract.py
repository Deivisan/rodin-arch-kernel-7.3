#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Fail-closed thermal-throttling/cpufreq contract checker, rodin MT6899 7.3.

NAO-FLASHABLE, HW=0. Proves source consistency only; no hardware claim.

Contract (until HW proof + explicit Deivison OK):
  * ZERO invented CPU OPP table anywhere in mediatek DTS/DTSI code
    (operating-points*, opp-hz, opp-microvolt, opp-table-* node).
  * ZERO cooling linkage: no cooling-maps, no #cooling-cells, no
    cooling-device reference, no cpufreq/devfreq cooling registration
    in the cpufreq-hw driver. Passive trips stay inert.
  * cpufreq-hw/cpuhvfs/fdvfs/syscon nodes + LVTS sensor: disabled.
  * No performance-domains on CPU nodes while provider is disabled.
  * Thermal zones: exactly the 29 vendor LVTS zones (ch 0..28),
    trip 119000 mC / hysteresis 2000 mC, polling 0, soc-max the
    only critical trip, the other 28 passive. Any drift = FAIL.
  * Config fragment: CPUFREQ_DT/ARM_MEDIATEK_CPUFREQ off,
    ARM_MEDIATEK_CPUFREQ_HW=m. With --strict-defconfig the full
    rodin_defconfig must obey the same rule (currently FAILS by
    design: it still enables CPUFREQ_DT/CPU_THERMAL -- see STAGING.md).

Missing file / unparsable input / unknown arg => FAIL (exit 1).
Usage: check-thermal-cpufreq-contract.py <orch4-power-root> [--strict-defconfig]
"""
import pathlib
import re
import sys

ZONES = ["soc-max", "cpu-little-core0", "cpu-little-core1",
         "cpu-little-core2", "cpu-little-core3", "cpu-medium-core4-0",
         "cpu-medium-core4-1", "cpu-medium-core5-0", "cpu-medium-core5-1",
         "cpu-medium-core6-0", "cpu-medium-core6-1", "cpu-big-core7-0",
         "cpu-big-core7-1", "cpu-dsu0", "cpu-dsu1", "cpu-dsu2",
         "cpu-dsu3", "soc-top0", "soc-top1", "soc-top2", "soc-top3",
         "soc-bot0", "soc-bot1", "soc-bot2", "soc-bot3", "apu-a0",
         "gpu0", "gpu1", "gpu2"]
OPP_FRAG = "arch/arm64/boot/dts/mediatek/mt6899-opp-cpufreq.dtsi"
SOC_DTSI = "arch/arm64/boot/dts/mediatek/mt6899.dtsi"
CFG_FRAG = "arch/arm64/configs/rodin-73-opp-cpufreq.config"
DEFCONFIG = "arch/arm64/configs/rodin_defconfig"
DRIVER = "drivers/cpufreq/mediatek-cpufreq-hw.c"
FORBIDDEN_CODE = [
    (r"operating-points(-v2)?\s*=", "operating-points table"),
    (r"\bopp-hz\s*=", "opp-hz"),
    (r"\bopp-microvolt\s*=", "opp-microvolt"),
    (r"\bopp-table-[\w-]+\s*[:{]", "opp-table node"),
    (r"\bcooling-maps\s*\{", "cooling-maps"),
    (r"#cooling-cells\s*=", "#cooling-cells"),
    (r"\bcooling-device\s*=", "cooling-device"),
    (r"\bperformance-domains\s*=", "performance-domains"),
]
fails = []


def fail(msg):
    fails.append(msg)


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def read(root, rel):
    p = root / rel
    if not p.is_file():
        fail(f"missing required file: {rel}")
        return None
    return p.read_text(errors="strict")


def check_forbidden(rel, code):
    for pat, name in FORBIDDEN_CODE:
        if re.search(pat, code):
            fail(f"{rel}: forbidden {name} present (invented OPP/cooling?)")


def check_opp_fragment(code):
    if '"okay"' in code:
        fail(f"{OPP_FRAG}: status okay present, must stay disabled")
    n_status = len(re.findall(r'status\s*=', code))
    n_disabled = len(re.findall(r'status\s*=\s*"disabled"\s*;', code))
    if n_status != 7 or n_disabled != 7:
        fail(f"{OPP_FRAG}: want 7/7 disabled nodes, got "
             f"{n_disabled}/{n_status}")
    for compat in ("mediatek,mt6899-cpufreq-hw", "mediatek,cpufreq-hybrid",
                   "mediatek,fdvfs"):
        if compat not in code:
            fail(f"{OPP_FRAG}: compatible {compat} missing")


def check_soc(code):
    # LVTS sensor present exactly once in code, disabled in its block.
    m = re.search(r"lvts:\s*thermal-sensor@10315000\s*\{(.*?)\n\t\t\};",
                  code, re.S)
    if not m:
        fail(f"{SOC_DTSI}: lvts thermal-sensor@10315000 block not found")
    elif (len(re.findall(r"status\s*=", m.group(1))) != 1
          or 'status = "disabled";' not in m.group(1)):
        fail(f"{SOC_DTSI}: lvts not solely disabled "
             f"(no driver/calibration proof)")
    if code.count("mediatek,mt6899-lvts") != 1:
        fail(f"{SOC_DTSI}: mediatek,mt6899-lvts count != 1")
    # Thermal zones: exact names/order/channels/trips.
    zi = code.find("\tthermal-zones {")
    if zi < 0:
        fail(f"{SOC_DTSI}: thermal-zones not found")
        return
    zones = code[zi:]
    names = re.findall(r"^\t\t([\w-]+) \{", zones, re.M)
    if names != ZONES:
        fail(f"{SOC_DTSI}: zone names/order drift: {names}")
    chans = [int(c) for c in
             re.findall(r"thermal-sensors\s*=\s*<&lvts (\d+)>;", zones)]
    if chans != list(range(29)):
        fail(f"{SOC_DTSI}: lvts channels drift: {chans}")
    for prop, want in (("temperature", "119000"), ("hysteresis", "2000"),
                       ("polling-delay", "0"),
                       ("polling-delay-passive", "0")):
        vals = re.findall(rf"\b{prop}\s*=\s*<(\d+)>;", zones)
        if vals != [want] * 29:
            fail(f"{SOC_DTSI}: {prop} drift (want 29x <{want}>): {vals}")
    types = re.findall(r'type\s*=\s*"(\w+)";', zones)
    if types != ["critical"] + ["passive"] * 28:
        fail(f"{SOC_DTSI}: trip types drift: {types}")


def check_config(rel, text, strict_thermal):
    def sym(name):
        m = re.search(rf"^CONFIG_{name}=(\S+)$", text, re.M)
        if m:
            return m.group(1)
        if re.search(rf"^# CONFIG_{name} is not set$", text, re.M):
            return None
        return "ABSENT"
    if sym("CPUFREQ_DT") not in (None,):
        fail(f"{rel}: CPUFREQ_DT={sym('CPUFREQ_DT')} (consumes OPP table, "
             f"none exists vendor-side; must be off)")
    if sym("ARM_MEDIATEK_CPUFREQ") not in (None,):
        fail(f"{rel}: ARM_MEDIATEK_CPUFREQ={sym('ARM_MEDIATEK_CPUFREQ')} "
             f"(OPP/regulator path; must be off)")
    if sym("ARM_MEDIATEK_CPUFREQ_HW") != "m":
        fail(f"{rel}: ARM_MEDIATEK_CPUFREQ_HW="
             f"{sym('ARM_MEDIATEK_CPUFREQ_HW')} (want m, node disabled)")
    if strict_thermal:
        for name in ("CPU_THERMAL", "DEVFREQ_THERMAL", "CPU_IDLE_THERMAL"):
            if sym(name) not in (None, "ABSENT"):
                fail(f"{rel}: {name}={sym(name)} registers a cooling "
                     f"device with no proven cooler/trip binding")


def main(argv):
    args = [a for a in argv[1:] if not a.startswith("--")]
    flags = [a for a in argv[1:] if a.startswith("--")]
    if len(args) != 1 or any(f != "--strict-defconfig" for f in flags):
        print(__doc__, file=sys.stderr)
        return 1
    root = pathlib.Path(args[0])
    if not root.is_dir():
        print(f"FAIL: root not a directory: {root}", file=sys.stderr)
        return 1
    # Scan every mediatek DTS/DTSI for invented OPP/cooling (code only).
    dts_dir = root / "arch/arm64/boot/dts/mediatek"
    dts_files = sorted(dts_dir.glob("*.dtsi")) + sorted(dts_dir.glob("*.dts"))
    if not dts_files:
        fail("no mediatek DTS/DTSI files found (fail-closed)")
    for p in dts_files:
        check_forbidden(str(p.relative_to(root)),
                        strip_comments(p.read_text(errors="strict")))
    opp = read(root, OPP_FRAG)
    if opp is not None:
        check_opp_fragment(strip_comments(opp))
    soc = read(root, SOC_DTSI)
    if soc is not None:
        check_soc(strip_comments(soc))
    cfg = read(root, CFG_FRAG)
    if cfg is not None:
        check_config(CFG_FRAG, cfg, strict_thermal=False)
    if "--strict-defconfig" in flags:
        dc = read(root, DEFCONFIG)
        if dc is not None:
            check_config(DEFCONFIG, dc, strict_thermal=True)
    drv = read(root, DRIVER)
    if drv is not None:
        for pat in (r"cpufreq_cooling_register", r"of_cpufreq_cooling",
                    r"thermal_cooling_device_register",
                    r"devfreq_cooling_register"):
            if re.search(pat, drv):
                fail(f"{DRIVER}: cooling registration {pat} without proof")
    if fails:
        for f in fails:
            print(f"FAIL: {f}", file=sys.stderr)
        return 1
    print("PASS: thermal/cpufreq contract (0 OPP inventada, 0 cooling, "
          "29 zonas vendor inertes, cpufreq-hw+LVTS disabled)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
