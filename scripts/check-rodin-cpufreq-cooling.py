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
    their reg windows (address, size AND order), reg-names,
    #performance-domain-cells and the cpuhvfs vendor arrays are
    pinned exactly: the bindings pin only entry counts/names, so
    swapping performance-domain0<->2 (little<->big cluster DVFS
    once flipped), shrinking a 0x120 bank below the 0x114 latency
    register, or permuting pll-con/clk-div/tbl-off would pass
    dtbs_check and this checker while silently retargeting DVFS.
    no performance-domains on CPUs; no cooling registration in
    drivers/cpufreq/mediatek-cpufreq-hw.c.
  * No label-override bypass (onda23): ARM_MEDIATEK_CPUFREQ_HW=m
    is already in the defconfig, so a lone
    &performance { status = "okay"; } in the board DTS (or any
    mediatek DTS/DTSI/DTSO) would probe cpufreq-hw with zero
    OPP/cooler/HW proof while the fragment stayed disabled.
    Every override of a guarded label must be exactly the
    redundant re-disable, mt6899-rodin.dts must carry that
    re-disable set 8/8, and a path-phandle override carrying
    status is unresolvable here and fails closed. Re-opening
    a guarded node by name@addr path (merge keys on the name,
    not the label) is censused too: each guarded name occurs
    exactly once, in its home file. Same for guarded
    compatibles (lote 0414): drivers probe by compatible, so
    an alias node under any name/label reusing one (plus the
    base/mt8196 match-table variants, censused to zero)
    fails closed.
  * Thermal zones exactly vendor: 29 zones, LVTS ch 0..28, trip
    119000/2000 mC, polling 0, soc-max sole critical.
  * Config: effective config must have ARM_MEDIATEK_CPUFREQ_HW=m
    (not =y), SCHEDUTIL/PM_OPP/THERMAL on, and every OPP-path or
    cooling-registering symbol OFF (not =m: a module still
    registers a cooling device once its policy exists). Both LVTS
    symbols stay OFF too: MTK_LVTS_THERMAL is the upstream driver
    for other SoCs (no mediatek,mt6899-lvts match) and
    MTK_MT6899_LVTS_THERMAL is an unproven skeleton; the node is
    disabled with no calibration, so requiring either =m would
    arm a sensor feeding the critical trip without proof. The
    fragment and rodin_defconfig both keep them not-set.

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
BOARD_DTS = "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts"
# Labels whose flip arms cpufreq-hw/cpuhvfs/FDVFS or the LVTS
# sensor feeding the critical trip. Override = re-disable only.
GUARDED_LABELS = ["performance", "cpuhvfs", "fdvfs", "cpu_mcucfg",
                  "cpu_pll", "csram_sys", "curve_adj", "lvts"]
# Guarded node name@addr -> sole home file. DT merge keys on the
# node name, not the label: re-opening by path
# (`/ { soc { performance-controller@c0dd360 {
# status = "okay"; }; }; };`, or /delete-property/ status, or a
# reg rewrite via &{/soc/performance-controller@c0dd360}) flips
# the guarded node with no &label override for check_overrides
# to see -- same hole check_thermal_zones_unique closes for
# zones. Census: each name occurs exactly once across every
# scanned DTS/DTSI/DTSO (comments stripped), in its home file.
GUARDED_NODES = {
    "performance-controller@c0dd360": OPP_FRAG,
    "cpuhvfs@c0de750": OPP_FRAG,
    "mcusys-ao-cfg@c000000": OPP_FRAG,
    "mcusys-pll1u-top@c030000": OPP_FRAG,
    "csram-sysram@11bc00": OPP_FRAG,
    "curve-adjust@c0dfd80": OPP_FRAG,
    "fdvfs@c068200": OPP_FRAG,
    "thermal-sensor@10315000": SOC_DTSI,
}
# Guarded compatible -> sole home file (None: must occur zero
# times). Drivers probe by compatible, not label/name: a fresh
# alias node under any name/label carrying e.g.
# "mediatek,mt6899-cpufreq-hw" + status="okay" escapes both the
# label-override and name@addr censuses above while
# ARM_MEDIATEK_CPUFREQ_HW=m still probes it (lote 0414). The
# base/mt8196 cpufreq-hw variants are in the same driver match
# table with no legitimate node on rodin, so they census to 0.
GUARDED_COMPATIBLES = {
    "mediatek,mt6899-cpufreq-hw": OPP_FRAG,
    "mediatek,cpufreq-hybrid": OPP_FRAG,
    "mediatek,fdvfs": OPP_FRAG,
    "mediatek,mt6899-lvts": SOC_DTSI,
    "mediatek,cpufreq-hw": None,
    "mediatek,mt8196-cpufreq-hw": None,
}
DRIVER = "drivers/cpufreq/mediatek-cpufreq-hw.c"
# label -> proof reference. Empty: no cooler has HW proof today.
PROVEN_COOLERS = {}
REQUIRED = {"CPU_FREQ": "y", "CPU_FREQ_GOV_SCHEDUTIL": "y",
            "CPU_FREQ_STAT": "y", "CPU_FREQ_GOV_PERFORMANCE": "y",
            "CPU_FREQ_DEFAULT_GOV_SCHEDUTIL": "y",
            "CPU_FREQ_GOV_ATTR_SET": "y",
            "PM_OPP": "y", "ARM_MEDIATEK_CPUFREQ_HW": "m",
            "THERMAL": "y", "THERMAL_OF": "y",
            "THERMAL_GOV_STEP_WISE": "y", "THERMAL_NETLINK": "y"}
FORBIDDEN_ON = [
    # OPP/regulator/firmware-foreign cpufreq paths: no table/provider.
    "CPUFREQ_DT", "CPUFREQ_DT_PLATDEV", "ARM_MEDIATEK_CPUFREQ",
    "ARM_SCPI_CPUFREQ", "ARM_SCMI_CPUFREQ", "ACPI_CPPC_CPUFREQ",
    # Foreign-SoC/generic cpufreq (pinned Kconfig{,.arm}): no
    # provider/node on MT6899; COMPILE_TEST/ARCH/RUST flip must
    # not arm them silently. Explicit not-set pins mirror this.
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
    "CPU_FREQ_GOV_USERSPACE", "CPU_FREQ_GOV_POWERSAVE",
    "CPU_FREQ_GOV_ONDEMAND", "CPU_FREQ_GOV_CONSERVATIVE",
    # Default-governor choice alternatives + hidden common: a
    # DEFAULT_GOV_* flip selects its governor past the pins above.
    "CPU_FREQ_DEFAULT_GOV_PERFORMANCE",
    "CPU_FREQ_DEFAULT_GOV_POWERSAVE", "CPU_FREQ_DEFAULT_GOV_USERSPACE",
    "CPU_FREQ_DEFAULT_GOV_ONDEMAND",
    "CPU_FREQ_DEFAULT_GOV_CONSERVATIVE", "CPU_FREQ_GOV_COMMON",
    # Cooling-registering: no proven cooler/trip/map.
    "CPU_THERMAL", "DEVFREQ_THERMAL", "CPU_IDLE_THERMAL",
    "THERMAL_GOV_POWER_ALLOCATOR", "THERMAL_GOV_FAIR_SHARE",
    # LVTS: upstream (other SoCs, no mt6899 match) + mt6899
    # skeleton, both unproven; node disabled, no calibration.
    "MTK_LVTS_THERMAL", "MTK_MT6899_LVTS_THERMAL",
    "THERMAL_GOV_USER_SPACE",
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
    out, i, n = [], 0, len(text)
    while i < n:
        if text[i] == '"':  # string literal: copy verbatim
            j = i + 1
            while j < n and text[j] != '"':
                j += 2 if text[j] == "\\" else 1
            out.append(text[i:j + 1])
            i = j + 1
        elif text.startswith("//", i):
            j = text.find("\n", i)
            i = n if j < 0 else j
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            if j < 0:  # unterminated comment: fail closed, drop rest
                break
            out.append("\n" * text[i:j].count("\n"))
            i = j + 2
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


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
    if "#cooling-cells" in code and not PROVEN_COOLERS:
        # Any provider advertising cooling (labeled or not, with
        # or without a map in the same file) is an unproven
        # cooler claim while PROVEN_COOLERS is empty.
        fail(f"{rel}: #cooling-cells advertised but no proven "
             f"cooling-device exists (PROVEN_COOLERS empty, HW=0)")
    if re.search(r"cooling-device\s*=\s*<\s*&\{", code):
        fail(f"{rel}: cooling-device via path phandle &{{...}} "
             f"(unresolvable here; invented cooler?)")
    for m in re.finditer(r"cooling-device\s*=\s*<&([\w-]+)([^>]*)>;", code):
        label = m.group(1)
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
    # Every cooling-device assignment must be the canonical single
    # <&label cells>; form resolved above. A leading dummy cell or
    # a comma list (`<0>, <&evil 0 1>;`) hides the real phandle
    # from the label regex while DT still carries it.
    n_assign = len(re.findall(r"cooling-device(?![\w-])\s*=", code))
    n_canon = len(re.findall(
        r"cooling-device\s*=\s*<&[\w-]+[^>]*>;", code))
    if n_assign != n_canon:
        fail(f"{rel}: cooling-device nao-canonico ({n_assign} "
             f"atribuicoes, {n_canon} <&label cells>;: phandle "
             f"escondido em lista/celula dummy, HW=0)")


def check_thermal_zones_unique(codes):
    """Exactly one thermal-zones block, in SOC_DTSI, nowhere else.

    Zones carry no labels, so a board/fragment file can re-open
    one by path (`/ { thermal-zones { soc-max { status="okay";
    polling-delay=<1000>; thermal-governor=...; }; }; };`) and
    DT merge overwrites the disabled status/polling of the SoC
    block -- arming a zone fed by the uncalibrated LVTS with no
    label override for check_overrides to see, and invisible to
    the LVTS checkers (they read only mt6899.dtsi). Same for a
    second thermal-zones block inside SOC_DTSI itself and for
    /delete-property/ status smuggled through a re-opened zone.
    Rule: the token occurs exactly once across every scanned
    DTS/DTSI/DTSO (comments stripped), in SOC_DTSI. Any future
    zone edit belongs in that single block, re-audited there.
    """
    total = 0
    for rel, code in codes.items():
        n = len(re.findall(r"\bthermal-zones\b", code))
        total += n
        if n and rel != SOC_DTSI:
            fail(f"{rel}: thermal-zones re-opened outside {SOC_DTSI} "
                 f"({n}x; path merge can flip a disabled zone/"
                 f"polling/governor past the LVTS checkers, "
                 f"no calibration/cooler proof, HW=0)")
    if total != 1:
        fail(f"thermal-zones must occur exactly once (in "
             f"{SOC_DTSI}), got {total} across scanned DTS")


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

    # Exact vendor windows/arrays. Bindings pin counts and names
    # only; order is semantics (domain0/1/2 = L/M/B clusters,
    # cpuhvfs arrays are per-cluster), so any drift fails closed
    # until re-measured on HW with explicit OK.
    expect_reg = {
        "performance": [(0x0c0dd360, 0x120), (0x0c0dd480, 0x120),
                        (0x0c0dd5a0, 0x120)],
        "cpuhvfs": [(0x0c0de750, 0xc00), (0x0c0dd350, 0x1400),
                    (0x0c0d3800, 0x3b0), (0x0c0df290, 0xc0)],
        "cpu_mcucfg": [(0x0c000000, 0x10000)],
        "cpu_pll": [(0x0c030000, 0x1000)],
        "csram_sys": [(0x0011bc00, 0x1400)],
        "curve_adj": [(0x0c0dfd80, 0x280)],
        "fdvfs": [(0x0c068200, 0x20), (0x0c068220, 0x4),
                  (0x0c0de474, 0x4)],
    }
    expect_names = {
        "performance": ["performance-domain0", "performance-domain1",
                        "performance-domain2"],
        "cpuhvfs": ["USRAM", "CSRAM", "ESRAM"],
    }
    expect_cells = {
        "cpuhvfs": {"cslog-range": [0x03d0, 0x0fa0],
                    "tbl-off": [4, 76, 148, 220],
                    "mcucfg-ver": [0],
                    "pll-con": [0x40c, 0x80c, 0xc0c, 0x00c],
                    "clk-div": [0x10c, 0x118, 0x124, 0x100]},
        "performance": {"#performance-domain-cells": [1]},
    }
    bodies = node_bodies(code)
    for label, want in expect_reg.items():
        body = bodies.get(label)
        if body is None:
            fail(f"{OPP_FRAG}: node &{label} missing")
            continue
        m = re.search(r"\breg\s*=\s*(.*?);", body, re.S)
        got = [(int(a, 0), int(z, 0)) for a, z in re.findall(
            r"<\s*0\s+(0x[0-9a-fA-F]+|\d+)\s+0\s+"
            r"(0x[0-9a-fA-F]+|\d+)\s*>", m.group(1))] if m else []
        if got != want:
            fail(f"{OPP_FRAG}: &{label} reg drift (want exact "
                 f"vendor windows in order {want}, got {got}); "
                 f"domain/array order is cluster semantics, "
                 f"binding pins counts only, HW=0")
        if label in expect_names:
            m = re.search(r"\breg-names\s*=\s*(.*?);", body, re.S)
            names = re.findall(r'"([^"]*)"', m.group(1)) if m else []
            if names != expect_names[label]:
                fail(f"{OPP_FRAG}: &{label} reg-names drift "
                     f"(want {expect_names[label]}, got {names})")
        for prop, want_cells in expect_cells.get(label, {}).items():
            vals = []
            for grp in re.findall(
                    rf"{re.escape(prop)}\s*=\s*(.*?);", body, re.S):
                vals += [int(v, 0) for v in re.findall(
                    r"0x[0-9a-fA-F]+|\d+", grp)]
            if vals != want_cells:
                fail(f"{OPP_FRAG}: &{label} {prop} drift (want "
                     f"{want_cells}, got {vals}); per-cluster "
                     f"vendor array, unmeasured, HW=0")


def check_guarded_nodes_unique(codes):
    """Each guarded name@addr exactly once, in its home file.

    Catches path re-open, /delete-property/ status and reg
    rewrites that never mention the label (see GUARDED_NODES).
    A second mention anywhere -- even a string decoy -- fails
    closed; a future legitimate reference belongs in a
    re-audit of this census, not a silent exception.
    """
    for name, home in GUARDED_NODES.items():
        pat = rf"(?<![\w@.,+-]){re.escape(name)}(?![\w@.,+-])"
        total = 0
        for rel, code in codes.items():
            n = len(re.findall(pat, code))
            total += n
            if n and rel != home:
                fail(f"{rel}: guarded node {name} mentioned "
                     f"outside {home} ({n}x; path re-open/"
                     f"delete-property/reg rewrite flips the "
                     f"disabled cpufreq-hw/LVTS node past the "
                     f"label-override check, HW=0)")
        if total != 1:
            fail(f"guarded node {name} must occur exactly once "
                 f"(in {home}), got {total} across scanned DTS")


def check_guarded_compatibles_unique(codes):
    """Each guarded compatible exactly once, in its home file.

    Quoted-string census over comment-stripped code: an alias
    node (any name/label) reusing a guarded compatible, a
    second compatible string in a list, or a base-variant node
    all add an occurrence and fail closed (see
    GUARDED_COMPATIBLES). Zero-home variants must not occur.
    """
    for compat, home in GUARDED_COMPATIBLES.items():
        want = 0 if home is None else 1
        total = 0
        for rel, code in codes.items():
            n = code.count(f'"{compat}"')
            total += n
            if n and rel != home:
                fail(f"{rel}: guarded compatible {compat} "
                     f"outside {home or 'no home (zero allowed)'} "
                     f"({n}x; alias node probes by compatible "
                     f"past label/name censuses, HW=0)")
        if total != want:
            fail(f"guarded compatible {compat} must occur "
                 f"exactly {want}x"
                 f"{f' (in {home})' if home else ''}, "
                 f"got {total} across scanned DTS")


def override_bodies(code):
    """(label, body) for `&label { ... };` (brace-matched)."""
    out = []
    for m in re.finditer(r"&([\w-]+)\s*\{", code):
        depth, i = 1, m.end()
        while i < len(code) and depth:
            depth += {"{": 1, "}": -1}.get(code[i], 0)
            i += 1
        out.append((m.group(1), code[m.end():i - 1]))
    return out


def check_overrides(codes):
    """Guarded labels: override only as exact re-disable.

    Catches status="okay"/"ok", /delete-property/ status (which
    re-enables by removing disabled) and any extra property
    smuggled into a guarded override, in every scanned file.
    The board DTS must carry the full redundant set so a flip
    in the fragment alone cannot arm anything either.
    """
    for rel, code in codes.items():
        # Brace-matched, not [^}]*: a nested child before the
        # status (`&{/soc/...} { dummy {}; status = "okay"; };`)
        # or /delete-property/ status (re-enables by removing
        # "disabled") evaded the flat regex while DT merged the
        # flip onto the guarded node. Any status touch inside a
        # path-phandle override body fails closed.
        for m in re.finditer(r"&\{[^}]*\}\s*\{", code):
            depth, i = 1, m.end()
            while i < len(code) and depth:
                depth += {"{": 1, "}": -1}.get(code[i], 0)
                i += 1
            body = code[m.end():i - 1]
            if re.search(r"\bstatus\s*=", body) or re.search(
                    r"/delete-property/\s*status\b", body):
                fail(f"{rel}: path-phandle override carrying status "
                     f"(unresolvable here; guarded-node flip?)")
        for label, body in override_bodies(code):
            if label not in GUARDED_LABELS:
                continue
            if re.sub(r"\s+", " ", body).strip() != \
                    'status = "disabled";':
                fail(f"{rel}: &{label} override is not exactly "
                     f'the re-disable (body: '
                     f'{re.sub(r"\\s+", " ", body).strip()[:80]!r}); '
                     f"cpufreq-hw/LVTS flip without OPP/cooler/"
                     f"HW proof")
    board = codes.get(BOARD_DTS)
    if board is None:
        fail(f"missing required file: {BOARD_DTS}")
        return
    seen = [label for label, _ in override_bodies(board)
            if label in GUARDED_LABELS]
    if sorted(seen) != sorted(GUARDED_LABELS):
        fail(f"{BOARD_DTS}: redundant re-disable set drift: "
             f"want {GUARDED_LABELS}, got {seen}")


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
    # Status value, not just token count: census below counts
    # `status` x29 but never its value, so flipping one zone
    # (e.g. soc-max, the sole critical trip) to "okay"/"ok"
    # armed a zone fed by the uncalibrated LVTS while every
    # count stayed vendor-exact. All 29 must be the canonical
    # single-string re-disable.
    n_dis = len(re.findall(r'\bstatus\s*=\s*"disabled"\s*;', zones))
    if n_dis != 29:
        fail(f"{SOC_DTSI}: thermal zone status disabled x{n_dis} "
             f"(want x29: zone armed without LVTS calibration/"
             f"cooler proof, HW=0)")
    # Censo de tokens, nao so valores canonicos decimais: as
    # regex acima so veem <119000>/<2000>/<0> decimais, entao uma
    # redefinicao de trip (merge DT) com temperature=<0xc350> /
    # hysteresis=<(-2000)>, um trip extra hex, ou polling/sensor
    # duplicado em hex passava com as 29 contagens intactas --
    # trip critico rebaixado p/ 50000 mC e hysteresis negativa
    # invisiveis. Qualquer ocorrencia extra do token, em qualquer
    # grafia, reprova; cooling nao existe nas zonas vendor.
    for prop, want_n in (("temperature", 29), ("hysteresis", 29),
                         ("polling-delay", 29),
                         ("polling-delay-passive", 29),
                         ("thermal-sensors", 29), ("type", 29),
                         ("status", 29), ("cooling-maps", 0),
                         ("cooling-device", 0)):
        n = len(re.findall(rf"\b{prop}(?![\w-])", zones))
        if n != want_n:
            fail(f"{SOC_DTSI}: thermal token {prop} x{n} "
                 f"(want x{want_n}: trip/polling/sensor extra ou "
                 f"redefinido fora do censo vendor, HW=0)")
    for pat, what in ((r"^\t\t\ttrips \{", "trips"),
                      (r"^\t\t\t\t[\w-]+ \{", "trip")):
        n = len(re.findall(pat, zones, re.M))
        if n != 29:
            fail(f"{SOC_DTSI}: thermal {what} nodes x{n} "
                 f"(want x29: trip duplicado/redefinido, HW=0)")


def parse_config(name, text):
    """symbol -> value or None (not set). Duplicate = FAIL."""
    out = {}
    for line in text.splitlines():
        m = re.match(r'CONFIG_(\w+)=("[^"]*"|\S+)$', line) or \
            re.match(r"# CONFIG_(\w+) is not set$", line)
        if not m:
            if re.match(r"\s*#?\s*CONFIG_\w+", line):
                # e.g. "CONFIG_CPU_THERMAL=y " / "=y # x": merge
                # tools differ on these; never guess, fail closed.
                fail(f"{name}: malformed config line {line!r}")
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
    # lote0437: glob era so o nivel de cima -- um fragmento em
    # subdir (mediatek/evil/flip.dtsi, incluido do rodin.dts)
    # reabria &performance sem entrar em nenhuma varredura.
    # Recursivo + todo #include "..." tem de resolver p/ dentro
    # do conjunto varrido (../evil.h idem: cpp expande qualquer
    # extensao, o merge DT aplica igual).
    files = sorted(dts_dir.rglob("*.dtsi")) \
        + sorted(dts_dir.rglob("*.dts")) \
        + sorted(dts_dir.rglob("*.dtso"))
    if not files:
        fail("no mediatek DTS/DTSI files found (fail-closed)")
    codes = {str(p.relative_to(root)):
             strip_comments(p.read_text(errors="strict")) for p in files}
    scanned = {p.resolve() for p in files}
    for rel, code in codes.items():
        for inc in re.findall(
                r'(?m)^[ \t]*(?:#[ \t]*include|/include/)[ \t]*'
                r'"([^"]+)"', code):
            if ((root / rel).parent / inc).resolve() not in scanned:
                fail(f"{rel}: include {inc!r} fora do conjunto "
                     f"varrido (fragmento nao auditado pode "
                     f"reabrir no guardado, HW=0)")
    all_nodes = {}
    for code in codes.values():
        all_nodes.update(node_bodies(code))
    for rel, code in codes.items():
        for pat, what in FORBIDDEN_CODE:
            if re.search(pat, code):
                fail(f"{rel}: forbidden {what} present (invented "
                     f"OPP/power model?)")
        check_cooling(rel, code, all_nodes)
    check_overrides(codes)
    check_guarded_nodes_unique(codes)
    check_guarded_compatibles_unique(codes)
    check_thermal_zones_unique(codes)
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
        # CPUFREQ_IS_COOLING_DEV makes the cpufreq core register
        # a cooling device per policy (with CPU_THERMAL); the
        # static flag is only acceptable gated per-variant.
        if "CPUFREQ_IS_COOLING_DEV" in drv:
            blk = re.search(r"cpufreq_mtk_mt6899_variant\s*=\s*\{"
                            r"(.*?)\n\};", drv, re.S)
            if not blk or not re.search(r"\.no_cooling_dev\s*=\s*true",
                                        blk.group(1)):
                fail(f"{DRIVER}: mt6899 variant lacks "
                     f".no_cooling_dev = true (cooling ungated)")
            for need in (r"flags\s*&=\s*~CPUFREQ_IS_COOLING_DEV",
                         r"register_em\s*=\s*NULL"):
                if not re.search(need, drv):
                    fail(f"{DRIVER}: CPUFREQ_IS_COOLING_DEV present "
                         f"but MT6899 gate missing: {need}")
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
