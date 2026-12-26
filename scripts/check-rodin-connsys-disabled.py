#!/usr/bin/env python3
# Fail closed: MT6899 connsys (Wi-Fi/BT/GPS combo) on rodin, Linux 7.3.
#
# NAO-FLASHABLE, HW=0.  The combo nodes (consys/wifi/bt/connfem in
# mt6899-connsys.dtsi, re-pinned disabled in mt6899-rodin.dts) and the
# combo/wifi/bt config symbols must stay off until every provider the
# vendor path needs is ported and measured:
#   - scpsys CONN power domain (described in mt6899-scpsys.dtsi but the
#     controller is status = "disabled", no clocks/bus-prot yet),
#   - conn_infra clocks + resets, ANTSEL pinctrl states on connfem,
#   - a real EMI carveout (emi-addr is the vendor placeholder 0; no
#     memory-region/reserved-memory describes it),
#   - combo firmware (no firmware-name / WMT path in 7.3),
#   - a probe that does more than validate-and-refuse (-EOPNOTSUPP).
# Any flip (status != "disabled" on a node, a rodin.dts override or a
# connfem FEM child, or CONFIG_*=y/m for combo/wifi/bt) while any of
# those providers is absent is rejected here, so a one-line DTS or
# defconfig edit cannot half-power the combo.
#
# Always-on invariants (flip or not): exactly 25 consys reg windows in
# vendor order matching the driver-data table, no overlap/zero size;
# EMI layout sums (ro-bt+ro-gps+ro-wifi == ro, ro+rw+alignment ==
# emi-size, alignment power of two, ppb inside the carveout); wifi/bt
# GIC SPIs distinct; 6 FEM ids matching the C table; bt 7 reg windows.
#
# Usage: check-rodin-connsys-disabled.py [tree-root]
#   tree-root defaults to the parent of this script's directory.
# Exit 0 = PASS (fail-closed state intact), 1 = FAIL with reasons.
import pathlib
import re
import sys

DTSI = "arch/arm64/boot/dts/mediatek/mt6899-connsys.dtsi"
RODIN = "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts"
SCPSYS = "arch/arm64/boot/dts/mediatek/mt6899-scpsys.dtsi"
DRIVER_C = "drivers/misc/mediatek/connectivity/mtk-connsys-mt6899.c"
DEFCONFIG = "arch/arm64/configs/rodin_defconfig"
FRAG_COMBO = "arch/arm64/configs/rodin-73-connsys.config"
FRAG_DRIVER = "arch/arm64/configs/rodin-73-connsys-driver.config"

# label -> node header in the dtsi
NODES = {
    "consys": "consys: consys@18000000 {",
    "wifi": "wifi: wifi@18000000 {",
    "bt": "bt: bt@18800000 {",
    "connfem": "connfem: connfem {",
}
# config symbol -> file that must pin it explicitly off
PINNED_OFF = [
    ("MTK_COMBO", FRAG_COMBO),
    ("MTK_COMBO_CHIP_CONSYS_6899", FRAG_COMBO),
    ("CFG80211", FRAG_COMBO),
    ("MAC80211", FRAG_COMBO),
    ("BT", FRAG_COMBO),
    ("MTK_CONNSYS_MT6899", FRAG_DRIVER),
    ("BT", DEFCONFIG),
    ("CFG80211", DEFCONFIG),
    ("MAC80211", DEFCONFIG),
    ("WLAN_VENDOR_MEDIATEK", DEFCONFIG),
]
# symbols whose enablement counts as a flip wherever they appear
FLIP_SYMBOLS = [
    "MTK_COMBO", "MTK_COMBO_CHIP_CONSYS_6899", "MTK_CONNSYS_MT6899",
    "CFG80211", "MAC80211", "BT", "WLAN_VENDOR_MEDIATEK",
    "BT_HCIBTUSB_MTK", "BT_HCIUART",
]
CONFIG_FILES = [DEFCONFIG, FRAG_COMBO, FRAG_DRIVER]
BANNED_CALLS = ["ioremap", "request_firmware", "clk_prepare",
                "clk_enable", "pm_runtime", "request_irq",
                "regulator_enable", "writel", "readl"]


def read(root, rel, errors):
    p = root / rel
    if not p.is_file():
        errors.append(f"missing file: {rel}")
        return ""
    return p.read_text()


def node_block(text, header):
    """Body of `header ... };` with brace counting (children nest)."""
    i = text.find(header)
    if i < 0:
        return None
    j = text.find("{", i)
    depth = 0
    for k in range(j, len(text)):
        if text[k] == "{":
            depth += 1
        elif text[k] == "}":
            depth -= 1
            if depth == 0:
                return text[j + 1:k]
    return None


def top_status(block):
    """status of the node itself, not of a nested child."""
    depth = 0
    for line in block.splitlines():
        stripped = line.strip()
        if depth == 0:
            m = re.match(r'status\s*=\s*"([^"]+)"\s*;', stripped)
            if m:
                return m.group(1)
        depth += line.count("{") - line.count("}")
    return None


def regs_of(block):
    return [(int(a, 16), int(s, 16)) for a, s in
            re.findall(r"<0 (0x[0-9a-fA-F]+) 0 (0x[0-9a-fA-F]+)>", block)]


def u32(block, prop):
    m = re.search(rf"(?<![\w-]){re.escape(prop)}\s*=\s*<(0x[0-9a-fA-F]+|\d+)>",
                  block)
    return int(m.group(1), 0) if m else None


def check(root):
    errors = []
    dtsi = read(root, DTSI, errors)
    rodin = read(root, RODIN, errors)
    scpsys = read(root, SCPSYS, errors)
    c_src = read(root, DRIVER_C, errors)
    configs = {rel: read(root, rel, errors) for rel in CONFIG_FILES}
    if errors:
        return errors

    blocks = {}
    for label, header in NODES.items():
        blocks[label] = node_block(dtsi, header)
        if blocks[label] is None:
            errors.append(f"{DTSI}: node {label} ({header}) not found")
    if errors:
        return errors
    consys, wifi, bt, connfem = (blocks[k] for k in
                                 ("consys", "wifi", "bt", "connfem"))

    # ---- always-on data invariants -------------------------------------
    c_regs = [(n, int(a, 16), int(s, 16)) for n, a, s in re.findall(
        r'\{\s*"([a-z0-9_]+)",\s*(0x[0-9a-f]+),\s*(0x[0-9a-f]+)\s*\}',
        c_src)]
    regs = regs_of(consys.split("emi-addr")[0])
    if len(regs) != 25:
        errors.append(f"consys: {len(regs)} reg windows, expected 25")
    if [(a, s) for _, a, s in c_regs] != regs:
        errors.append("consys reg windows drift from driver-data table "
                      "(order/base/size)")
    for i, (a, s) in enumerate(regs):
        if s == 0:
            errors.append(f"consys reg {i}: zero size")
        for b, t in regs[i + 1:]:
            if a < b + t and b < a + s:
                errors.append(f"consys reg windows overlap: "
                              f"{a:#x}+{s:#x} vs {b:#x}+{t:#x}")

    emi = {p: u32(consys, p) for p in
           ("emi-addr", "emi-size", "ro-bt-emi-size", "ro-gps-emi-size",
            "ro-wifi-emi-size", "ro-emi-size", "rw-emi-size",
            "emi-alignment", "emi-max-addr", "ppb-emi-offset")}
    if any(v is None for v in emi.values()):
        errors.append(f"consys EMI properties missing: "
                      f"{[k for k, v in emi.items() if v is None]}")
    else:
        if (emi["ro-bt-emi-size"] + emi["ro-gps-emi-size"]
                + emi["ro-wifi-emi-size"] != emi["ro-emi-size"]):
            errors.append("EMI ro parts do not sum to ro-emi-size")
        if (emi["ro-emi-size"] + emi["rw-emi-size"]
                + emi["emi-alignment"] != emi["emi-size"]):
            errors.append("EMI ro+rw+alignment != emi-size")
        align = emi["emi-alignment"]
        if not align or align & (align - 1):
            errors.append("EMI alignment is not a power of two")
        if emi["ppb-emi-offset"] >= emi["emi-size"]:
            errors.append("EMI ppb-emi-offset outside carveout")
        if emi["emi-max-addr"] < emi["emi-size"]:
            errors.append("EMI emi-max-addr < emi-size")

    w_emi = {p: u32(wifi, p) for p in
             ("emi-addr", "emi-size", "emi-alignment", "emi-max-addr")}
    if any(v is None for v in w_emi.values()):
        errors.append("wifi EMI properties missing")
    elif (not w_emi["emi-alignment"]
          or w_emi["emi-alignment"] & (w_emi["emi-alignment"] - 1)
          or w_emi["emi-max-addr"] < w_emi["emi-size"]):
        errors.append("wifi EMI layout inconsistent "
                      "(alignment/size/max-addr)")

    irqs = {}
    for label, block, field in (("wifi", wifi, "wifi_irqs"),
                                ("bt", bt, "bt_irqs")):
        found = re.findall(r"GIC_SPI (\d+) (IRQ_TYPE_\w+)", block)
        irqs[label] = [int(n) for n, _ in found]
        if len(found) != 2 or any(t != "IRQ_TYPE_LEVEL_HIGH"
                                  for _, t in found):
            errors.append(f"{label}: expected 2 LEVEL_HIGH GIC SPIs, "
                          f"got {found}")
        m = re.search(rf"\.{field} = \{{ (\d+), (\d+) \}}", c_src)
        if not m or [int(m.group(1)), int(m.group(2))] != irqs[label]:
            errors.append(f"{label} IRQs drift from driver-data table")
    if len(set(irqs.get("wifi", []) + irqs.get("bt", []))) != 4:
        errors.append(f"wifi/bt IRQs not 4 distinct SPIs: {irqs}")

    if len(regs_of(bt.split("interrupts")[0])) != 7:
        errors.append("bt: expected 7 reg windows")

    dts_fem = [(n, int(v), int(p)) for n, v, p in re.findall(
        r"(\w+): \1 \{\s*vid = <(\d+)>;\s*pid = <(\d+)>;", connfem)]
    c_fem = [(n, int(v), int(p)) for n, v, p in re.findall(
        r'\{\s*"([a-z0-9]+)",\s*(\d+),\s*(\d+)\s*\}', c_src)]
    if dts_fem != c_fem or len(dts_fem) != 6:
        errors.append(f"connfem FEM ids drift from C table: "
                      f"dts={dts_fem} c={c_fem}")
    if len({(v, p) for _, v, p in dts_fem}) != len(dts_fem):
        errors.append("connfem FEM vid/pid pairs not unique")

    # ---- flip detection -------------------------------------------------
    flips = []
    for label, block in blocks.items():
        st = top_status(block)
        if st != "disabled":
            flips.append(f"{label} status={st!r} in {DTSI}")
    for label in NODES:
        m = re.search(rf"&{label} \{{\s*status\s*=\s*\"([^\"]+)\"\s*;",
                      rodin)
        if not m:
            flips.append(f"&{label} override missing in {RODIN} "
                         f"(disabled pin removed)")
        elif m.group(1) != "disabled":
            flips.append(f"&{label} status={m.group(1)!r} in {RODIN}")
    for name, _, _ in dts_fem:
        child = node_block(connfem, f"{name}: {name} {{")
        st = top_status(child) if child is not None else None
        if st != "disabled":
            flips.append(f"connfem child {name} status={st!r} "
                         f"(must be explicitly disabled)")

    for sym, rel in PINNED_OFF:
        if f"# CONFIG_{sym} is not set" not in configs[rel]:
            flips.append(f"CONFIG_{sym} not pinned off in {rel}")
    for rel, text in configs.items():
        for sym in FLIP_SYMBOLS:
            if re.search(rf"^CONFIG_{sym}=[ym]$", text, re.M):
                flips.append(f"CONFIG_{sym} enabled in {rel}")

    if not flips:
        # Fail-closed state: probe must still refuse and touch nothing.
        if "return -EOPNOTSUPP" not in c_src:
            errors.append("probe no longer refuses with -EOPNOTSUPP "
                          "while nodes/config stay disabled")
        for banned in BANNED_CALLS:
            if banned + "(" in c_src:
                errors.append(f"driver calls {banned}() while "
                              f"fail-closed")
        return errors

    # ---- a flip needs every provider + firmware -------------------------
    scpsys_block = node_block(scpsys, "scpsys: power-controller@1c001000 {")
    providers = {
        "power-domains (scpsys CONN) on consys":
            re.search(r"power-domains\s*=", consys),
        "scpsys controller enabled":
            scpsys_block is not None
            and top_status(scpsys_block) == "okay",
        "clocks on consys": re.search(r"(?<![\w-])clocks\s*=", consys),
        "resets on consys": re.search(r"(?<![\w-])resets\s*=", consys),
        "ANTSEL pinctrl-0 on connfem":
            re.search(r"pinctrl-0\s*=", connfem),
        "firmware-name on consys/wifi/bt":
            any(re.search(r"firmware-name\s*=", b)
                for b in (consys, wifi, bt)),
        "real EMI carveout (memory-region or emi-addr != 0)":
            re.search(r"memory-region\s*=", consys)
            or (emi.get("emi-addr") or 0) != 0,
        "probe beyond validate-and-refuse":
            "return -EOPNOTSUPP" not in c_src,
    }
    missing = [name for name, ok in providers.items() if not ok]
    if missing:
        errors.append("connsys flip without providers/firmware: "
                      + "; ".join(flips)
                      + " | missing: " + "; ".join(missing))
    return errors


def main(argv):
    root = (pathlib.Path(argv[1]) if len(argv) > 1
            else pathlib.Path(__file__).resolve().parents[1])
    errors = check(root)
    if errors:
        for e in errors:
            print(f"FAIL: {e}")
        return 1
    print("PASS: connsys wifi/bt/connfem disabled, 25 reg windows, "
          "EMI/IRQs/FEM consistent, combo/wifi/bt config off, "
          "probe fail-closed (NAO-FLASHABLE, HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
