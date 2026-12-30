#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""C-BND binding gate: CCCI / consys(wifi+gnss-emi) / BT, MT6899.

Binding-coverage only -- driver/config disabled state is already
gated by check-rodin-{modem-ccci,connsys,bt-ext,gps-connsys} and
the sound binding by the onda23 audio lane; this checker does not
re-assert those. It proves every C-group compatible in the DTS
has a disabled-only schema (status const disabled + required,
unevaluatedProperties false no topo, no arming property,
disabled example)
and that the DTS nodes/overrides stay disabled with no invented
GNSS node. HW=0, NAO-FLASHABLE.
"""
import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover
    yaml = None

SCHEMAS = {
    "Documentation/devicetree/bindings/soc/"
    "mediatek,mt6899-ccci.yaml": {
        "mediatek,mddriver", "mediatek,ccci_ccif", "mediatek,dpmaif",
        "mediatek,dpmaif-resv-cache-mem",
        "mediatek,dpmaif-resv-nocache-mem",
    },
    "Documentation/devicetree/bindings/net/wireless/"
    "mediatek,mt6899-consys.yaml": {
        "mediatek,mt6899-consys", "mediatek,wifi", "mediatek,connfem",
    },
    "Documentation/devicetree/bindings/bluetooth/"
    "mediatek,mt6899-bt.yaml": {"mediatek,bt"},
}
DTS_FILES = [
    "arch/arm64/boot/dts/mediatek/mt6899-connsys.dtsi",
    "arch/arm64/boot/dts/mediatek/mt6899-modem.dtsi",
    "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts",
]
LABELS = ["consys", "wifi", "bt", "connfem", "mddriver",
          "ccifdriver", "dpmaif", "dpmaif_resv_cache_mem",
          "dpmaif_resv_nocache_mem"]
FORBIDDEN_PROPS = ("clocks", "power-domains", "firmware-name",
                   "memory-region", "gpios", "dmas")
FORBIDDEN_TOKENS = ("clocks =", "power-domains", "pinctrl-",
                    "firmware-name", "memory-region",
                    "mediatek,gnss", "mediatek,gps")


def strip_comments(text):
    """Remove // and /* */ comments, string-aware.

    A regex strip is blind to strings: `a = "/*";` opened a fake
    comment that hid a following `&label { status = "okay"; }`
    until `b = "*/";`, and the gate passed. Scan instead, copying
    double-quoted strings verbatim (escapes honoured) so comment
    markers inside them stay inert, and markers inside comments
    never start a string. Each comment becomes one space so
    tokens on either side cannot splice (stat/**/us). An
    unterminated string is copied as-is (fail-closed: its
    contents stay visible to the checks)."""
    out, i, n = [], 0, len(text)
    while i < n:
        if text.startswith("//", i):
            j = text.find("\n", i)
            i = n if j < 0 else j
            out.append(" ")
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            i = n if j < 0 else j + 2
            out.append(" ")
        elif text[i] == '"':
            j = i + 1
            while j < n and text[j] != '"':
                j += 2 if text[j] == "\\" else 1
            j = min(j + 1, n)
            out.append(text[i:j])
            i = j
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def compat_strings(node):
    out = set()
    if isinstance(node, dict):
        for key, val in node.items():
            if key == "compatible":
                if isinstance(val, dict):
                    if "const" in val:
                        out.add(val["const"])
                    out.update(val.get("enum", []))
                    items = val.get("items")
                    if isinstance(items, dict):
                        items = [items]
                    if isinstance(items, list):
                        for it in items:
                            if isinstance(it, dict):
                                if "const" in it:
                                    out.add(it["const"])
                                out.update(it.get("enum", []))
            else:
                out |= compat_strings(val)
    elif isinstance(node, list):
        for item in node:
            out |= compat_strings(item)
    return out


def walk_objects(node, path=""):
    if isinstance(node, dict):
        if "properties" in node:
            yield path, node
        for key, val in node.items():
            if key == "allOf":  # conditionals, not node schemas
                continue
            yield from walk_objects(val, f"{path}/{key}")
    elif isinstance(node, list):
        for i, item in enumerate(node):
            yield from walk_objects(item, f"{path}[{i}]")


def check_allof(name, node, path="", in_allof=False):
    """allOf subschemas evaluate properties too: an arming prop
    declared only there satisfies unevaluatedProperties:false yet
    walk_objects skips conditionals, so scan allOf properties
    maps for arming props (fail-closed; conditionals in the
    legit CCCI schema only name compatible/reg)."""
    fails = []
    if isinstance(node, dict):
        if in_allof and isinstance(node.get("properties"), dict):
            for prop in node["properties"]:
                if prop in FORBIDDEN_PROPS or \
                        prop.startswith("pinctrl"):
                    fails.append(f"{name}{path}: arming prop "
                                 f"{prop} in allOf")
        for key, val in node.items():
            fails += check_allof(name, val, f"{path}/{key}",
                                 in_allof or key == "allOf")
    elif isinstance(node, list):
        for i, item in enumerate(node):
            fails += check_allof(name, item, f"{path}[{i}]",
                                 in_allof)
    return fails


def check_schema(name, text, expected):
    fails = []
    if yaml is None:
        return [f"{name}: pyyaml missing"]
    try:
        doc = yaml.safe_load(text)
    except Exception as exc:  # noqa: BLE001
        return [f"{name}: yaml parse: {exc}"]
    if not isinstance(doc, dict):
        return [f"{name}: not a mapping"]
    got = compat_strings(doc)
    if got != expected:
        fails.append(f"{name}: compatibles {sorted(got)} "
                     f"!= {sorted(expected)}")
    fails += check_allof(name, doc)
    for path, obj in walk_objects(doc):
        props = obj.get("properties") or {}
        # topo forte (unevaluated, fase A) ou filho additional:
        # um dos dois false e nenhum true (aberto = FAIL)
        if not (obj.get("additionalProperties") is False or
                obj.get("unevaluatedProperties") is False) or \
                obj.get("additionalProperties") is True or \
                obj.get("unevaluatedProperties") is True:
            fails.append(f"{name}{path}: fechamento "
                         "additional/unevaluated must be false")
        status = props.get("status") or {}
        if status.get("const") != "disabled":
            fails.append(f"{name}{path}: status const disabled "
                         "required")
        req = obj.get("required") or []
        if "status" not in req:
            fails.append(f"{name}{path}: status not required")
        for prop in props:
            if prop in FORBIDDEN_PROPS or prop.startswith("pinctrl"):
                fails.append(f"{name}{path}: arming prop {prop}")
    examples = doc.get("examples") or []
    if not examples:
        fails.append(f"{name}: no example")
    for ex in examples:
        if 'status = "disabled"' not in ex or '"okay"' in ex:
            fails.append(f"{name}: example not disabled-only")
    return fails


def blocks_for(label, text):
    """Node definitions and &label overrides, brace-balanced."""
    out = []
    # No line anchor: DTS whitespace is insignificant, so an
    # inline `}; &wifi { status = "okay"; };` override merged
    # over the disabled node yet escaped a ^/newline anchor.
    # The lookbehind only stops matching a longer label that
    # merely ends with this one (xwifi: / &xwifi has no match:
    # & must sit directly before the label).
    for m in re.finditer(rf"(?<![\w-])(?:{label}\s*:\s*\S+|&{label})"
                         r"\s*\{", text):
        depth, i = 1, m.end()
        while i < len(text) and depth:
            depth += {"{": 1, "}": -1}.get(text[i], 0)
            i += 1
        out.append(text[m.start():i])
    return out


def check_dts(texts):
    fails = []
    joined = "\n".join(strip_comments(t) for t in texts.values())
    expected = set().union(*SCHEMAS.values())
    for compat in sorted(expected):
        count = joined.count(f'"{compat}"')
        if count != 1:
            fails.append(f"dts: compatible {compat} "
                         f"count {count} != 1")
    # Label blocks alone do not fence the board file, which is
    # exempt from FORBIDDEN_TOKENS: an unlabeled clone node with
    # a C compatible (or an invented GNSS node) set to "okay" in
    # rodin.dts escaped every check. Each C compatible exists
    # exactly once above; GNSS/GPS compatibles never exist, and
    # a path-reference override (&{/.../wifi@...}) bypasses the
    # &label blocks below, so reject that form outright.
    for compat in ("mediatek,gnss", "mediatek,gps"):
        if f'"{compat}"' in joined:
            fails.append(f"dts: invented compatible {compat}")
    if re.search(r"&\{[^}]*\b(?:ccci-dpmaif-[^}/]*|(?:consys|"
                 r"wifi|bt|connfem|mddriver|ccifdriver|dpmaif)"
                 r"(?:@[^}/]*|/[^}]*|))\}", joined):
        fails.append("dts: path-reference override of C node")
    for label in LABELS:
        blocks = blocks_for(label, joined)
        if not blocks:
            fails.append(f"dts: no block for {label}")
        for blk in blocks:
            if '"okay"' in blk:
                fails.append(f"dts: {label} block has okay")
            if 'status = "disabled"' not in blk:
                fails.append(f"dts: {label} block not disabled")
    for name, text in texts.items():
        if "rodin.dts" in name:
            continue  # board file legitimately uses clocks etc.
        clean = strip_comments(text)
        for tok in FORBIDDEN_TOKENS:
            if tok in clean:
                fails.append(f"{name}: forbidden token {tok!r}")
    if "ro-gps-emi-size = <0x0a0000>" not in joined:
        fails.append("dts: ro-gps-emi-size exact value missing")
    return fails


def check(schema_texts, dts_texts):
    fails = []
    for name, expected in SCHEMAS.items():
        if name not in schema_texts:
            fails.append(f"{name}: missing")
        else:
            fails += check_schema(name, schema_texts[name], expected)
    fails += check_dts(dts_texts)
    return fails


def main(argv):
    root = Path(argv[1]) if len(argv) > 1 else \
        Path(__file__).resolve().parent.parent
    schema_texts, dts_texts = {}, {}
    for name in SCHEMAS:
        p = root / name
        if p.is_file():
            schema_texts[name] = p.read_text()
    for name in DTS_FILES:
        p = root / name
        if not p.is_file():
            print(f"FAIL missing {name}")
            return 1
        dts_texts[name] = p.read_text()
    fails = check(schema_texts, dts_texts)
    for fail in fails:
        print(f"FAIL {fail}")
    print("PASS cbnd-bindings" if not fails else
          f"FAIL cbnd-bindings ({len(fails)})")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
