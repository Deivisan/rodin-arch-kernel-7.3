#!/usr/bin/env python3
"""Fail-closed: MT6899 i2c/spi bindings vs described DTS nodes.

NAO-FLASHABLE, HW=0. Any missing file/node/property, unknown
property, wrong reg/irq/clock value, claimed fallback, or a
status other than "disabled" is an error (exit 1). No silent
pass: unparseable YAML/DTS also fails.

Amendment census (lote0452): '&label { status = "okay"; }' was
already rejected, but the same flip escaped as a path merge
('/ { soc { i2c@11d00000 { status = "okay"; }; }; };', dtc
last-wins), a path reference ('&{/soc/i2c@11d00000} { ... }'),
an overlay fragment ('target = <&i2c0>; __overlay__ { ... }'),
'/delete-node/' of the node, or any of those in a file outside
the old census (non-.dts/.dtsi/.dtso suffix, subdirectory, or
#included from outside dts/mediatek/). The census now walks
dts/mediatek/ recursively (any suffix) plus the #include closure
of every scanned file, and rejects every override form above;
a merge node may only restate status = "disabled" (children
allowed), exactly like a '&label' amendment.
"""
import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:  # fail closed, never skip validation
    print("FAIL: PyYAML unavailable, cannot validate bindings")
    sys.exit(1)

I2C_YAML = "Documentation/devicetree/bindings/i2c/mediatek,mt6899-i2c.yaml"
SPI_YAML = "Documentation/devicetree/bindings/spi/mediatek,mt6899-spi.yaml"
DTS = "arch/arm64/boot/dts/mediatek"

# label -> (file, reg pairs, gic_spi, exact clocks)
I2C = {
    "i2c0": ("mt6899-i2c-spi.dtsi", [(0x11D00000, 0x1000), (0x11300200, 0x80)], 564,
             "<&imp_iic_wrap_s_clk 1>, <&pericfg_ao_clk 38>"),
    "i2c5": ("mt6899-i2c-spi.dtsi", [(0x11F01000, 0x1000), (0x11300680, 0x80)], 569,
             "<&imp_iic_wrap_n_clk 3>, <&pericfg_ao_clk 38>"),
    "i2c6": ("mt6899-i2c-spi.dtsi", [(0x11E00000, 0x1000), (0x11300700, 0x80)], 570,
             "<&imp_iic_wrap_w_clk 1>, <&pericfg_ao_clk 38>"),
    "i2c10": ("mt6899-i2c-spi.dtsi", [(0x11280000, 0x1000), (0x11300C00, 0x80)], 574,
              "<&imp_iic_wrap_c_clk 1>, <&pericfg_ao_clk 38>"),
}
SPI = {
    "spi1": ("mt6899-i2c-spi.dtsi", [(0x11011800, 0x100), (0x11036000, 0x10)], 753,
             {"mediatek,pad-select": "<0>", "mediatek,reset-bit": "<17>",
              "mediatek,tickdly": "<20>, <0>", "clock-source-type": '"univpll"'}),
    "spi2": ("mt6899-fingerprint.dtsi", [(0x11012800, 0x100), (0x11036000, 0x10)], 754,
             {"mediatek,pad-select": "<0>", "mediatek,reset-bit": "<16>",
              "mediatek,tickdly": "<12>, <0>"}),
    "spi3": ("mt6899-i2c-spi.dtsi", [(0x11013800, 0x100), (0x11036000, 0x10)], 755, {}),
}
I2C_PROPS = {"compatible", "reg", "reg-names", "interrupts", "clocks",
             "clock-names",
             "clock-div", "#address-cells", "#size-cells", "status"}
SPI_PROPS = {"compatible", "reg", "interrupts", "mediatek,pad-select",
             "mediatek,reset-bit", "mediatek,tickdly", "clock-source-type",
             "#address-cells", "#size-cells", "status"}
SPI_OPTIONAL = SPI_PROPS - {"compatible", "reg", "interrupts",
                            "#address-cells", "#size-cells", "status"}


def strip_comments(t):
    t = re.sub(r"/\*.*?\*/", lambda m: "\n" * m.group(0).count("\n"), t, flags=re.S)
    return re.sub(r"//[^\n]*", "", t)


def node_block(text, label):
    """Return (count, body) for `label: name@addr { ... };`."""
    hits = list(re.finditer(rf"(?m)^\s*{re.escape(label)}:\s*[\w@.,-]+\s*{{", text))
    if len(hits) != 1:
        return len(hits), ""
    i, depth = hits[0].end(), 1
    while i < len(text) and depth:
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        i += 1
    return 1, text[hits[0].end():i - 1] if depth == 0 else ""


def props(body):
    """Top-level props only; child bodies dropped. Duplicates are
    recorded under '__dup__' instead of silently overwriting: a
    hidden first 'status = "okay"' must not pass as disabled."""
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
                if k in out:
                    out.setdefault("__dup__", []).append(k)
                out[k] = re.sub(r"\s+", " ", v.strip())
            elif stmt:
                if stmt in out:
                    out.setdefault("__dup__", []).append(stmt)
                out[stmt] = ""
        else:
            depth += line.count("{") - line.count("}")
    return out


def check_binding(root, rel, compat, want_props, want_required, errs):
    p = root / rel
    if not p.is_file():
        errs.append(f"{rel}: missing")
        return
    try:
        doc = yaml.safe_load(p.read_text())
    except Exception as e:  # noqa: BLE001 - any parse failure is FAIL
        errs.append(f"{rel}: unparseable YAML: {e}")
        return
    if not isinstance(doc, dict):
        errs.append(f"{rel}: not a mapping")
        return
    if doc.get("$id", "").split("/")[-1] != p.name + "#":
        errs.append(f"{rel}: $id does not name this file")
    # allOf $refs the common controller schema: additionalProperties
    # would reject props only that schema defines; unevaluatedProperties
    # closes the node against everything neither schema defines.
    if doc.get("unevaluatedProperties") is not False:
        errs.append(f"{rel}: unevaluatedProperties must be false")
    if "additionalProperties" in doc:
        errs.append(f"{rel}: additionalProperties breaks allOf $ref")
    got = set((doc.get("properties") or {}).keys())
    if got != want_props:
        errs.append(f"{rel}: properties {sorted(got)} != {sorted(want_props)}")
    if (doc.get("properties") or {}).get("compatible", {}).get("const") != compat:
        errs.append(f"{rel}: compatible const != {compat}")
    if (doc.get("properties") or {}).get("status") != {"const": "disabled"}:
        errs.append(f"{rel}: status must be const disabled, not true/enum")
    if set(doc.get("required") or []) != want_required:
        errs.append(f"{rel}: required != {sorted(want_required)}")
    ex = "\n".join(doc.get("examples") or [])
    if 'status = "disabled"' not in ex or '"okay"' in ex:
        errs.append(f"{rel}: example must be disabled, never okay")
    if "NAO-FLASHABLE" not in str(doc.get("description", "")):
        errs.append(f"{rel}: description must state NAO-FLASHABLE")


def check_node(root, label, fname, regs, irq, compat, want_props, extra, errs):
    p = root / DTS / fname
    if not p.is_file():
        errs.append(f"{label}: {fname} missing")
        return
    count, body = node_block(strip_comments(p.read_text()), label)
    if count != 1 or not body:
        errs.append(f"{label}: defined {count}x in {fname}, want exactly 1")
        return
    pr = props(body)
    if "__dup__" in pr:
        errs.append(f"{label}: duplicate props {pr.pop('__dup__')} "
                    "(first value must not be hidden)")
    if set(pr) - want_props:
        errs.append(f"{label}: unknown props {sorted(set(pr) - want_props)}")
    if pr.get("compatible") != f'"{compat}"':
        errs.append(f"{label}: compatible {pr.get('compatible')!r} != sole {compat!r} "
                    "(no fallback may be claimed)")
    if pr.get("status") != '"disabled"':
        errs.append(f"{label}: status {pr.get('status')!r} != disabled (fail-closed)")
    got_regs = [(int(a, 16), int(s, 16)) for a, s in
                re.findall(r"<0 (0x[0-9a-fA-F]+) 0 (0x[0-9a-fA-F]+)>", pr.get("reg", ""))]
    if got_regs != regs:
        errs.append(f"{label}: reg {got_regs} != {regs}")
    # Exact specifier, not just the number: a wrong trigger cell
    # (<0 564 1>), the dropped vendor 4th ppi-partition cell
    # (<0 564 4 0>) or an edge macro must fail closed too.
    if pr.get("interrupts") not in (f"<0 {irq} 4>",
                                     f"<GIC_SPI {irq} IRQ_TYPE_LEVEL_HIGH>"):
        errs.append(f"{label}: interrupts {pr.get('interrupts')!r} != exact "
                    f"GIC_SPI {irq} LEVEL_HIGH specifier")
    if pr.get("#address-cells") != "<1>" or pr.get("#size-cells") != "<0>":
        errs.append(f"{label}: #address/#size-cells must be <1>/<0>")
    for k, v in extra.items():
        if pr.get(k) != v:
            errs.append(f"{label}: {k} {pr.get(k)!r} != {v!r}")
    return pr


def _brace_body(text, start):
    """Body after the '{' ending at start; None if unclosed."""
    i, depth = start, 1
    while i < len(text) and depth:
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        i += 1
    return text[start:i - 1] if depth == 0 else None


def _scan_files(root, errs):
    """Every file under dts/mediatek (recursive, any suffix) plus
    the #include closure: an amendment in evil.inc, sub/evil.dtsi
    or ../evil.dtsi is compiled in exactly like one in a .dtsi.
    Unresolved quoted includes fail closed (dtc would fail too);
    unresolved <...> headers (dt-bindings) are not DTS and a
    macro-defined status already fails the exact-value checks."""
    dts = root / DTS
    if not dts.is_dir():
        errs.append(f"{DTS}: missing, cannot scan amendments")
        return []
    seen, queue = {}, sorted(p for p in dts.rglob("*") if p.is_file())
    if not queue:
        errs.append(f"{DTS}: empty, amendment census is not a PASS")
        return []
    while queue:
        p = queue.pop(0)
        rp = p.resolve()
        if rp in seen:
            continue
        try:
            text = strip_comments(p.read_text())
        except (OSError, UnicodeDecodeError) as e:
            errs.append(f"{p}: unreadable in amendment census: {e}")
            continue
        seen[rp] = (p, text)
        for inc in re.finditer(r'#include\s*(?:"([^"]+)"|<([^>]+)>)', text):
            rel, quoted = inc.group(1) or inc.group(2), bool(inc.group(1))
            cands = [p.parent / rel, dts / rel,
                     root / "arch/arm64/boot/dts" / rel,
                     root / "include" / rel]
            hit = next((c for c in cands if c.is_file()), None)
            if hit is not None:
                queue.append(hit)
            elif quoted:
                errs.append(f'{p.name}: #include "{rel}" unresolved '
                            "(fail-closed)")
    return [seen[k] for k in sorted(seen, key=str)]


def check_amendments(root, errs):
    """Any override of a checked node outside its definition
    re-enables/rewrites it while the definition stays disabled:
    '&label { ... }', '&{/soc/name@addr} { ... }', a same-name
    merge node (dtc merges by path, last value wins), an overlay
    'target = <&label>'/'target-path', or '/delete-node/'.
    Only a redundant status = "disabled" may appear at override
    top level; child-only amendments (touch under &spi1, eSE
    under the spi3 merge node) stay allowed."""
    nodes = {}
    for table, prefix in ((I2C, "i2c"), (SPI, "spi")):
        for label, (fname, regs, *_rest) in table.items():
            name = f"{prefix}@{regs[0][0]:x}"
            nodes[label] = (fname, name, f"/soc/{name}")
    for p, text in _scan_files(root, errs):
        for label, (fname, name, path) in nodes.items():
            forms = [(f"&{label}", rf"&{re.escape(label)}\s*{{"),
                     (f"&{{{path}}}",
                      rf"&\s*{{\s*{re.escape(path)}\s*}}\s*{{")]
            for form, pat in forms:
                for hit in re.finditer(pat, text):
                    body = _brace_body(text, hit.end())
                    if body is None:
                        errs.append(f"{p.name}: {form} amendment unclosed")
                        continue
                    pr = props(body)
                    if "__dup__" in pr:
                        errs.append(f"{p.name}: {form} duplicate props "
                                    f"{pr['__dup__']}")
                    # Only a redundant disabled status may appear at
                    # amendment top level (children are dropped by
                    # props()). Anything else fails closed: notably
                    # '/delete-property/ status;' removes the disabled
                    # status (absent status means operational), and a
                    # compatible/reg/clocks override would rewrite the
                    # checked definition without revalidation.
                    extra = sorted(set(pr) - {"status", "__dup__"})
                    if extra:
                        errs.append(f"{p.name}: {form} amendment top-level "
                                    f"props {extra} not allowed (fail-closed)")
                    if "status" in pr and pr["status"] != '"disabled"':
                        errs.append(f"{p.name}: {form} amendment status "
                                    f"{pr['status']!r} != disabled (fail-closed)")
            # Same-name merge node anywhere (labelled or not): dtc
            # merges it into the definition by path. The labelled
            # definition in its own file is validated by
            # check_node; every other occurrence may only restate
            # status = "disabled" at top level.
            for hit in re.finditer(rf"(?<![\w@.,/-]){re.escape(name)}\s*{{",
                                   text):
                if p.name == fname and re.search(
                        rf"(?m)^\s*{re.escape(label)}:\s*$",
                        text[:hit.start()]):
                    continue
                body = _brace_body(text, hit.end())
                if body is None:
                    errs.append(f"{p.name}: {name} merge node unclosed")
                    continue
                pr = props(body)
                if "__dup__" in pr:
                    errs.append(f"{p.name}: {name} merge duplicate props "
                                f"{pr['__dup__']}")
                extra = sorted(set(pr) - {"status", "__dup__"})
                if extra:
                    errs.append(f"{p.name}: {name} merge node top-level "
                                f"props {extra} not allowed (fail-closed)")
                if "status" in pr and pr["status"] != '"disabled"':
                    errs.append(f"{p.name}: {name} merge node status "
                                f"{pr['status']!r} != disabled (fail-closed)")
            if re.search(rf"target\s*=\s*<&{re.escape(label)}>", text) or \
                    re.search(rf'target-path\s*=\s*"{re.escape(path)}"',
                              text):
                errs.append(f"{p.name}: overlay target on {label} "
                            "not allowed (fail-closed)")
            if re.search(rf"/delete-node/\s*(?:&{re.escape(label)}\b"
                         rf"|&\s*{{\s*{re.escape(path)}\s*}}"
                         rf"|{re.escape(name)}\b)", text):
                errs.append(f"{p.name}: /delete-node/ of {label} "
                            "not allowed (fail-closed)")


def check(root):
    root, errs = Path(root), []
    check_binding(root, I2C_YAML, "mediatek,mt6899-i2c", I2C_PROPS,
                  I2C_PROPS, errs)
    check_binding(root, SPI_YAML, "mediatek,mt6899-spi", SPI_PROPS,
                  SPI_PROPS - SPI_OPTIONAL, errs)
    for label, (fname, regs, irq, clocks) in I2C.items():
        # Exact clocks, not just 2 phandles: a wrong provider/id
        # (<&bogus_clk 999>) is not the measured wiring.
        check_node(root, label, fname, regs, irq,
                   "mediatek,mt6899-i2c", I2C_PROPS,
                   {"reg-names": '"main", "dma"', "clock-names": '"main", "dma"',
                    "clock-div": "<1>", "clocks": clocks}, errs)
    check_amendments(root, errs)
    for label, (fname, regs, irq, extra) in SPI.items():
        pr = check_node(root, label, fname, regs, irq,
                        "mediatek,mt6899-spi", SPI_PROPS, extra, errs)
        if pr is not None:
            absent = SPI_OPTIONAL - set(extra)
            if absent & set(pr):
                errs.append(f"{label}: optional props {sorted(absent & set(pr))} "
                            "present but not described for this bus")
    return errs


def main(argv):
    root = Path(argv[1]) if len(argv) > 1 else Path(__file__).resolve().parents[1]
    errs = check(root)
    for e in errs:
        print(f"FAIL: {e}")
    if errs:
        return 1
    print(f"PASS: {len(I2C)} i2c + {len(SPI)} spi nodes disabled, "
          "bindings closed (NAO-FLASHABLE, HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
