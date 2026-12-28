#!/usr/bin/env python3
"""Fail-closed: USB (mtu3/mtk-xhci/xsphy) bindings vs DTS.

NAO-FLASHABLE, HW=0. So USB: UFS ja tem binding proprio na
main (mediatek,mt6899-ufs/ufsphy/ufscfg + checker dedicado),
fora desta lane p/ nao duplicar (double-count). Any missing schema/node/
property, unknown property, wrong compatible/reg/irq, a status
other than "disabled", a provider reference on a disabled node,
or a schema whose okay-gate is missing is an error (exit 1).
No silent pass: unparseable YAML/DTS also fails. The core
validate() takes in-memory texts so tests mutate without
touching the tree.
"""
import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:  # fail closed, never skip validation
    print("FAIL: PyYAML unavailable, cannot validate bindings")
    sys.exit(1)

B = "Documentation/devicetree/bindings"
DTS = "arch/arm64/boot/dts/mediatek"
USB_DTSI = f"{DTS}/mt6899-usb.dtsi"

# schema rel -> (compatibles, exact properties, required, okay-gate)
SCHEMAS = {
    f"{B}/usb/mediatek,mt6899-mtu3.yaml": (
        ["mediatek,mt6899-mtu3", "mediatek,mtu3"],
        {"compatible", "reg", "reg-names", "interrupts",
         "#address-cells", "#size-cells", "ranges", "dr_mode",
         "maximum-speed", "clocks", "clock-names", "phys",
         "phy-names", "power-domains", "vbus-supply",
         "usb-role-switch", "status"},
        {"compatible", "reg", "reg-names", "interrupts",
         "#address-cells", "#size-cells", "ranges", "dr_mode",
         "maximum-speed", "status"},
        {"clocks", "clock-names", "phys", "phy-names",
         "power-domains", "vbus-supply", "usb-role-switch"}),
    f"{B}/usb/mediatek,mt6899-xhci.yaml": (
        ["mediatek,mtk-xhci"],
        {"compatible", "reg", "reg-names", "interrupts", "clocks",
         "clock-names", "phys", "phy-names", "power-domains",
         "status"},
        {"compatible", "reg", "reg-names", "interrupts", "status"},
        {"clocks", "clock-names", "phys", "phy-names",
         "power-domains"}),
    f"{B}/phy/mediatek,mt6899-xsphy.yaml": (
        ["mediatek,mt6899-xsphy", "mediatek,xsphy"],
        {"compatible", "reg", "#address-cells", "#size-cells",
         "ranges", "clocks", "clock-names", "power-domains",
         "vusb33-supply", "status"},
        {"compatible", "reg", "#address-cells", "#size-cells",
         "ranges", "status"},
        {"clocks", "clock-names", "power-domains",
         "vusb33-supply"}),
}

# schema rel -> {patternProperties pattern: child node names in
# mt6899-usb.dtsi it must match}.  Lane noite-0453/05: patterns
# were ^xhci@ / ^usb[23]-phy@, matching NO real child
# (xhci0@11200000, usb2-phy0@11c90000, usb3-phy0@11c93400), so
# unevaluatedProperties:false rejected the real DTS/example
# under dt-validate while this checker (which never looked at
# patternProperties) stayed green.  Exact patterns + a fullmatch
# against every real child name, fail-closed.
CHILD_PATTERNS = {
    f"{B}/usb/mediatek,mt6899-mtu3.yaml": {
        "^xhci0@[0-9a-f]+$": ["xhci0@11200000"]},
    f"{B}/usb/mediatek,mt6899-xhci.yaml": {},
    f"{B}/phy/mediatek,mt6899-xsphy.yaml": {
        "^usb-phy@[0-9a-f]+$": ["usb-phy@11c90000",
                                     "usb-phy@11c93400"]},
}

# label -> (dtsi, compatible string, reg pairs, gic_spis, exact props)
NODES = {
    "ssusb": (USB_DTSI, '"mediatek,mt6899-mtu3", "mediatek,mtu3"',
              [(0x11201000, 0x2E00), (0x11203E00, 0x100)], [697],
              {"compatible", "reg", "reg-names", "interrupts",
               "#address-cells", "#size-cells", "ranges", "dr_mode",
               "maximum-speed", "status"}),
    "usb_host": (USB_DTSI, '"mediatek,mtk-xhci"',
                 [(0x11200000, 0x1000)], [698],
                 {"compatible", "reg", "reg-names", "interrupts",
                  "status"}),
    "u3phy": (USB_DTSI,
              '"mediatek,mt6899-xsphy", "mediatek,xsphy"',
              [(0x11C93000, 0x200)], [],
              {"compatible", "reg", "#address-cells", "#size-cells",
               "ranges", "status"}),
    "u2port0": (USB_DTSI, None, [(0x11C90000, 0x400)], [],
                {"reg", "#phy-cells", "status"}),
    "u3port0": (USB_DTSI, None, [(0x11C93400, 0x500)], [],
                {"reg", "#phy-cells", "status"}),
}


def strip_comments(t):
    t = re.sub(r"/\*.*?\*/", lambda m: "\n" * m.group(0).count("\n"),
               t, flags=re.S)
    return re.sub(r"//[^\n]*", "", t)


def node_block(text, label):
    hits = list(re.finditer(
        rf"(?m)^\s*{re.escape(label)}:\s*[\w@.,-]+\s*{{", text))
    if len(hits) != 1:
        return len(hits), ""
    i, depth = hits[0].end(), 1
    while i < len(text) and depth:
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        i += 1
    return 1, text[hits[0].end():i - 1] if depth == 0 else ""


def props(body):
    """Top-level props only; child node bodies are dropped.
    Duplicate top-level props are reported, never last-wins."""
    out, dups, depth, buf = {}, [], 0, ""
    for raw in body.splitlines():
        line = raw.strip()
        if depth == 0:
            buf = f"{buf} {line}".strip() if buf else line
            if buf.endswith("{"):
                buf, depth = "", 1
                continue
            if not buf.endswith(";"):
                continue
            stmt, buf = buf[:-1], ""
            if "=" in stmt:
                k, v = stmt.split("=", 1)
                k, v = k.strip(), re.sub(r"\s+", " ", v.strip())
            elif stmt:
                k, v = stmt, ""
            else:
                continue
            if k in out:
                dups.append(k)
            out[k] = v
        else:
            depth += line.count("{") - line.count("}")
    return out, dups


def cells(value):
    return [int(x, 0) for x in re.findall(r"0x[0-9a-fA-F]+|\d+", value)]


def schema_compats(doc):
    c = (doc.get("properties") or {}).get("compatible") or {}
    if "const" in c:
        return [c["const"]]
    out = []
    for item in c.get("items") or []:
        if "const" in item:
            out.append(item["const"])
        out += item.get("enum") or []
    return out


def gate_sets(doc):
    """(okay-required, disabled-forbidden) from the allOf gate."""
    okay, forbidden = set(), set()
    for rule in doc.get("allOf") or []:
        cond = ((rule.get("if") or {}).get("properties") or {})
        status = (cond.get("status") or {}).get("const")
        if status == "okay":
            okay = set((rule.get("then") or {}).get("required") or [])
        elif status == "disabled":
            for sub in ((rule.get("then") or {}).get("not") or {}
                        ).get("anyOf") or []:
                forbidden |= set(sub.get("required") or [])
    return okay, forbidden


def check_schema(rel, text, errs):
    want_compat, want_props, want_req, want_gate = SCHEMAS[rel]
    try:
        doc = yaml.safe_load(text)
    except Exception as e:  # noqa: BLE001 - any parse failure is FAIL
        errs.append(f"{rel}: unparseable YAML: {e}")
        return
    if not isinstance(doc, dict):
        errs.append(f"{rel}: not a mapping")
        return
    if doc.get("$id", "").split("/")[-1] != Path(rel).name + "#":
        errs.append(f"{rel}: $id does not name this file")
    if doc.get("unevaluatedProperties") is not False:
        errs.append(f"{rel}: unevaluatedProperties must be false")
    if "additionalProperties" in doc:
        errs.append(f"{rel}: additionalProperties breaks allOf gate")
    got = set((doc.get("properties") or {}).keys())
    if got != want_props:
        errs.append(f"{rel}: properties {sorted(got)} != "
                    f"{sorted(want_props)}")
    if schema_compats(doc) != want_compat:
        errs.append(f"{rel}: compatible {schema_compats(doc)} != "
                    f"{want_compat} (exact vendor value, no invention)")
    if set(doc.get("required") or []) != want_req:
        errs.append(f"{rel}: required != {sorted(want_req)}")
    if "status" not in want_req:
        errs.append(f"{rel}: status must be required (fail-closed)")
    okay, forbidden = gate_sets(doc)
    if okay != want_gate or forbidden != want_gate:
        errs.append(f"{rel}: okay-gate {sorted(okay)}/"
                    f"{sorted(forbidden)} != {sorted(want_gate)} "
                    "(okay needs providers, disabled forbids them)")
    want_pat = CHILD_PATTERNS[rel]
    got_pat = doc.get("patternProperties") or {}
    if set(got_pat) != set(want_pat):
        errs.append(f"{rel}: patternProperties {sorted(got_pat)} "
                    f"!= {sorted(want_pat)} (child pattern must "
                    "match the real DTS node name)")
    for pat, names in want_pat.items():
        for name in names:
            if not re.fullmatch(pat, name):
                errs.append(f"{rel}: pattern {pat} does not "
                            f"match child {name}")
    ex = "\n".join(doc.get("examples") or [])
    if 'status = "disabled"' not in ex or '"okay"' in ex:
        errs.append(f"{rel}: example must be disabled, never okay")
    for compat in want_compat:
        if compat not in ex:
            errs.append(f"{rel}: example missing compatible {compat}")
    if rel.endswith("mt6899-xsphy.yaml"):
        # Nodename upstream: pai xs-phy@, filhos usb-phy@.
        # usb2-phy0@/usb3-phy0@/usb-phy0@ nao casavam nem o
        # pattern local antigo; disabled mascarava no
        # dt-validate. Exemplo fora do pattern = FAIL aqui.
        pats = list((doc.get("patternProperties") or {}).keys())
        for child in ("usb-phy@11c90000", "usb-phy@11c93400"):
            if not any(re.fullmatch(p, child) for p in pats):
                errs.append(f"{rel}: patternProperties {pats} "
                            f"nao casa filho {child}")
            if child not in ex:
                errs.append(f"{rel}: example missing child {child}")
        for bad in ("usb2-phy0@", "usb3-phy0@", "usb-phy0@"):
            if bad in ex:
                errs.append(f"{rel}: example nodename {bad} "
                            "diverge do upstream xsphy")
    if "NAO-FLASHABLE" not in str(doc.get("description", "")):
        errs.append(f"{rel}: description must state NAO-FLASHABLE")


def check_node(label, spec, dtsi_text, errs):
    fname, compat, regs, irqs, want_props = spec
    count, body = node_block(strip_comments(dtsi_text), label)
    if count != 1 or not body:
        errs.append(f"{label}: defined {count}x in {fname}, want 1")
        return
    pr, dups = props(body)
    if dups:
        errs.append(f"{label}: duplicate props {dups} (last-wins "
                    "merge would hide the second value)")
    if set(pr) != want_props:
        errs.append(f"{label}: props {sorted(pr)} != "
                    f"{sorted(want_props)} (unknown/missing prop)")
    if compat is not None and pr.get("compatible") != compat:
        errs.append(f"{label}: compatible {pr.get('compatible')!r} "
                    f"!= {compat!r}")
    if compat is None and "compatible" in pr:
        errs.append(f"{label}: port child must claim no compatible")
    if pr.get("status") != '"disabled"':
        errs.append(f"{label}: status {pr.get('status')!r} != "
                    "disabled (fail-closed, no okay)")
    got_regs = cells(pr.get("reg", ""))
    want_regs = [c for pair in regs for c in (0, pair[0], 0, pair[1])]
    if got_regs != want_regs:
        errs.append(f"{label}: reg {got_regs} != {want_regs}")
    if irqs:
        nums = cells(pr.get("interrupts", ""))
        # 3-cell GIC form <0 spi 4> or macro form in storage dtsi
        spis = [n for n in nums if n in irqs]
        if spis != irqs or len(nums) not in (3 * len(irqs), len(irqs)):
            errs.append(f"{label}: interrupts {pr.get('interrupts')!r}"
                        f" != GIC_SPI {irqs}")


def validate(texts):
    """texts: {relpath: text}. Returns list of errors ([] = PASS)."""
    errs = []
    for rel in SCHEMAS:
        if rel not in texts:
            errs.append(f"{rel}: missing schema")
        else:
            check_schema(rel, texts[rel], errs)
    for rel in (USB_DTSI,):
        if rel not in texts:
            errs.append(f"{rel}: missing DTSI")
            continue
        body = strip_comments(texts[rel])
        if '"okay"' in body:
            errs.append(f"{rel}: status okay present (fail-closed)")
        if "dwc3" in body.lower():
            errs.append(f"{rel}: DWC3 claimed; rodin USB is MTU3")
        for bad in ("usb2-phy0@", "usb3-phy0@", "usb-phy0@"):
            if bad in body:
                errs.append(f"{rel}: nodename {bad} fora do "
                            "pattern xsphy upstream (xs-phy@/"
                            "usb-phy@)")
    for label, spec in NODES.items():
        if spec[0] in texts:
            check_node(label, spec, texts[spec[0]], errs)
    return errs


def check(root):
    texts = {}
    for rel in list(SCHEMAS) + [USB_DTSI]:
        p = Path(root) / rel
        if p.is_file():
            texts[rel] = p.read_text()
    return validate(texts)


def main(argv):
    root = Path(argv[1]) if len(argv) > 1 else Path(__file__).resolve(
    ).parents[1]
    errs = check(root)
    for e in errs:
        print(f"FAIL: {e}")
    if errs:
        return 1
    print(f"PASS: usb bindings mtu3/mtk-xhci/xsphy "
          f"schemas={len(SCHEMAS)} nodes={len(NODES)} "
          f"disabled fail-closed")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
