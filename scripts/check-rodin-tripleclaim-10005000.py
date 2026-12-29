#!/usr/bin/env python3
# Fail closed: MT6899 triple-claim on 0x10005000 (rodin, Linux 7.3).
#
# NAO-FLASHABLE, HW=0.  Three DTS nodes describe the same GPIO window:
#   gpio   gpio@10005000    mediatek,gpio           [0x10005000,+0x1000)
#          (mt6899-gpio-eint.dtsi, nested under &pio; vendor record,
#           no 7.3 driver binds mediatek,gpio)
#   pio    pinctrl@10005000 mediatek,mt6899-pinctrl reg[0] same window
#          (mt6899.dtsi; upstream-shaped owner, but pinctrl-mt6899.c
#           is a validate-and-refuse skeleton: -ENODEV, no ioremap)
#   consys consys@18000000  mediatek,mt6899-consys  reg[2] "GPIO"
#          [0x10005000,+0xa7c), a strict subset (mt6899-connsys.dtsi;
#           mtk-connsys-mt6899.c refuses with -EOPNOTSUPP)
# consys reg[3] "iocfg_rt" [0x11b50000,+0xa04) likewise overlaps pio
# reg[3] "iocfg_rt3" [0x11b50000,+0x1000), so consys+pio together
# double-claim even if the gpio node stays off.
#
# Invariant enforced here: ALL THREE claimants stay status="disabled"
# in their defining file AND in every mt6899-rodin.dts override (a late
# appended &pio/&gpio/&consys flip counts), the reg windows above do
# not drift, no fourth DTS reg tuple overlaps either window, and the
# two skeleton drivers gain no ioremap/request_mem path.  Deleting a
# status property is a flip (absent status means okay) and is rejected.
# Enabling any claimant requires revising this checker in the same
# change that lands its provider/driver proof -- never a lone DTS edit.
#
# Usage: check-rodin-tripleclaim-10005000.py [tree-root]
# Exit 0 = PASS, 1 = FAIL with reasons.
import pathlib
import re
import sys

DTS = "arch/arm64/boot/dts/mediatek"
FILES = {
    "gpio": f"{DTS}/mt6899-gpio-eint.dtsi",
    "pio": f"{DTS}/mt6899.dtsi",
    "consys": f"{DTS}/mt6899-connsys.dtsi",
    "rodin": f"{DTS}/mt6899-rodin.dts",
    "pin_c": "drivers/pinctrl/mediatek/pinctrl-mt6899.c",
    "pin_h": "drivers/pinctrl/mediatek/pinctrl-mt6899.h",
    "con_c": "drivers/misc/mediatek/connectivity/mtk-connsys-mt6899.c",
}
HEADERS = {
    "gpio": "gpio: gpio@10005000 {",
    "pio": "pio: pinctrl@10005000 {",
    "consys": "consys: consys@18000000 {",
}
COMPAT = {
    "gpio": "mediatek,gpio",
    "pio": "mediatek,mt6899-pinctrl",
    "consys": "mediatek,mt6899-consys",
}
# (base, size) windows that must not drift: (file-label, reg index, want)
GPIO_WIN = (0x10005000, 0x1000)
CONSYS_GPIO_WIN = (0x10005000, 0xA7C)
IOCFG_WIN = (0x11B50000, 0x1000)
CONSYS_IOCFG_WIN = (0x11B50000, 0xA04)


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def node_block(text, header):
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
    depth = 0
    for line in block.splitlines():
        if depth == 0:
            m = re.match(r'\s*status\s*=\s*"([^"]+)"\s*;', line)
            if m:
                return m.group(1)
        depth += line.count("{") - line.count("}")
    return None


def regs_of(block):
    return [(int(a, 16), int(s, 16)) for a, s in
            re.findall(r"<0 (0x[0-9a-fA-F]+) 0 (0x[0-9a-fA-F]+)>", block)]


def overlaps(a, b):
    return a[0] < b[0] + b[1] and b[0] < a[0] + a[1]


def check(root):
    errors = []
    raw = {}
    for key, rel in FILES.items():
        p = root / rel
        if not p.is_file():
            errors.append(f"missing file: {rel}")
        else:
            raw[key] = strip_comments(p.read_text())
    if errors:
        return errors

    blocks = {}
    for label in ("gpio", "pio", "consys"):
        blocks[label] = node_block(raw[label], HEADERS[label])
        if blocks[label] is None:
            errors.append(f"{FILES[label]}: node {label} not found")
    if errors:
        return errors

    # ---- exact windows, no drift ------------------------------------
    gpio_regs = regs_of(blocks["gpio"])
    if gpio_regs != [GPIO_WIN]:
        errors.append(f"gpio regs {gpio_regs} != [{GPIO_WIN}]")
    pio_regs = regs_of(blocks["pio"].split("reg-names")[0])
    if len(pio_regs) != 16 or pio_regs[0] != GPIO_WIN \
            or pio_regs[3] != IOCFG_WIN:
        errors.append(f"pio regs drift: n={len(pio_regs)} "
                      f"reg[0]={pio_regs[:1]} reg[3]={pio_regs[3:4]}")
    consys_regs = regs_of(blocks["consys"].split("emi-addr")[0])
    if len(consys_regs) != 25 or consys_regs[2] != CONSYS_GPIO_WIN \
            or consys_regs[3] != CONSYS_IOCFG_WIN:
        errors.append(f"consys regs drift: n={len(consys_regs)} "
                      f"reg[2]={consys_regs[2:3]} reg[3]={consys_regs[3:4]}")
    # the overlaps this lane exists for must still be real arithmetic
    if not (overlaps(GPIO_WIN, CONSYS_GPIO_WIN)
            and CONSYS_GPIO_WIN[0] + CONSYS_GPIO_WIN[1]
            <= GPIO_WIN[0] + GPIO_WIN[1]):
        errors.append("consys GPIO window no longer subset of gpio/pio")
    if not overlaps(IOCFG_WIN, CONSYS_IOCFG_WIN):
        errors.append("consys iocfg_rt no longer overlaps pio iocfg_rt3")

    # ---- no fourth claimant in any mt6899 DTS file ------------------
    dts_dir = root / DTS
    for win, want, name in ((GPIO_WIN, 3, "0x10005000"),
                            (IOCFG_WIN, 2, "0x11b50000")):
        hits = []
        for p in sorted(dts_dir.glob("mt6899*.dts*")):
            for reg in regs_of(strip_comments(p.read_text())):
                if overlaps(reg, win):
                    hits.append(f"{p.name}:{reg[0]:#x}+{reg[1]:#x}")
        if len(hits) != want:
            errors.append(f"{name}: {len(hits)} overlapping reg tuples "
                          f"(expected {want} known claimants): {hits}")

    # ---- all three disabled, defining file + every rodin override ---
    for label in ("gpio", "pio", "consys"):
        if f'compatible = "{COMPAT[label]}"' not in blocks[label]:
            errors.append(f"{label}: compatible {COMPAT[label]} missing")
        st = top_status(blocks[label])
        if st != "disabled":
            errors.append(f"{label}: status={st!r} in {FILES[label]} "
                          f"(flip of triple-claimant without proof)")
        overrides = re.findall(rf"&{label}\s*\{{([^{{}}]*)\}}", raw["rodin"])
        if not overrides:
            errors.append(f"rodin.dts: no &{label} re-disable override")
        for body in overrides:
            m = re.search(r'status\s*=\s*"([^"]+)"\s*;', body)
            if not m or m.group(1) != "disabled":
                errors.append(f"rodin.dts: &{label} override "
                              f"status={m.group(1) if m else None!r} "
                              f"(flip of triple-claimant without proof)")

    # ---- skeleton drivers: no mapping path, terminal refusal --------
    for key, refusal in (("pin_c", "return -ENODEV;"),
                         ("con_c", "return -EOPNOTSUPP;")):
        for call in ("ioremap(", "request_mem_region(",
                     "devm_platform_ioremap_resource("):
            if call in raw[key]:
                errors.append(f"{FILES[key]}: {call} present "
                              f"(claimant driver can map the window)")
        if refusal not in raw[key]:
            errors.append(f"{FILES[key]}: terminal {refusal} missing")
    # Sole allowed occurrence: negated child guard in pin_c
    # (!of_device_is_compatible(child, "mediatek,gpio")), which
    # refuses the vendor record -- opposite of binding it. Strip
    # exactly that one conjunct (same fix as doubleclaim lane2);
    # inverted guard, dead string or real binding still errors.
    pin_c = re.sub(r'!of_device_is_compatible\(child,\s*"mediatek,gpio"\)',
                   "", raw["pin_c"], count=1)
    if '"mediatek,gpio"' in pin_c or '"mediatek,gpio"' in raw["con_c"]:
        errors.append("a claimant driver now binds mediatek,gpio")
    # driver-data tables still name the same bases as the DTS
    if '{ "gpio",\t0x10005000 }' not in raw["pin_h"]:
        errors.append("pinctrl-mt6899.h gpio base drift from DTS")
    if '{ "gpio", 0x10005000, 0xa7c }' not in raw["con_c"]:
        errors.append("mtk-connsys-mt6899.c gpio window drift from DTS")
    return errors


def main():
    root = pathlib.Path(sys.argv[1]).resolve() if len(sys.argv) > 1 \
        else pathlib.Path(__file__).resolve().parent.parent
    errors = check(root)
    for e in errors:
        print("FAIL " + e)
    print(f"{'FAIL' if errors else 'PASS'} triple-claim 0x10005000 "
          f"gpio/pio/consys all disabled, NAO-FLASHABLE HW=0 "
          f"errors={len(errors)}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
