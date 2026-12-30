#!/usr/bin/env python3
"""Fail-closed: D-group bindings (media/iio-sensorhub/nfc/fingerprint).

NAO-FLASHABLE, HW=0.  Every compatible described disabled in
mt6899-{camera,scp-sensorhub,nfc,fingerprint}.dtsi must have a
binding yaml whose property set is exactly the described node,
unevaluatedProperties false, example disabled; every described
node must match its pinned vendor values and stay disabled.
Missing file/node/property, unknown property, drifted value,
claimed fallback or a status other than "disabled" is an
error (exit 1).  No silent pass: unparseable YAML/DTS fails.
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

# Exact top-level key set used by the D bindings.  Anything else
# (e.g. additionalProperties: true beside unevaluatedProperties:
# false) reopens the schema silently, so it is an error.
TOP_KEYS = {"$id", "$schema", "title", "maintainers", "description",
            "properties", "patternProperties", "required",
            "unevaluatedProperties", "examples"}

# yaml rel -> (compatible, exact properties, reg items, irq items)
BINDINGS = {
    f"{B}/media/mediatek,seninf-core.yaml": (
        "mediatek,seninf-core",
        {"compatible", "#address-cells", "#size-cells", "ranges", "reg",
         "reg-names", "interrupts", "interrupt-names", "status"}, 5, 5),
    f"{B}/media/mediatek,seninf-csi.yaml": (
        "mediatek,seninf-csi", {"compatible", "reg", "status"}, 1, None),
    f"{B}/media/mediatek,mt6899-camisp.yaml": (
        "mediatek,mt6899-camisp",
        {"compatible", "reg", "reg-names", "interrupts",
         "interrupt-names", "status"}, 4, 3),
    f"{B}/media/mediatek,cam-raw.yaml": (
        "mediatek,cam-raw",
        {"compatible", "reg", "reg-names", "mediatek,cam-id",
         "interrupts", "status"}, 5, 1),
    f"{B}/remoteproc/mediatek,mt6899-scp.yaml": (
        "mediatek,mt6899-scp",
        {"compatible", "reg", "reg-names", "interrupts",
         "interrupt-names", "mediatek,core-nums", "mediatek,twohart",
         "mediatek,mbox-count", "status"}, 3, 7),
    f"{B}/iio/mediatek,mt6899-sensorhub.yaml": (
        "mediatek,mt6899-sensorhub", {"compatible", "status"}, None, None),
    f"{B}/nfc/qcom,nq-nci.yaml": (
        "qcom,nq-nci", {"compatible", "reg", "status"}, 1, None),
    f"{B}/nfc/nxp,p61.yaml": (
        "nxp,p61",
        {"compatible", "reg", "nxp,nfcc", "spi-max-frequency",
         "status"}, 1, None),
    f"{B}/input/xiaomi,xiaomi-fp.yaml": (
        "xiaomi,xiaomi-fp",
        {"compatible", "reg", "spi-max-frequency", "netlink-event",
         "power-type", "status"}, 1, None),
    f"{B}/input/mediatek,goodix-fp.yaml": (
        "mediatek,goodix-fp", {"compatible", "status"}, None, None),
}

OFF = '"disabled"'
# (label, dtsi, exact top-level properties with pinned values)
NODES = [
    ("seninf_top", "mt6899-camera.dtsi", {
        "compatible": '"mediatek,seninf-core"',
        "#address-cells": "<2>", "#size-cells": "<2>", "ranges": "",
        "reg": "<0 0x1a300000 0 0x1000>, <0 0x1a301000 0 0x1000>, "
               "<0 0x1a302000 0 0x1000>, <0 0x11c00f00 0 0x0100>, "
               "<0 0x11c10f00 0 0x0100>",
        "reg-names": '"seninf-top", "seninf-async-top", "seninf-tm", '
                     '"csi-top-0", "csi-top-1"',
        "interrupts": "<0 400 4>, <0 401 4>, <0 402 4>, <0 403 4>, "
                      "<0 404 4>",
        "interrupt-names": '"seninf-top-irq", "seninf-dev0-irq", '
                           '"seninf-dev1-irq", "seninf-dev2-irq", '
                           '"seninf-dev3-irq"',
        "status": OFF}),
    ("camisp", "mt6899-camera.dtsi", {
        "compatible": '"mediatek,mt6899-camisp"',
        "reg": "<0 0x1a000000 0 0x1000>, <0 0x1a430000 0 0x1000>, "
               "<0 0x1a440000 0 0x1000>, <0 0x1a0a0000 0 0x800>",
        "reg-names": '"base", "adlwr", "adlrd", "qof_base"',
        "interrupts": "<0 372 4>, <0 373 4>, <0 379 4>",
        "interrupt-names": '"adlrd_rdone", "adlrd", "qoftop"',
        "status": OFF}),
    ("cam_raw_a", "mt6899-camera.dtsi", {
        "compatible": '"mediatek,cam-raw"',
        "reg": "<0 0x1a800000 0 0x8000>, <0 0x1a808000 0 0x8000>, "
               "<0 0x1a810000 0 0x8000>, <0 0x1a818000 0 0x8000>, "
               "<0 0x1a0b0000 0 0x400>",
        "reg-names": '"base", "inner_base", "dmatop_base", '
                     '"inner_dmatop_base", "qof_base"',
        "mediatek,cam-id": "<0>",
        "interrupts": "<0 353 4>", "status": OFF}),
    ("scp", "mt6899-scp-sensorhub.dtsi", {
        "compatible": '"mediatek,mt6899-scp"',
        "reg": "<0x0 0x1c400000 0x0 0x340000>, "
               "<0x0 0x1cb24000 0x0 0x1000>, "
               "<0x0 0x1cb21000 0x0 0x1000>",
        "reg-names": '"sram", "cfg", "clk"',
        "interrupts": ", ".join(
            f"<GIC_SPI {n} IRQ_TYPE_LEVEL_HIGH>" for n in range(835, 842)),
        "interrupt-names": '"ipc0", "ipc1", "mbox0", "mbox1", '
                           '"mbox2", "mbox3", "mbox4"',
        "mediatek,core-nums": "<1>", "mediatek,twohart": "<1>",
        "mediatek,mbox-count": "<5>", "status": OFF}),
    ("sensorhub", "mt6899-scp-sensorhub.dtsi", {
        "compatible": '"mediatek,mt6899-sensorhub"', "status": OFF}),
    ("nfc_nxp", "mt6899-nfc.dtsi", {
        "compatible": '"qcom,nq-nci"', "reg": "<0x28>", "status": OFF}),
    ("ese_p61", "mt6899-nfc.dtsi", {
        "compatible": '"nxp,p61"', "reg": "<0>",
        "nxp,nfcc": '"3-0028"', "spi-max-frequency": "<8000000>",
        "status": OFF}),
    ("xiaomi_fingerprint", "mt6899-fingerprint.dtsi", {
        "compatible": '"xiaomi,xiaomi-fp"', "reg": "<0>",
        "spi-max-frequency": "<8000000>", "netlink-event": "<29>",
        "power-type": "<1>", "status": OFF}),
    ("goodix_fp", "mt6899-fingerprint.dtsi", {
        "compatible": '"mediatek,goodix-fp"', "status": OFF}),
] + [
    (f"seninf_csi_{n}", "mt6899-camera.dtsi", {
        "compatible": '"mediatek,seninf-csi"',
        "reg": f"<0 {0x11C00000 + 0x8000 * n:#x} 0 0xf00>",
        "status": OFF})
    for n in range(6)
]

# compatible -> occurrences allowed across the four dtsi files
COMPAT_COUNT = {"mediatek,seninf-csi": 6}

# Exact node inventory of the four dtsi: the pinned nodes plus
# their carriers/wrappers (/, soc, odm, i2c3, spi@11013800, spi2).
# An extra, reopened (&label) or second definition merges silently
# at dtc time, so any header drift -- and any "{" the header
# pattern cannot name -- is an error, never a silent pass.
NODE_HEADERS = {
    "mt6899-camera.dtsi": [
        "/", "soc", "seninf_top: seninf-top@1a300000",
        "camisp: camisp@1a000000", "cam_raw_a: cam-raw-a@1a800000",
    ] + [f"seninf_csi_{n}: seninf-csi@{0x11C00000 + 0x8000 * n:x}"
         for n in range(6)],
    "mt6899-scp-sensorhub.dtsi": [
        "/", "soc", "scp: scp@1c400000", "sensorhub: sensorhub"],
    "mt6899-nfc.dtsi": [
        "i2c3: i2c@11f00000", "nfc_nxp: nxp@28", "spi@11013800",
        "ese_p61: p61@0"],
    "mt6899-fingerprint.dtsi": [
        "/", "odm: odm", "xiaomi_fingerprint: xiaomi-fingerprint@0",
        "goodix_fp: fingerprint", "soc", "spi2: spi@11012800"],
}
# status assignments: pinned nodes + i2c3/spi@11013800/spi2
# carriers (odm has none).  Every one must stay "disabled", so
# flipping or deleting a carrier status cannot enable a bus
# whose pinned children this checker would still call disabled.
STATUS_COUNT = len(NODES) + 3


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
    """Top-level props only; child node bodies are dropped."""
    out, depth, buf = {}, 0, ""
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
                k = k.strip()
                v = re.sub(r"\s+", " ", v.strip())
            elif stmt:
                k, v = stmt, ""
            else:
                continue
            if k in out:  # duplicada nunca casa o pin (fail-closed)
                v = f"DUPLICATE:{v}"
            out[k] = v
        else:
            depth += line.count("{") - line.count("}")
    return out


def check_binding(rel, text, spec, errs):
    compat, want_props, reg_items, irq_items = spec
    if text is None:
        errs.append(f"{rel}: missing")
        return
    try:
        doc = yaml.safe_load(text)
    except Exception as e:  # noqa: BLE001 - parse failure is FAIL
        errs.append(f"{rel}: unparseable YAML: {e}")
        return
    if not isinstance(doc, dict):
        errs.append(f"{rel}: not a mapping")
        return
    unknown = set(doc) - TOP_KEYS
    if unknown:
        errs.append(f"{rel}: unknown top-level keys {sorted(unknown)}")
    if doc.get("$id", "").split("/")[-1] != Path(rel).name + "#":
        errs.append(f"{rel}: $id does not name this file")
    if doc.get("unevaluatedProperties") is not False:
        errs.append(f"{rel}: unevaluatedProperties must be false")
    got = set((doc.get("properties") or {}).keys())
    if got != want_props:
        errs.append(f"{rel}: properties {sorted(got)} != "
                    f"{sorted(want_props)}")
    if (doc.get("properties") or {}).get("compatible", {}).get(
            "const") != compat:
        errs.append(f"{rel}: compatible const != {compat}")
    # fase B: status const disabled + required (fail-closed forte)
    if set(doc.get("required") or []) != want_props:
        errs.append(f"{rel}: required != properties (status incluso)")
    if (doc.get("properties") or {}).get("status", {}).get(
            "const") != "disabled":
        errs.append(f"{rel}: status nao e const disabled")
    for key, items in (("reg", reg_items), ("interrupts", irq_items)):
        if items is None:
            continue
        sub = (doc.get("properties") or {}).get(key) or {}
        # items:[const...] fixa a contagem sem maxItems (meta-schema
        # proibe maxItems+items juntos); aceitar as duas formas.
        declared = sub.get("items")
        count_ok = sub.get("maxItems") == items or (
            isinstance(declared, list) and len(declared) == items)
        if not count_ok or (
                items > 1 and sub.get("minItems") != items
                and not (isinstance(declared, list)
                         and len(declared) == items)):
            errs.append(f"{rel}: {key} items != {items}")
    if compat == "mediatek,seninf-core":
        pat = doc.get("patternProperties") or {}
        if list(pat) != ["^seninf-csi@[0-9a-f]+$"]:
            errs.append(f"{rel}: seninf-csi child pattern missing")
    elif "patternProperties" in doc:
        errs.append(f"{rel}: unexpected patternProperties")
    ex = "\n".join(doc.get("examples") or [])
    if 'status = "disabled"' not in ex or '"okay"' in ex:
        errs.append(f"{rel}: example must be disabled, never okay")
    if compat not in ex:
        errs.append(f"{rel}: example does not use {compat}")
    if "NAO-FLASHABLE" not in str(doc.get("description", "")):
        errs.append(f"{rel}: description must state NAO-FLASHABLE")


def check(root=".", read=None):
    """Return list of errors; read(rel)->str|None overrides disk."""
    root = Path(root)

    def load(rel):
        if read is not None:
            return read(rel)
        p = root / rel
        return p.read_text() if p.is_file() else None

    errs = []
    for rel, spec in sorted(BINDINGS.items()):
        check_binding(rel, load(rel), spec, errs)

    texts = {}
    for name in sorted({d for _, d, _ in NODES}):
        raw = load(f"{DTS}/{name}")
        if raw is None:
            errs.append(f"{DTS}/{name}: missing")
            raw = ""
        texts[name] = strip_comments(raw)

    for label, dtsi, want in NODES:
        count, body = node_block(texts[dtsi], label)
        if count != 1:
            errs.append(f"{dtsi}: label {label} found {count}x, want 1")
            continue
        got = props(body)
        if got != want:
            errs.append(f"{dtsi}: {label} props {got} != pinned {want}")

    joined = "\n".join(texts.values())
    for compat, *_ in BINDINGS.values():
        want_n = COMPAT_COUNT.get(compat, 1)
        got_n = joined.count(f'compatible = "{compat}"')
        if got_n != want_n:
            errs.append(f"compatible {compat}: {got_n} nodes, "
                        f"want {want_n}")

    for name, text in sorted(texts.items()):
        heads = re.findall(
            r"(?:^|[;{}])\s*((?:[\w-]+:\s*)?"
            r"(?:/|&[\w-]+|[\w@.,-]+))\s*\{", text, flags=re.M)
        if sorted(heads) != sorted(NODE_HEADERS[name]) or \
                text.count("{") != len(heads):
            errs.append(f"{name}: node inventory {sorted(heads)} != "
                        f"pinned {sorted(NODE_HEADERS[name])}")
    assigns = len(re.findall(r"\bstatus\s*=", joined))
    statuses = re.findall(r'\bstatus\s*=\s*("[^"]*")\s*;', joined)
    if assigns != STATUS_COUNT or \
            statuses != ['"disabled"'] * STATUS_COUNT:
        errs.append(f"status assignments {statuses} != "
                    f'{STATUS_COUNT}x "disabled"')
    return errs


def main(argv):
    errs = check(argv[1] if len(argv) > 1 else ".")
    for e in errs:
        print(f"FAIL: {e}")
    if errs:
        return 1
    print(f"PASS: {len(BINDINGS)} D bindings, {len(NODES)} nodes "
          "disabled, values pinned (NAO-FLASHABLE, HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
