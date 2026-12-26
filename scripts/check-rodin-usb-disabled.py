#!/usr/bin/env python3
# Fail closed: rodin (MT6899) USB is MediaTek MTU3 (gadget/OTG) +
# mtk-xhci (host) + xsphy/tphy, NOT DWC3/DWC2.  Every node in
# mt6899-usb.dtsi must stay status = "disabled", the board DTS must
# repeat that redundantly per label, and rodin-73-usb.config must
# mirror rodin_defconfig exactly (fonte unica) with DWC3/DWC2 off.
# NAO-FLASHABLE, HW=0.
#
# Flip to "okay" is rejected outright in this lane: phys, clocks,
# power-domains, vusb33-supply and usb-role-switch providers are not
# ported/proven on 7.3 yet, so an enabled node would probe
# half-powered or defer forever.  Inventing a provider reference
# (phys/clocks/power-domains/*-supply/usb-role-switch pointing at a
# label with no proven driver) is likewise rejected -- wiring those
# is a later lane with build proof + Deivison's explicit OK.
#
# Usage: check-rodin-usb-disabled.py [--dtsi F] [--fragment F]
#        [--defconfig F] [--board F]   (defaults: in-tree paths)
import argparse
import pathlib
import re
import sys

# label: (node@unit-addr, compatible or None, first reg addr, irq|None)
NODES = {
    "ssusb": ("usb0@11201000",
              '"mediatek,mt6899-mtu3", "mediatek,mtu3"',
              "0x11201000", "697"),
    "usb_host": ("xhci0@11200000", '"mediatek,mtk-xhci"',
                 "0x11200000", "698"),
    "u3phy": ("usb-phy0@11c93000", '"mediatek,xsphy"',
              "0x11c93000", None),
    "u2port0": ("usb2-phy0@11c90000", None, "0x11c90000", None),
    "u3port0": ("usb3-phy0@11c93400", None, "0x11c93400", None),
}
# Providers that must exist (ported + proven) before any "okay".
PREREQS = ("phys", "clocks", "power-domains", "vusb33-supply",
           "usb-role-switch")
# Symbol: value required identically in fragment AND defconfig.
CONFIG = {
    "CONFIG_USB_XHCI_HCD": "y",
    "CONFIG_USB_XHCI_MTK": "m",
    "CONFIG_USB_MTU3": "y",
    "CONFIG_USB_MTU3_DUAL_ROLE": "y",
    "CONFIG_PHY_MTK_TPHY": "y",
    "CONFIG_PHY_MTK_XSPHY": "y",
    "CONFIG_USB_ROLE_SWITCH": "m",
    "CONFIG_TYPEC": "y",
    "CONFIG_USB_DWC3": None,   # rodin is NOT DWC3: must stay off
    "CONFIG_USB_DWC2": None,
}


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def block(code, label):
    """(node-name, body) of `label: name { ... };` brace-matched."""
    m = re.search(rf"\b{label}:\s*([\w@.-]+)\s*\{{", code)
    if not m:
        return None, None
    depth, i = 1, m.end()
    while i < len(code) and depth:
        depth += {"{": 1, "}": -1}.get(code[i], 0)
        i += 1
    return m.group(1), code[m.end():i - 1]


def parse_config(text):
    out = {}
    for line in text.splitlines():
        m = re.match(r"(CONFIG_\w+)=(\S+)$", line.strip())
        if m:
            out[m.group(1)] = m.group(2)
        m = re.match(r"# (CONFIG_\w+) is not set$", line.strip())
        if m:
            out[m.group(1)] = None
    return out


def main():
    root = pathlib.Path(__file__).resolve().parent.parent
    dts = root / "arch/arm64/boot/dts/mediatek"
    cfg = root / "arch/arm64/configs"
    ap = argparse.ArgumentParser()
    ap.add_argument("--dtsi", default=str(dts / "mt6899-usb.dtsi"))
    ap.add_argument("--fragment", default=str(cfg / "rodin-73-usb.config"))
    ap.add_argument("--defconfig", default=str(cfg / "rodin_defconfig"))
    ap.add_argument("--board", default=str(dts / "mt6899-rodin.dts"))
    a = ap.parse_args()
    fails = []
    texts = {}
    for name, path in vars(a).items():
        p = pathlib.Path(path)
        if not p.is_file():
            print(f"FAIL: no such {name}: {p}")
            return 1
        texts[name] = p.read_text()
    code = strip_comments(texts["dtsi"])
    board = strip_comments(texts["board"])

    if re.search(r"dwc[23]", code, re.I):
        fails.append("DWC3/DWC2 in mt6899-usb.dtsi: rodin USB is "
                     "MTU3+mtk-xhci+xsphy, not DWC3")
    if re.search(r"dwc[23]", board, re.I):
        fails.append("DWC3/DWC2 in board DTS")
    if 'maximum-speed = "high-speed";' not in code:
        fails.append('maximum-speed != "high-speed" (no SuperSpeed '
                     "claim without phy/clocks proof)")
    if 'dr_mode = "otg";' not in code:
        fails.append('dr_mode != "otg"')

    for label, (node, compat, reg, irq) in NODES.items():
        name, body = block(code, label)
        if body is None:
            fails.append(f"{label}: node missing")
            continue
        if name != node:
            fails.append(f"{label}: node {name} != {node} "
                         "(unit-address must equal first reg)")
        if compat and f"compatible = {compat};" not in body:
            fails.append(f"{label}: compatible != {compat}")
        if not re.search(rf"reg = <0 {reg} 0 0x[0-9a-f]+>", body):
            fails.append(f"{label}: first reg != {reg}")
        if irq and f"interrupts = <0 {irq} 4>;" not in body:
            fails.append(f"{label}: interrupts != <0 {irq} 4>")
        st = re.findall(r'status = "([^"]+)";', body)
        # ssusb/u3phy bodies contain child nodes with own status;
        # only the first (own) status counts here, children are
        # checked under their own labels.
        own = st[:1]
        if own != ["disabled"]:
            missing = [p for p in PREREQS
                       if not re.search(rf"\b{re.escape(p)}\s*=", body)]
            fails.append(
                f"{label}: status {own}, checker exige disabled; "
                f"flip okay sem provider provado (faltam: "
                f"{', '.join(missing) or 'prova HW/build'})")
        for prop in PREREQS + ("phy-names", "clock-names"):
            if re.search(rf"(?<![\w-]){re.escape(prop)}\s*=", body):
                fails.append(f"{label}: {prop} reference present "
                             "while disabled: provider nao provado/"
                             "inventado nesta lane")
    statuses = re.findall(r'status = "([^"]+)";', code)
    if statuses != ["disabled"] * len(NODES):
        fails.append(f"status values {statuses}, want exactly "
                     f"{len(NODES)}x disabled")

    if '#include "mt6899-usb.dtsi"' not in texts["board"]:
        fails.append("board DTS does not include mt6899-usb.dtsi")
    for label in NODES:
        if not re.search(rf"&{label}\s*\{{\s*status = \"disabled\";"
                         r"\s*\};", board):
            fails.append(f"board: &{label} redundant disabled "
                         "override missing (or flipped okay)")

    frag = parse_config(texts["fragment"])
    defc = parse_config(texts["defconfig"])
    if frag.get("CONFIG_USB") != "y":
        fails.append("fragment: CONFIG_USB != y")
    for sym, want in CONFIG.items():
        for where, conf in (("fragment", frag), ("defconfig", defc)):
            if sym not in conf:
                fails.append(f"{where}: {sym} absent, want "
                             f"{'off' if want is None else want}")
            elif conf[sym] != want:
                fails.append(f"{where}: {sym}={conf[sym]}, want "
                             f"{'off (not DWC3)' if want is None else want}")
        if frag.get(sym) != defc.get(sym):
            fails.append(f"mirror break: {sym} fragment="
                         f"{frag.get(sym)} defconfig={defc.get(sym)}")

    for f in fails:
        print(f"FAIL: {f}")
    if fails:
        return 1
    print(f"verify OK: USB MTU3+mtk-xhci+xsphy {len(NODES)}/"
          f"{len(NODES)} nodes disabled, DWC3/DWC2 off, "
          "fragment==defconfig, board overrides present "
          "(NAO-FLASHABLE, HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
