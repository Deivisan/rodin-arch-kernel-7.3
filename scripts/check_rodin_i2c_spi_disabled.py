#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Fail-closed checker: rodin MT6899 I2C/SPI buses stay disabled (7.3).

NAO-FLASHABLE, HW=0.  Audits i2c0/5/6/10, spi1 (touch), spi3
(eSE, owner contested -- fingerprint is spi2), spi2 (fingerprint)
and their disabled children in the expanded mt6899-rodin.dts.

Rules (any violation -> exit 1):
 1. Exactly one labelled source definition of each bus node.
    spi3 additionally has an unlabelled nfc merge node (included
    before the spi3 label exists) that may carry only
    status="disabled" plus the disabled eSE child -- redeclaring
    compatible/reg/interrupts there would silently overwrite the
    single spi3 definition at dtc merge time (reconciled with the
    NFC lane; the 0x11036000 range lives in that definition).
    In particular exactly one spi@11011800; goodix_touch attaches
    via &spi1 only.
 2. Compatible / reg address / IRQ number match the vendor facts.
 3. Every definition and every &label override of an audited bus
    or child carries status = "disabled" (missing status fails).
 4. Flip guard: status "okay"/"ok" on an audited node fails and
    names the missing providers -- SPI has neither clocks nor
    pinctrl, I2C has clocks but no pinctrl and its imp_iic_wrap
    clock providers are disabled.  Adding clocks/pinctrl refs to
    these nodes also fails (unaudited provider; re-audit first).
 5. Config: fragment rodin-73-i2c-spi.config pins I2C=y,
    I2C_MT65XX=m, SPI=y, SPI_MT65XX=m exactly; rodin_defconfig
    must carry I2C_MT65XX/SPI_MT65XX present (y or m, no dup);
    fragment-vs-defconfig divergence is a printed WARN.
 6. No "spi3 = fingerprint" claim in the lane files, no
    /delete-node/ or /delete-property/ in the expanded tree.

Usage: check_rodin_i2c_spi_disabled.py [--root DIR]
Exit: 0 PASS (WARNs allowed), 1 FAIL, 2 usage/IO error.
"""
import argparse
import re
import sys
from pathlib import Path

DTS_REL = "arch/arm64/boot/dts/mediatek"
# label -> (node name, compatible, irq, expected definitions)
BUSES = {
    "i2c0": ("i2c@11d00000", "mediatek,mt6899-i2c", "564", 1),
    "i2c5": ("i2c@11f01000", "mediatek,mt6899-i2c", "569", 1),
    "i2c6": ("i2c@11e00000", "mediatek,mt6899-i2c", "570", 1),
    "i2c10": ("i2c@11280000", "mediatek,mt6899-i2c", "574", 1),
    "spi1": ("spi@11011800", "mediatek,mt6899-spi", "753", 1),
    "spi3": ("spi@11013800", "mediatek,mt6899-spi", "755", 2),
    "spi2": ("spi2@11012800", "mediatek,mt6899-spi", "754", 1),
}
CHILDREN = ["goodix_touch", "ese_p61", "xiaomi_fingerprint", "goodix_fp",
            "mt6375", "mt6375_chg", "mt6375_gauge", "fuel_gauge",
            "charge_pump_bq25985", "charge_pump_sc858x"]
WRAPS = ["imp_iic_wrap_c_clk", "imp_iic_wrap_s_clk",
         "imp_iic_wrap_w_clk", "imp_iic_wrap_n_clk"]
LANE_FILES = ["mt6899-i2c-spi.dtsi", "mt6899-touch-goodix.dtsi",
              "mt6899-nfc.dtsi", "mt6899-fingerprint.dtsi",
              "mt6899-charger-battery.dtsi"]
INCLUDE_RE = re.compile(r'^\s*#include\s+"([^"]+)"')
NODE_RE = re.compile(
    r'^(?:([A-Za-z0-9_]+)\s*:\s*)?(&?[A-Za-z0-9_,.@-]+)\s*\{$')
PROP_RE = re.compile(r'^([A-Za-z0-9_,.#-]+)\s*(?:=\s*(.*))?$', re.S)
SPI3_FP_RE = re.compile(r'spi3\s*(?:=|\(|,)\s*fingerprint', re.I)


def strip_comments(text):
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
            if j < 0:
                raise ValueError("unterminated /* comment")
            out.append("\n" * text[i:j + 2].count("\n"))
            i = j + 2
        elif text.startswith("//", i):
            j = text.find("\n", i)
            i = n if j < 0 else j
        else:
            out.append(c)
            i += 1
    return "".join(out)


def expand(path, seen, errors):
    """Return comment-stripped text with local includes inlined."""
    if path in seen:
        errors.append(f"include cycle: {path}")
        return ""
    if not path.is_file():
        errors.append(f"missing include: {path}")
        return ""
    seen = seen | {path}
    lines = []
    for line in path.read_text(errors="replace").splitlines():
        m = INCLUDE_RE.match(line)
        if m:
            lines.append(expand(path.parent / m.group(1), seen, errors))
        elif line.lstrip().startswith("#include <"):
            continue  # dt-bindings macros only (GIC_SPI etc.)
        elif line.lstrip().startswith("#"):
            continue
        else:
            lines.append(line)
    return strip_comments("\n".join(lines))


def parse_nodes(text):
    """Token parser ({ } ; aware, one-line nodes included)."""
    nodes, stack, buf = [], [], ""
    for tok in re.findall(r'"(?:[^"\\]|\\.)*"|[{};]|[^{};"]+', text):
        if tok == "{":
            header = re.sub(r"\s+", " ", buf).strip()
            buf = ""
            m = NODE_RE.match(header + " {")
            if not m:
                node = {"label": None, "name": "?", "props": {},
                        "override": False}
            else:
                label, name = m.group(1), m.group(2)
                node = {"label": label, "name": name, "props": {},
                        "override": name.startswith("&")}
                if node["override"]:
                    node["label"] = name[1:]
            nodes.append(node)
            stack.append(node)
        elif tok == "}":
            buf = ""
            if stack:
                stack.pop()
        elif tok == ";":
            if stack:
                m = PROP_RE.match(re.sub(r"\s+", " ", buf).strip())
                if m:
                    stack[-1]["props"][m.group(1)] = (m.group(2) or "").strip()
            buf = ""
        else:
            buf += tok
    return nodes, len(stack)


def parse_config(text, label, errors):
    cfg = {}
    for ln, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        m = re.match(r"^CONFIG_([A-Z0-9_]+)=(\S+)$", line)
        off = re.match(r"^# CONFIG_([A-Z0-9_]+) is not set$", line)
        if m or off:
            sym = (m or off).group(1)
            if sym in cfg:
                errors.append(f"{label}:{ln}: duplicate CONFIG_{sym}")
            cfg[sym] = m.group(2) if m else "n"
    return cfg


def check(root):
    errors, warns = [], []
    dts_dir = root / DTS_REL
    text = expand(dts_dir / "mt6899-rodin.dts", set(), errors)
    if "/delete-node/" in text or "/delete-property/" in text:
        errors.append("delete-node/delete-property: unmodelled, fail-closed")
    nodes, depth = parse_nodes(text)
    if depth != 0:
        errors.append(f"unbalanced braces: depth {depth} at EOF")
    defs = {}
    for node in nodes:
        if not node["override"]:
            defs.setdefault(node["name"], []).append(node)

    def statuses(label, name=None):
        out = []
        for node in nodes:
            if node["label"] == label or (name and node["name"] == name
                                          and not node["override"]):
                if "status" in node["props"]:
                    out.append(node["props"]["status"].strip('"'))
        return out

    def flip_guard(label, name, node):
        st = node["props"].get("status", "").strip('"')
        if st in ("okay", "ok"):
            missing = []
            if "clocks" not in node["props"]:
                missing.append("clocks")
            if "pinctrl-0" not in node["props"]:
                missing.append("pinctrl")
            errors.append(
                f'flip okay sem clocks/pinctrl: {label} ({name}) '
                f'status="{st}" missing={missing or ["re-audit"]}')

    for label, (name, compat, irq, want) in BUSES.items():
        found = defs.get(name, [])
        if len(found) != want:
            errors.append(
                f"{label}: {len(found)} definition(s) of {name}, "
                f"expected exactly {want}")
            continue
        if label == "spi3":
            labelled = [n for n in found if n["label"] == "spi3"]
            merges = [n for n in found if n["label"] != "spi3"]
            if len(labelled) != 1 or len(merges) != 1:
                errors.append(
                    f"spi3: {len(labelled)} labelled + {len(merges)} "
                    "merge node(s), expected exactly 1 + 1")
                continue
            for node in merges:
                extra = set(node["props"]) - {"status"}
                if extra:
                    errors.append(
                        f"spi3: merge node redeclares {sorted(extra)}; "
                        "single definition lives in mt6899-i2c-spi.dtsi")
                if node["props"].get("status", "").strip('"') != "disabled":
                    errors.append("spi3: merge node without "
                                  'status="disabled"')
            found = labelled
        for node in found:
            props = node["props"]
            if compat not in props.get("compatible", ""):
                errors.append(f"{label}: compatible {props.get('compatible')!r}"
                              f" != {compat}")
            if irq not in re.findall(r"\d+", props.get("interrupts", "")):
                errors.append(f"{label}: IRQ {irq} not in interrupts "
                              f"{props.get('interrupts')!r}")
            if name.split("@")[1] not in props.get("reg", ""):
                errors.append(f"{label}: reg lacks {name.split('@')[1]}")
            if "status" not in props:
                errors.append(f"{label}: definition without status")
            flip_guard(label, name, node)
            # Provider state pinned: re-audit before wiring any.
            if label.startswith("spi"):
                for prov in ("clocks", "pinctrl-0"):
                    if prov in props:
                        errors.append(f"{label}: unaudited {prov} reference; "
                                      "re-audit providers before wiring")
            else:
                if "clocks" not in props:
                    errors.append(f"{label}: clocks reference lost")
                if "pinctrl-0" in props:
                    errors.append(f"{label}: unaudited pinctrl-0 reference; "
                                  "re-audit providers before wiring")
        for node in nodes:
            if node["override"] and node["label"] == label:
                flip_guard(label, name, node)
        for st in statuses(label, name):
            if st != "disabled":
                errors.append(f'{label}: status "{st}" != "disabled"')
        if not statuses(label, name):
            errors.append(f"{label}: no status assignment found")

    for label in CHILDREN + WRAPS:
        sts = statuses(label)
        if not sts:
            errors.append(f"{label}: child/provider not found or no status")
        for st in sts:
            if st != "disabled":
                errors.append(f'{label}: status "{st}" != "disabled"')
        for node in nodes:
            if node["label"] == label:
                flip_guard(label, node["name"], node)

    for fname in LANE_FILES:
        fpath = dts_dir / fname
        if fpath.is_file() and SPI3_FP_RE.search(fpath.read_text(
                errors="replace")):
            errors.append(f"{fname}: claims spi3 = fingerprint "
                          "(contested; fingerprint is spi2)")

    frag_path = root / "arch/arm64/configs/rodin-73-i2c-spi.config"
    def_path = root / "arch/arm64/configs/rodin_defconfig"
    if not frag_path.is_file() or not def_path.is_file():
        errors.append("config fragment or rodin_defconfig missing")
    else:
        frag = parse_config(frag_path.read_text(), "fragment", errors)
        defc = parse_config(def_path.read_text(), "defconfig", errors)
        for sym, want in (("I2C", "y"), ("I2C_MT65XX", "m"),
                          ("SPI", "y"), ("SPI_MT65XX", "m")):
            if frag.get(sym) != want:
                errors.append(f"fragment: CONFIG_{sym}={frag.get(sym)!r} "
                              f"!= {want!r}")
        for sym in ("I2C_MT65XX", "SPI_MT65XX"):
            if defc.get(sym) not in ("y", "m"):
                errors.append(f"defconfig: CONFIG_{sym}={defc.get(sym)!r} "
                              "must be present (y or m)")
            elif defc[sym] != frag.get(sym):
                warns.append(f"CONFIG_{sym}: defconfig ={defc[sym]} vs "
                             f"fragment ={frag.get(sym)} (known divergence, "
                             "nodes disabled, nothing probes)")
    return errors, warns


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    args = ap.parse_args(argv)
    root = Path(args.root)
    if not (root / DTS_REL / "mt6899-rodin.dts").is_file():
        print(f"FAIL: no mt6899-rodin.dts under {root}", file=sys.stderr)
        return 2
    errors, warns = check(root)
    for w in warns:
        print(f"WARN: {w}")
    if errors:
        for e in errors:
            print(f"FAIL: {e}", file=sys.stderr)
        return 1
    print("PASS: i2c0/5/6/10 spi1 spi3 spi2 + children disabled, "
          "single spi@11011800, flip guard armed (NAO-FLASHABLE HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
