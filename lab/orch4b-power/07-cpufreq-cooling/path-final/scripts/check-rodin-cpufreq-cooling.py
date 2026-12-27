#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Fail-closed cpufreq-hw + thermal-cooling checker, rodin MT6899 7.3.

NAO-FLASHABLE, HW=0. Source consistency only; no hardware claim.

Contract (until cooler+trip measured on HW + explicit Deivison OK):
  * ZERO invented CPU OPP: operating-points*, opp-hz, opp-microvolt,
    opp-microamp, opp-table-*, dynamic-power-coefficient,
    sustainable-power in mediatek DTS/DTSI code (comments stripped).
  * ZERO cooling linkage without a PROVEN cooling-device. Every
    cooling-maps/cooling-device reference is resolved: dangling
    label, target without #cooling-cells, target disabled, or
    target not in PROVEN_COOLERS (empty today) each FAIL with its
    own message. A syntactically perfect map still FAILs: syntax
    is not proof.
  * cpufreq-hw/cpuhvfs/fdvfs/syscons (7/7) + LVTS sensor disabled;
    no performance-domains on CPUs; no cooling registration in
    drivers/cpufreq/mediatek-cpufreq-hw.c.
  * Thermal zones exactly vendor: 29 zones, LVTS ch 0..28, trip
    119000/2000 mC, polling 0, soc-max sole critical.
  * Config: effective config must have ARM_MEDIATEK_CPUFREQ_HW=m
    (not =y), SCHEDUTIL/PM_OPP/THERMAL on, and every OPP-path or
    cooling-registering symbol OFF (not =m: a module still
    registers a cooling device once its policy exists).

Modes:
  check.py <root> --fragment <cfg>
      Fragment alone: every contract symbol explicit + correct.
  check.py <root> --fragment <cfg> --defconfig <cfg>
      Merge semantics (fragment wins per symbol, like
      merge_config.sh): effective config must satisfy contract;
      divergences the fragment corrects are listed as INFO.
  check.py <root> --raw-defconfig <cfg>
      Defconfig alone (current rodin_defconfig FAILs by design).
Duplicate symbol in any one file, missing file, unknown arg: FAIL.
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
DRIVER = "drivers/cpufreq/mediatek-cpufreq-hw.c"
# label -> proof reference. Empty: no cooler has HW proof today.
PROVEN_COOLERS = {}
REQUIRED = {"CPU_FREQ": "y", "CPU_FREQ_GOV_SCHEDUTIL": "y",
            "PM_OPP": "y", "ARM_MEDIATEK_CPUFREQ_HW": "m",
            "THERMAL": "y", "THERMAL_OF": "y",
            "THERMAL_GOV_STEP_WISE": "y", "THERMAL_NETLINK": "y",
            "MTK_LVTS_THERMAL": "m"}
FORBIDDEN_ON = [
    # OPP/regulator/firmware-foreign cpufreq paths: no table/provider.
    "CPUFREQ_DT", "CPUFREQ_DT_PLATDEV", "ARM_MEDIATEK_CPUFREQ",
    "ARM_SCPI_CPUFREQ", "ARM_SCMI_CPUFREQ", "ACPI_CPPC_CPUFREQ",
    "CPU_FREQ_GOV_USERSPACE", "CPU_FREQ_GOV_POWERSAVE",
    "CPU_FREQ_GOV_ONDEMAND", "CPU_FREQ_GOV_CONSERVATIVE",
    # Cooling-registering: no proven cooler/trip/map.
    "CPU_THERMAL", "DEVFREQ_THERMAL", "CPU_IDLE_THERMAL",
    "THERMAL_GOV_POWER_ALLOCATOR", "THERMAL_GOV_USER_SPACE",
    "THERMAL_GOV_BANG_BANG", "THERMAL_EMULATION",
    "THERMAL_STATISTICS", "MTK_THERMAL", "GENERIC_ADC_THERMAL",
    "POWERCAP", "DTPM", "DTPM_CPU", "DTPM_DEVFREQ"]
FORBIDDEN_CODE = [
    (r"operating-points(-v2)?\s*=", "operating-points table"),
    (r"\bopp-hz\s*=", "opp-hz"),
    (r"\bopp-microvolt\s*=", "opp-microvolt"),
    (r"\bopp-microamp\s*=", "opp-microamp"),
    (r"\bopp-table-[\w-]+\s*[:{]", "opp-table node"),
    (r"\bdynamic-power-coefficient\s*=", "dynamic-power-coefficient"),
    (r"\bsustainable-power\s*=", "sustainable-power"),
    (r"\bperformance-domains\s*=", "performance-domains"),
]
fails, infos = [], []


def fail(m):
    fails.append(m)


def strip_comments(text):
    return re.sub(r"//[^\n]*", "", re.sub(r"/\*.*?\*/", "", text, flags=re.S))


def read(root, rel):
    p = root / rel
    if not p.is_file():
        fail(f"missing required file: {rel}")
        return None
    return p.read_text(errors="strict")


def node_bodies(code):
    """label -> body for `label: name@addr { ... };` (brace-matched)."""
    out = {}
    for m in re.finditer(r"([\w-]+)\s*:\s*[\w@.,+-]+\s*\{", code):
        depth, i = 1, m.end()
        while i < len(code) and depth:
            depth += {"{": 1, "}": -1}.get(code[i], 0)
            i += 1
        out[m.group(1)] = code[m.end():i - 1]
    return out


def check_cooling(rel, code, all_nodes):
    """Any cooling-maps must reference a proven cooling-device."""
    if "#cooling-cells" in code:
        # A provider advertising cooling with no map is still an
        # unproven cooler claim while PROVEN_COOLERS is empty.
        for label, body in node_bodies(code).items():
            if "#cooling-cells" in body and label not in PROVEN_COOLERS:
                fail(f"{rel}: node &{label} advertises #cooling-cells "
                     f"but is not a proven cooling-device")
    # Every phandle in the value: <&a>, <&b> multi-phandle lists
    # evaded the single-phandle regex entirely.
    refs = [lbl for m in re.finditer(
        r"cooling-device\s*=\s*([^;]*);", code)
        for lbl in re.findall(r"&([\w-]+)", m.group(1))]
    for label in refs:
        if label not in all_nodes:
            fail(f"{rel}: cooling-map references dangling label "
                 f"&{label} (no such node; invented cooler?)")
            continue
        body = all_nodes[label]
        if "#cooling-cells" not in body:
            fail(f"{rel}: cooling-map target &{label} has no "
                 f"#cooling-cells (not a cooling-device provider)")
        if 'status = "disabled";' in body:
            fail(f"{rel}: cooling-map target &{label} is "
                 f'status="disabled" (map to a dead cooler)')
        if label not in PROVEN_COOLERS:
            fail(f"{rel}: cooling-map target &{label} is not a proven "
                 f"cooling-device (PROVEN_COOLERS empty; trip/cooler "
                 f"unmeasured, HW=0)")
    if re.search(r"cooling-maps\s*\{", code) and \
            not re.search(r"cooling-device\s*=", code):
        fail(f"{rel}: cooling-maps without cooling-device reference")


def check_opp_fragment(code):
    if '"okay"' in code:
        fail(f"{OPP_FRAG}: status okay present, must stay disabled")
    n = len(re.findall(r"status\s*=", code))
    d = len(re.findall(r'status\s*=\s*"disabled"\s*;', code))
    if (n, d) != (7, 7):
        fail(f"{OPP_FRAG}: want 7/7 disabled nodes, got {d}/{n}")
    for c in ("mediatek,mt6899-cpufreq-hw", "mediatek,cpufreq-hybrid",
              "mediatek,fdvfs"):
        if c not in code:
            fail(f"{OPP_FRAG}: compatible {c} missing")


def check_soc(code):
    m = re.search(r"lvts:\s*thermal-sensor@10315000\s*\{(.*?)\n\t\t\};",
                  code, re.S)
    if not m:
        fail(f"{SOC_DTSI}: lvts thermal-sensor@10315000 block not found")
    elif (len(re.findall(r"status\s*=", m.group(1))) != 1
          or 'status = "disabled";' not in m.group(1)):
        fail(f"{SOC_DTSI}: lvts not solely disabled (no driver/"
             f"calibration proof)")
    if code.count("mediatek,mt6899-lvts") != 1:
        fail(f"{SOC_DTSI}: mediatek,mt6899-lvts count != 1")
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


def parse_config(name, text):
    """symbol -> value or None (not set). Duplicate = FAIL."""
    out = {}
    for line in text.splitlines():
        m = re.match(r'CONFIG_(\w+)=(\S+|"[^"]*")$', line) or \
            re.match(r"# CONFIG_(\w+) is not set$", line)
        if not m:
            if re.match(r"#?\s*CONFIG_\w+", line):
                # CONFIG_X=y # comment / CONFIG_X =y: merge tools
                # and kconfig disagree on these; never guess.
                fail(f"{name}: malformed config line: {line!r}")
            continue
        sym = m.group(1)
        val = m.group(2) if m.lastindex == 2 else None
        if sym in out:
            fail(f"{name}: duplicate CONFIG_{sym} "
                 f"({out[sym]!r} then {val!r}); merge would be ambiguous")
        out[sym] = val
    return out


def check_effective(name, cfg, explicit):
    for sym, want in REQUIRED.items():
        got = cfg.get(sym, "ABSENT")
        if got != want:
            fail(f"{name}: CONFIG_{sym}={got} (want {want})")
    for sym in FORBIDDEN_ON:
        got = cfg.get(sym, "ABSENT")
        if got not in (None, "ABSENT") or (explicit and got == "ABSENT"):
            fail(f"{name}: CONFIG_{sym}={got} must be off "
                 f"(OPP path or cooling without proven cooler; "
                 f"=m also registers cooling)")


def main(argv):
    args, opts, i = [], {}, 1
    while i < len(argv):
        a = argv[i]
        if a in ("--fragment", "--defconfig", "--raw-defconfig"):
            if i + 1 >= len(argv):
                print(__doc__, file=sys.stderr)
                return 1
            opts[a] = argv[i + 1]
            i += 2
        elif a.startswith("--"):
            print(__doc__, file=sys.stderr)
            return 1
        else:
            args.append(a)
            i += 1
    if len(args) != 1 or not opts or \
            ("--raw-defconfig" in opts and len(opts) > 1):
        print(__doc__, file=sys.stderr)
        return 1
    root = pathlib.Path(args[0])
    if not root.is_dir():
        print(f"FAIL: root not a directory: {root}", file=sys.stderr)
        return 1
    dts_dir = root / "arch/arm64/boot/dts/mediatek"
    files = sorted(dts_dir.glob("*.dtsi")) + sorted(dts_dir.glob("*.dts"))
    if not files:
        fail("no mediatek DTS/DTSI files found (fail-closed)")
    codes = {str(p.relative_to(root)):
             strip_comments(p.read_text(errors="strict")) for p in files}
    all_nodes = {}
    for code in codes.values():
        all_nodes.update(node_bodies(code))
    # Board/other-file overrides re-enabling the barred nodes:
    # check_opp_fragment/check_soc only see their own files.
    barred = ("lvts", "performance", "cpuhvfs", "cpu_mcucfg",
              "cpu_pll", "csram_sys", "curve_adj", "fdvfs")
    for rel, code in codes.items():
        for label in barred:
            for m in re.finditer(rf"&{label}\s*\{{", code):
                depth, i = 1, m.end()
                while i < len(code) and depth:
                    depth += {"{": 1, "}": -1}.get(code[i], 0)
                    i += 1
                body = code[m.end():i - 1]
                if re.search(r'\bstatus\s*=\s*"okay"\s*;', body) or \
                        "/delete-property/" in body:
                    fail(f"{rel}: &{label} re-enabled by override "
                         "(status okay/delete-property)")
    for rel, code in codes.items():
        for pat, what in FORBIDDEN_CODE:
            if re.search(pat, code):
                fail(f"{rel}: forbidden {what} present (invented "
                     f"OPP/power model?)")
        check_cooling(rel, code, all_nodes)
    if (opp := read(root, OPP_FRAG)) is not None:
        check_opp_fragment(strip_comments(opp))
    if (soc := read(root, SOC_DTSI)) is not None:
        check_soc(strip_comments(soc))
    if (drv := read(root, DRIVER)) is not None:
        for pat in (r"cpufreq_cooling_register", r"of_cpufreq_cooling",
                    r"thermal_cooling_device_register",
                    r"devfreq_cooling_register",
                    r"cpu_idle_cooling_register"):
            if re.search(pat, drv):
                fail(f"{DRIVER}: cooling registration {pat} without proof")
    # --- config modes ---
    def load(path):
        p = pathlib.Path(path)
        if not p.is_file():
            fail(f"missing config file: {path}")
            return None
        return parse_config(path, p.read_text(errors="strict"))

    if "--raw-defconfig" in opts:
        cfg = load(opts["--raw-defconfig"])
        if cfg is not None:
            check_effective(opts["--raw-defconfig"], cfg, explicit=False)
    else:
        frag = load(opts["--fragment"])
        if frag is not None:
            check_effective(opts["--fragment"] + " (fragment explicit)",
                            frag, explicit=True)
            if "--defconfig" in opts:
                base = load(opts["--defconfig"])
                if base is not None:
                    for sym in sorted(set(REQUIRED) | set(FORBIDDEN_ON)):
                        if base.get(sym, "ABSENT") != frag.get(sym, "ABSENT"):
                            infos.append(
                                f"divergence corrected: CONFIG_{sym} "
                                f"defconfig={base.get(sym, 'ABSENT')} -> "
                                f"fragment={frag.get(sym, 'ABSENT')}")
                    eff = {**base, **frag}
                    check_effective("effective(defconfig+fragment)",
                                    eff, explicit=False)
    for line in infos:
        print(f"INFO: {line}")
    if fails:
        for f in fails:
            print(f"FAIL: {f}", file=sys.stderr)
        return 1
    print("PASS: cpufreq-cooling (0 OPP inventada, 0 cooling sem "
          "cooler provado, 29 zonas vendor inertes, cpufreq-hw+LVTS "
          "disabled, config efetiva reconciliada)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
