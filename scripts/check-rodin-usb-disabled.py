#!/usr/bin/env python3
# Fail closed: rodin (MT6899) USB is MediaTek MTU3 (gadget/OTG) +
# mtk-xhci (host) + xsphy/tphy, NOT DWC3/DWC2/CDNS/MUSB/CHIPIDEA.
# mt6899-usb.dtsi must stay status = "disabled", the board DTS must
# repeat that redundantly per label, and rodin-73-usb.config must
# mirror rodin_defconfig exactly (fonte unica), estrangeiros off.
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
# Hardened (lane27): comment stripping is string-aware (a "/*"
# inside a string cannot hide a later status), status matching is
# whitespace-flexible, each node has an exact property allowlist
# and exact reg/reg-names/interrupts/cells, direct children are
# exact, the board must contain exactly one &label block per USB
# label (a second block wins the DTS merge) with no
# /delete-property/ or /delete-node/ on them, the #include must
# survive comment stripping, and every arch/arm64/configs file is
# scanned: no CONFIG_USB_{DWC2/3,CDNS*,MUSB*,CHIPIDEA*} on, no
# mirrored symbol may diverge in another fragment, and duplicate
# definitions of a gated symbol are rejected (last-wins hiding).
#
# Lane1756: sibling mt6899*.dtsi included by the board AFTER
# mt6899-usb.dtsi could add phys/clocks/supply or flip status on a
# USB label; the board pin only re-pins status, so any &label ref
# outside usb.dtsi/board is rejected (--dts-dir scan).
#
# Usage: check-rodin-usb-disabled.py [--dtsi F] [--fragment F]
#        [--defconfig F] [--board F] [--configs-dir D] [--dts-dir D]
#        (defaults: in-tree paths)
import argparse
import pathlib
import re
import sys

# label: (node@unit-addr, compatible or None, reg tuples, irq|None,
#         reg-names or None, direct child labels, extra own props)
NODES = {
    "ssusb": ("usb0@11201000",
              '"mediatek,mt6899-mtu3", "mediatek,mtu3"',
              (("0x11201000", "0x2e00"), ("0x11203e00", "0x0100")),
              "697", '"mac", "ippc"', ("usb_host",),
              ("#address-cells = <2>;", "#size-cells = <2>;",
               "ranges;", 'dr_mode = "otg";',
               'maximum-speed = "high-speed";')),
    "usb_host": ("xhci0@11200000", '"mediatek,mtk-xhci"',
                 (("0x11200000", "0x1000"),), "698", '"mac"', (), ()),
    "u3phy": ("xs-phy@11c93000",
              '"mediatek,mt6899-xsphy", "mediatek,xsphy"',
              (("0x11c93000", "0x200"),), None, None,
              ("u2port0", "u3port0"),
              ("#address-cells = <2>;", "#size-cells = <2>;",
               "ranges;")),
    "u2port0": ("usb-phy@11c90000", None,
                (("0x11c90000", "0x400"),), None, None, (),
                ("#phy-cells = <1>;",)),
    "u3port0": ("usb-phy@11c93400", None,
                (("0x11c93400", "0x500"),), None, None, (),
                ("#phy-cells = <1>;",)),
}
# Providers that must exist (ported + proven) before any "okay".
PREREQS = ("phys", "clocks", "power-domains", "vusb33-supply",
           "usb-role-switch")
# Lane1797: gadget/configfs/roles (USB_GADGET/CONFIGFS+13 funcs/
# MASS_STORAGE/TYPEC_TCPM/TCPCI/UCSI) eram =y/m no defconfig fora
# do mirror -- F_PRINTER/G_ETHER/F_HID=m em outro fragmento passava.
# Superficie exata abaixo; desconhecido da familia ligado = FAIL.
# Symbol: value required identically in fragment AND defconfig,
# and in any other config file that mentions it.
CONFIG = {
    "CONFIG_USB_XHCI_HCD": "y",
    "CONFIG_USB_XHCI_MTK": "m",
    "CONFIG_USB_XHCI_SIDEBAND": "y",  # onda2/3: era defconfig-only
    "CONFIG_USB_MTU3": "y",
    "CONFIG_USB_MTU3_DUAL_ROLE": "y",
    "CONFIG_PHY_MTK_TPHY": "y",
    "CONFIG_PHY_MTK_XSPHY": "y",
    "CONFIG_USB_ROLE_SWITCH": "m",
    "CONFIG_TYPEC": "y",
    "CONFIG_USB_GADGET": "y",
    "CONFIG_USB_CONFIGFS": "y",
    "CONFIG_USB_CONFIGFS_SERIAL": "y",
    "CONFIG_USB_CONFIGFS_ACM": "y",
    "CONFIG_USB_CONFIGFS_OBEX": "y",
    "CONFIG_USB_CONFIGFS_NCM": "y",
    "CONFIG_USB_CONFIGFS_ECM": "y",
    "CONFIG_USB_CONFIGFS_ECM_SUBSET": "y",
    "CONFIG_USB_CONFIGFS_RNDIS": "y",
    "CONFIG_USB_CONFIGFS_EEM": "y",
    "CONFIG_USB_CONFIGFS_MASS_STORAGE": "y",
    "CONFIG_USB_CONFIGFS_F_FS": "y",
    "CONFIG_USB_CONFIGFS_F_UAC2": None,
    "CONFIG_USB_CONFIGFS_F_MIDI": None,
    "CONFIG_USB_CONFIGFS_F_HID": "y",
    "CONFIG_USB_MASS_STORAGE": "m",
    # Lane 07-usb-gadget: cadeia configfs adb/mtp select-
    # forced (USB_CONFIGFS->LIBCOMPOSITE->CONFIGFS_FS;
    # CONFIGFS_F_FS->F_FS) sem pin/gate: CONFIGFS_FS e
    # LIBCOMPOSITE escapam do GADGET_SYM e F_FS off/=m
    # explicito passava verde. Pin =y espelhado.
    "CONFIG_CONFIGFS_FS": "y",
    "CONFIG_USB_LIBCOMPOSITE": "y",
    "CONFIG_USB_F_FS": "y",
    "CONFIG_TYPEC_TCPM": None,
    "CONFIG_TYPEC_TCPCI": None,
    "CONFIG_TYPEC_UCSI": None,
    # Onda2/3: provider/mux Type-C estrangeiro, sem no/provider
    # provado; offs ja no defconfig, agora espelhados+gateados.
    "CONFIG_TYPEC_RT1711H": None,
    "CONFIG_TYPEC_MT6360": None,
    "CONFIG_TYPEC_TCPCI_MAXIM": None,
    "CONFIG_TYPEC_FUSB302": None,
    "CONFIG_TYPEC_TPS6598X": None,
    "CONFIG_TYPEC_HD3SS3220": None,
    "CONFIG_TYPEC_MUX_FSA4480": None,
    "CONFIG_TYPEC_MUX_GPIO_SBU": None,
    "CONFIG_TYPEC_MUX_IT5205": None,
    "CONFIG_TYPEC_MUX_NB7VPQ904M": None,
    "CONFIG_TYPEC_MUX_PS883X": None,
    "CONFIG_TYPEC_MUX_PTN36502": None,
    "CONFIG_TYPEC_MUX_WCD939X_USBSS": None,
    "CONFIG_TYPEC_DP_ALTMODE": None,
    "CONFIG_USB_DWC3": None,   # rodin is NOT DWC3: must stay off
    "CONFIG_USB_DWC2": None,
    # HID/input-USB (lane1810): default y no Kconfig 7.3.11, omitidos
    # do savedefconfig; USB_HID/HID_GENERIC off nao derrubava nenhum
    # HID_* especializado (dependem so de HID) e passava verde com
    # teclado/mouse USB mortos. Espelho fragmento<->defconfig e
    # divergencia em qualquer outro .config sao FAIL.
    "CONFIG_INPUT": "y",
    "CONFIG_HID_SUPPORT": "y",
    "CONFIG_HID": "y",
    "CONFIG_HID_GENERIC": "y",
    "CONFIG_USB_HID": "y",
    # USB serial/ACM estrangeiros: sem dongle/modem provado.
    "CONFIG_USB_ACM": None,
    "CONFIG_USB_SERIAL": None,
    "CONFIG_USB_SERIAL_CP210X": None,
    "CONFIG_USB_SERIAL_FTDI_SIO": None,
    "CONFIG_USB_SERIAL_OPTION": None,
    # Host estrangeiro do seed GKI: sem no no MT6899 (host e
    # mtk-xhci); off em fragmento/defconfig/todo configs/.
    "CONFIG_USB_XHCI_PCI_RENESAS": None,
    "CONFIG_USB_EHCI_HCD": None,
    "CONFIG_USB_EHCI_HCD_PLATFORM": None,
    "CONFIG_USB_OHCI_HCD": None,
    "CONFIG_USB_OHCI_HCD_PLATFORM": None,
    "CONFIG_USB_ISP1760": None,
    "CONFIG_USB_CDNS_SUPPORT": None,  # dual-role estrangeiro
    "CONFIG_USB_CDNS3": None,
    "CONFIG_USB_MUSB_HDRC": None,
    "CONFIG_USB_CHIPIDEA": None,
    # Lane1881: PHY/Type-C estrangeiro residual, sem no DTS.
    "CONFIG_PHY_CAN_TRANSCEIVER": None,
    "CONFIG_PHY_NXP_PTN3222": None,
    "CONFIG_PHY_MTK_HDMI": None,
    "CONFIG_PHY_MTK_DP": None,
    "CONFIG_EXTCON_PTN5150": None,
    "CONFIG_EXTCON_USBC_CROS_EC": None,
    # extcon estrangeiro sem no/provider (lane1896): off fail-closed
    "CONFIG_EXTCON_USB_GPIO": None,
    # Phy/role estrangeiro (lane 03-usb 1149): PHY_QCOM_USB_HS ja
    # era off no defconfig sem pin/gate; USB_OTG e o choice
    # MTU3_HOST/GADGET (role fixo, sem dual-role) nem existiam --
    # ligar qualquer um em fragmento/defconfig passava verde.
    "CONFIG_PHY_QCOM_USB_HS": None,
    "CONFIG_USB_OTG": None,
    "CONFIG_USB_MTU3_HOST": None,
    "CONFIG_USB_MTU3_GADGET": None,
}
STATUS = re.compile(r'status\s*=\s*"([^"]*)"\s*;')
EXTCON_SYM = re.compile(r"CONFIG_EXTCON_\w+")  # provider; classe isenta
# Onda2/3: familia Type-C inteira off (so CONFIG_TYPEC=y, sem
# sufixo, escapa deste regex); provider inventado = FAIL.
TYPEC_SYM = re.compile(r"CONFIG_TYPEC_\w+")
FOREIGN_SYM = re.compile(r"CONFIG_USB_(?:DWC[23]|CDNS|MUSB|CHIPIDEA)\w*")
SERIAL_SYM = re.compile(r"CONFIG_USB_(?:SERIAL(?:_\w+)?|ACM)")
# Gadget surface allowlist is CONFIG itself; anything else in
# these families turned on anywhere is an unreviewed function.
GADGET_SYM = re.compile(
    r"CONFIG_USB_(?:GADGET|CONFIGFS|F|G)(?:_\w+)?")
# Phy USB estrangeiro + role fixo/OTG: familia inteira off (so
# PHY_MTK_TPHY/XSPHY + MTU3_DUAL_ROLE + ROLE_SWITCH=m no mirror).
# PHY generico nao entra: PHY_MTK_PCIE/MIPI_DSI sao de outras
# celulas; o recorte e PHY_*USB* + USB_OTG* + MTU3_HOST/GADGET.
ROLE_PHY_SYM = re.compile(
    r"CONFIG_(?:PHY_\w*USB\w*|USB_OTG\w*|USB_MTU3_(?:HOST|GADGET))")


def strip_comments(text):
    """Remove /* */ and // comments, never inside a string."""
    out, i, n = [], 0, len(text)
    while i < n:
        c = text[i]
        if c == '"':
            j = i + 1
            while j < n and text[j] != '"':
                j += 2 if text[j] == "\\" else 1
            out.append(text[i:j + 1])
            i = j + 1
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            i = n if j < 0 else j + 2
            out.append(" ")
        elif text.startswith("//", i):
            j = text.find("\n", i)
            i = n if j < 0 else j
        else:
            out.append(c)
            i += 1
    return "".join(out)


def block(code, label):
    """(node-name, body) of `label: name { ... };` brace-matched."""
    m = re.search(rf"\b{label}:\s*([\w@.-]+)\s*{{", code)
    if not m:
        return None, None
    depth, i = 1, m.end()
    while i < len(code) and depth:
        depth += {"{": 1, "}": -1}.get(code[i], 0)
        i += 1
    return m.group(1), code[m.end():i - 1]


def split_own(body):
    """(own top-level text, [(child-label|None, child-name), ...])."""
    own, children, i, n = [], [], 0, len(body)
    while i < n:
        m = re.compile(
            r"(?:(\w+):\s*)?([\w@#.-]+)\s*\{").match(body, i)
        if m:
            depth, j = 1, m.end()
            while j < n and depth:
                depth += {"{": 1, "}": -1}.get(body[j], 0)
                j += 1
            children.append((m.group(1), m.group(2)))
            own.append(" ")
            i = j + (1 if j < n and body[j] == ";" else 0)
        else:
            own.append(body[i])
            i += 1
    return "".join(own), children


def prop_names(own):
    # Segment by ';' so a property sharing a line with another
    # (dr_mode = "otg"; vbus-supply = <&x>;) is still counted.
    names = []
    for seg in own.split(";"):
        m = re.match(r"\s*(#?[\w-]+)\s*(?:=|$)", seg)
        if m:
            names.append(m.group(1))
    return names


def parse_config(text):
    """({symbol: value|None}, [duplicate gated symbols])."""
    out, dups = {}, []
    for line in text.splitlines():
        line = line.strip()
        m = re.match(r"(CONFIG_\w+)=(\S+)$", line)
        if m:
            sym, val = m.group(1), m.group(2)
        else:
            m = re.match(r"# (CONFIG_\w+) is not set$", line)
            if not m:
                continue
            sym, val = m.group(1), None
        # Onda2/3: era DWC_SYM (inexistente) -- duplicata fora de
        # CONFIG caia em NameError em vez de FAIL nomeado.
        # SERIAL/EXTCON fora de CONFIG (ex. SERIAL_CH341,
        # EXTCON_GPIO) escapavam: =y depois off (last-wins)
        # passava verde sem duplicate nomeado.
        if sym in out and (sym in CONFIG or sym == "CONFIG_USB"
                           or FOREIGN_SYM.fullmatch(sym)
                           or SERIAL_SYM.fullmatch(sym)
                           or EXTCON_SYM.fullmatch(sym)
                           or TYPEC_SYM.fullmatch(sym)
                           or GADGET_SYM.fullmatch(sym)
                           or ROLE_PHY_SYM.fullmatch(sym)):
            dups.append(sym)
        out[sym] = val
    return out, dups


def main():
    root = pathlib.Path(__file__).resolve().parent.parent
    dts = root / "arch/arm64/boot/dts/mediatek"
    cfg = root / "arch/arm64/configs"
    ap = argparse.ArgumentParser()
    ap.add_argument("--dtsi", default=str(dts / "mt6899-usb.dtsi"))
    ap.add_argument("--fragment",
                    default=str(cfg / "rodin-73-usb.config"))
    ap.add_argument("--defconfig",
                    default=str(cfg / "rodin_defconfig"))
    ap.add_argument("--board", default=str(dts / "mt6899-rodin.dts"))
    ap.add_argument("--configs-dir", default=str(cfg))
    ap.add_argument("--dts-dir", default=str(dts))
    a = ap.parse_args()
    fails = []
    texts = {}
    for name in ("dtsi", "fragment", "defconfig", "board"):
        p = pathlib.Path(getattr(a, name))
        if not p.is_file():
            print(f"FAIL: no such {name}: {p}")
            return 1
        texts[name] = p.read_text()
    code = strip_comments(texts["dtsi"])
    board = strip_comments(texts["board"])

    if re.search(r"dwc[23]|cdns3|musb|chipidea", code, re.I):
        fails.append("USB estrangeiro em mt6899-usb.dtsi: rodin USB is "
                     "MTU3+mtk-xhci+xsphy, not DWC3")
    if re.search(r"dwc[23]|cdns3|musb|chipidea", board, re.I):
        fails.append("USB estrangeiro in board DTS")
    for tok in ("extcon", "ptn5150", "ptn3222", "cros-ec",
                "usb-gpio", "can-transceiver"):
        if tok in code.lower() or tok in board.lower():
            fails.append(f"{tok} in USB DTS: extcon estrangeiro "
                         "sem provider provado (lane1896)")
    for tok in ("/delete-property/", "/delete-node/"):
        if tok in code:
            fails.append(f"{tok} in mt6899-usb.dtsi")
    labels = re.findall(r"\b(\w+):\s*[\w@.-]+\s*\{", code)
    if sorted(labels) != sorted(NODES):
        fails.append(f"dtsi labels {sorted(labels)}, want exactly "
                     f"{sorted(NODES)} (extra/duplicate node)")
    for prop in ("dr_mode", "maximum-speed"):
        if len(re.findall(rf"(?<![\w-]){prop}\s*=", code)) != 1:
            fails.append(f"{prop}: want exactly one, in ssusb")

    for label, spec in NODES.items():
        node, compat, regs, irq, reg_names, kids, extra = spec
        name, body = block(code, label)
        if body is None:
            fails.append(f"{label}: node missing")
            continue
        if name != node:
            fails.append(f"{label}: node {name} != {node} "
                         "(unit-address must equal first reg)")
        own, children = split_own(body)
        if [c[0] for c in children] != list(kids):
            fails.append(f"{label}: children {children}, "
                         f"want labels {list(kids)}")
        want_props = {"reg", "status"}
        if compat:
            want_props.add("compatible")
            if f"compatible = {compat};" not in own:
                fails.append(f"{label}: compatible != {compat}")
        m = re.search(r"reg\s*=\s*([^;]+);", own)
        got = re.findall(r"<0 (0x[0-9a-f]+) 0 (0x[0-9a-f]+)>",
                         m.group(1)) if m else []
        if got != list(regs):
            fails.append(f"{label}: reg {got} != {list(regs)} "
                         "(addr+size exact, unit-address)")
        if reg_names:
            want_props.add("reg-names")
            if f"reg-names = {reg_names};" not in own:
                fails.append(f"{label}: reg-names != {reg_names}")
        if irq:
            want_props.add("interrupts")
            if f"interrupts = <0 {irq} 4>;" not in own:
                fails.append(f"{label}: interrupts != <0 {irq} 4>")
        for prop in extra:
            want_props.add(prop.split()[0].rstrip(";"))
            if prop not in own:
                fails.append(f"{label}: missing {prop}")
        if set(prop_names(own)) != want_props:
            fails.append(
                f"{label}: props {sorted(set(prop_names(own)))}, "
                f"want exactly {sorted(want_props)} (provider/"
                "invented reference while disabled)")
        # Onda2/3: DTS merge e last-wins; 2o reg/compatible/
        # interrupts divergente passava (set + 1a ocorrencia).
        names = prop_names(own)
        for prop in sorted(set(names)):
            if names.count(prop) > 1:
                fails.append(
                    f"{label}: duplicate prop {prop} x"
                    f"{names.count(prop)} (last-wins esconde "
                    "reg/compatible divergente)")
        own_status = STATUS.findall(own)
        if own_status != ["disabled"]:
            missing = [p for p in PREREQS
                       if not re.search(rf"\b{re.escape(p)}\s*=", body)]
            fails.append(
                f"{label}: status {own_status}, checker exige "
                f"disabled; flip okay sem provider provado "
                f"(faltam: {', '.join(missing) or 'prova HW/build'})")
    statuses = STATUS.findall(code)
    if statuses != ["disabled"] * len(NODES):
        fails.append(f"status values {statuses}, want exactly "
                     f"{len(NODES)}x disabled")
    if len(re.findall(r"(?<![\w-])status\b", code)) != len(statuses):
        fails.append("status token not in status = \"...\"; form")

    if len(re.findall(r'(?m)^#include "mt6899-usb\.dtsi"$',
                      board)) != 1:
        fails.append("board DTS does not include mt6899-usb.dtsi "
                     "(exactly once, outside comments)")
    for label in NODES:
        refs = re.findall(rf"&{label}\b", board)
        pins = re.findall(
            rf'&{label}\s*\{{\s*status\s*=\s*"disabled"\s*;\s*\}};',
            board)
        if len(refs) != 1 or len(pins) != 1:
            fails.append(f"board: &{label} refs={len(refs)} "
                         f"disabled-pins={len(pins)}, want 1/1 "
                         "(2nd block/delete/flip wins DTS merge)")

    frag, frag_dups = parse_config(texts["fragment"])
    defc, defc_dups = parse_config(texts["defconfig"])
    for where, dups in (("fragment", frag_dups),
                        ("defconfig", defc_dups)):
        for sym in dups:
            fails.append(f"{where}: duplicate {sym} (last-wins)")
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
    for where, conf in (("fragment", frag), ("defconfig", defc)):
        for sym, val in conf.items():
            if (GADGET_SYM.fullmatch(sym) and sym not in CONFIG
                    and val is not None):
                fails.append(f"{where}: {sym}={val}, gadget/"
                             "configfs fora da superficie exata "
                             "espelhada (lane1797)")
            if SERIAL_SYM.fullmatch(sym) and val is not None:
                fails.append(f"{where}: {sym}={val}, USB serial/ACM "
                             "estrangeiro off (sem dongle provado)")
            if FOREIGN_SYM.fullmatch(sym) and val is not None:
                fails.append(f"{where}: {sym}={val}, USB estrangeiro "
                             "family must stay off (MTU3 only)")
            if EXTCON_SYM.fullmatch(sym) and val is not None:
                fails.append(f"{where}: {sym}={val}, extcon "
                             "provider family must stay off")
            if TYPEC_SYM.fullmatch(sym) and val is not None:
                fails.append(f"{where}: {sym}={val}, Type-C "
                             "provider/mux estrangeiro off "
                             "(onda2/3, sem provider provado)")
            if (ROLE_PHY_SYM.fullmatch(sym) and sym not in CONFIG
                    and val is not None):
                fails.append(f"{where}: {sym}={val}, phy USB/"
                             "role fixo estrangeiro off "
                             "(lane 03-usb 1149)")

    ddir = pathlib.Path(a.dts_dir)
    if not ddir.is_dir():
        fails.append(f"dts-dir missing: {ddir}")
    else:
        for p in sorted(ddir.glob("mt6899*.dts*")):
            if p.name in ("mt6899-usb.dtsi", "mt6899-rodin.dts"):
                continue
            sib = strip_comments(p.read_text())
            for label in NODES:
                if re.search(rf"&{label}\b", sib):
                    fails.append(
                        f"{p.name}: &{label} override fora de "
                        "usb.dtsi/board (provider/flip escondido)")
            if re.search(r"dwc[23]", sib, re.I):
                fails.append(f"{p.name}: DWC3/DWC2 em dtsi irmao")

    cdir = pathlib.Path(a.configs_dir)
    if not cdir.is_dir():
        fails.append(f"configs-dir missing: {cdir}")
    else:
        for p in sorted(cdir.glob("*.config")) + \
                [cdir / "rodin_defconfig"]:
            if not p.is_file():
                continue
            conf, dups = parse_config(p.read_text())
            for sym in dups:
                fails.append(f"{p.name}: duplicate {sym}")
            for sym, val in conf.items():
                if FOREIGN_SYM.fullmatch(sym) and val is not None:
                    fails.append(f"{p.name}: {sym}={val}, USB "
                                 "estrangeiro off em todo config")
                elif SERIAL_SYM.fullmatch(sym) and val is not None:
                    fails.append(f"{p.name}: {sym}={val}, USB "
                                 "serial/ACM off em todo config")
                elif EXTCON_SYM.fullmatch(sym) and val is not None:
                    fails.append(f"{p.name}: {sym}={val}, extcon "
                                 "provider off em todo config")
                elif TYPEC_SYM.fullmatch(sym) and val is not None:
                    fails.append(f"{p.name}: {sym}={val}, Type-C "
                                 "provider/mux off em todo "
                                 "config (onda2/3)")
                elif sym in CONFIG and val != CONFIG[sym]:
                    fails.append(f"{p.name}: {sym}={val}, want "
                                 f"{CONFIG[sym]} (mirror)")
                elif (GADGET_SYM.fullmatch(sym)
                        and sym not in CONFIG and val is not None):
                    fails.append(f"{p.name}: {sym}={val}, gadget/"
                                 "configfs fora da superficie "
                                 "exata espelhada (lane1797)")
                elif (ROLE_PHY_SYM.fullmatch(sym)
                        and sym not in CONFIG and val is not None):
                    fails.append(f"{p.name}: {sym}={val}, phy USB/"
                                 "role fixo estrangeiro off em "
                                 "todo config (lane 03-usb 1149)")

    for f in fails:
        print(f"FAIL: {f}")
    if fails:
        return 1
    print(f"verify OK: USB MTU3+mtk-xhci+xsphy {len(NODES)}/"
          f"{len(NODES)} nodes disabled, DWC3/DWC2 off, foreign-host off, "
          "CDNS/MUSB/CHIPIDEA off, USB serial/ACM estrangeiros off, "
          "fragment==defconfig, board overrides present "
          "(NAO-FLASHABLE, HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
