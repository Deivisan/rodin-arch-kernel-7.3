#!/usr/bin/env python3
# Fail-closed transversal (lane F8): every provider node in the
# mt6899 DTS/DTSI set stays disabled -- no flip to "okay", explicit
# or by omission.  NAO-FLASHABLE, HW=0.
#
# A provider is a node declaring a provider property (#*-cells
# other than the bus #address/#size-cells, gpio/interrupt-
# controller, regulator-name, clock-output-names) or a provider
# compatible (fixed-clock/fixed-factor-clock/regulator-fixed).
# Such a node passes only if it, or an ancestor in the same file
# (or the &label target of an ancestor override), carries exactly
# one status = "disabled".  Implicit status is DT "okay", so a
# provider with no disabled ancestor is a flip by omission.
#
# Sole implicit allowlist, exact labels in mt6899.dtsi only: gic
# (interrupt provider for the one enabled uart0) and the fixed
# clocks clk26m/clk13m/ulposc.  They must stay implicit; giving
# them an explicit status forces a reviewed lane, not a drive-by.
#
# Anti-flip, transversal: the only status = "okay"/"ok" in the
# whole set is &uart0 in mt6899-rodin.dts, exactly once; duplicate
# status in one node (last-wins hiding), /delete-property/ and
# /delete-node/ are rejected; *-shape.dts fixtures (implicit-okay
# provider stubs) must never be #included by a scanned file.
# Floors on files/providers/disabled keep deletion from going
# green.  Flip a provider only with provider+proof and Deivison OK.
#
# Usage: check-rodin-providers-disabled.py [--dts-dir D]
#        (default: in-tree arch/arm64/boot/dts/mediatek)
import argparse
import pathlib
import re
import sys

ALLOW_IMPLICIT = {"gic", "clk26m", "clk13m", "ulposc"}
ALLOW_FILE = "mt6899.dtsi"
OKAY_FILE = "mt6899-rodin.dts"
OKAY_LABEL = "uart0"
PROVIDER_COMPAT = {"fixed-clock", "fixed-factor-clock",
                   "regulator-fixed"}
BUS_CELLS = {"#address-cells", "#size-cells"}
MIN_FILES, MIN_PROVIDERS, MIN_DISABLED = 25, 100, 90


def strip_comments(text):
    """Blank /* */ and // comments, string-aware, keep newlines."""
    out, i, instr = [], 0, False
    while i < len(text):
        c = text[i]
        if instr:
            out.append(c)
            instr = c != '"'
            i += 1
        elif c == '"':
            instr = True
            out.append(c)
            i += 1
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            j = len(text) if j < 0 else j + 2
            out.append("".join("\n" if ch == "\n" else " "
                               for ch in text[i:j]))
            i = j
        elif text.startswith("//", i):
            j = text.find("\n", i)
            j = len(text) if j < 0 else j
            out.append(" " * (j - i))
            i = j
        else:
            out.append(c)
            i += 1
    return "".join(out)


class Node:
    def __init__(self, header, fname, line, parent):
        self.header, self.fname, self.line = header, fname, line
        self.parent, self.props = parent, []
        self.labels = re.findall(r"([A-Za-z_][\w-]*)\s*:(?!=)", header)
        m = re.search(r"&([A-Za-z_][\w-]*)", header)
        self.ref = m.group(1) if m else None
        tail = re.sub(r"([A-Za-z_][\w-]*\s*:\s*)+", "", header).strip()
        self.name = tail.split()[0] if tail else header

    def status_values(self):
        vals = []
        for prop in self.props:
            m = re.match(r'status\s*=\s*"([^"]*)"\s*$', prop)
            if m:
                vals.append(m.group(1))
            elif re.match(r"status\b", prop):
                vals.append("<malformed>")
        return vals

    def provider_kinds(self):
        kinds = []
        for prop in self.props:
            name = prop.split("=")[0].strip()
            if re.fullmatch(r"#[\w,-]+-cells", name) \
                    and name not in BUS_CELLS:
                kinds.append(name)
            elif name in ("gpio-controller", "interrupt-controller",
                          "regulator-name", "clock-output-names"):
                kinds.append(name)
            elif name == "compatible":
                for compat in re.findall(r'"([^"]+)"', prop):
                    if compat in PROVIDER_COMPAT:
                        kinds.append(compat)
        return kinds


def parse(text, fname):
    """Brace-stack parse: nodes with direct props only."""
    nodes, stack, buf, line, instr = [], [], "", 1, False
    for c in text:
        if c == "\n":
            line += 1
        if instr:
            buf += c
            instr = c != '"'
        elif c == '"':
            instr = True
            buf += c
        elif c == "{":
            header = " ".join(buf.split())
            node = Node(header, fname, line,
                        stack[-1] if stack else None)
            nodes.append(node)
            stack.append(node)
            buf = ""
        elif c == "}":
            if stack:
                stack.pop()
            buf = ""
        elif c == ";":
            if stack and buf.strip():
                stack[-1].props.append(" ".join(buf.split()))
            buf = ""
        else:
            buf += c
    return nodes, bool(stack)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dts-dir", type=pathlib.Path, default=None)
    args = ap.parse_args()
    dts = args.dts_dir or (pathlib.Path(__file__).resolve().parents[1]
                           / "arch/arm64/boot/dts/mediatek")
    errors = []
    files = sorted(p for p in dts.glob("mt6899*.dts*")
                   if not p.name.endswith("-shape.dts"))
    if len(files) < MIN_FILES:
        errors.append(f"only {len(files)} DTS files (<{MIN_FILES})")
    all_nodes = []
    for path in files:
        raw = path.read_text(errors="strict")
        for inc in re.findall(r'#include\s*"([^"]+)"', raw):
            if inc.endswith("-shape.dts"):
                errors.append(f"{path.name}: includes shape fixture "
                              f"{inc} (implicit-okay providers)")
        nodes, unclosed = parse(strip_comments(raw), path.name)
        if unclosed:
            errors.append(f"{path.name}: unclosed brace")
        all_nodes += nodes

    # label -> disabled? from its definition node (not &override)
    label_disabled = {}
    for node in all_nodes:
        if node.ref is None:
            for label in node.labels:
                if node.status_values() == ["disabled"]:
                    label_disabled[label] = True

    def covered(node):
        cur = node
        while cur is not None:
            if cur.status_values() == ["disabled"]:
                return True
            if cur.ref and label_disabled.get(cur.ref):
                return True
            cur = cur.parent
        return False

    providers = disabled = okay_seen = 0
    for node in all_nodes:
        where = f"{node.fname}:{node.line} {node.header}"
        vals = node.status_values()
        if len(vals) > 1:
            errors.append(f"{where}: duplicate status {vals}")
        for prop in node.props:
            if prop.startswith(("/delete-property/",
                                "/delete-node/")):
                errors.append(f"{where}: {prop} (status hiding)")
        for val in vals:
            if val in ("okay", "ok"):
                okay_seen += 1
                if not (node.fname == OKAY_FILE
                        and node.ref == OKAY_LABEL):
                    errors.append(f"{where}: status flip to {val!r} "
                                  f"(only &{OKAY_LABEL} may be okay)")
            elif val != "disabled":
                errors.append(f"{where}: status {val!r} not disabled")
        kinds = node.provider_kinds()
        if not kinds:
            continue
        providers += 1
        if set(node.labels) & ALLOW_IMPLICIT \
                and node.fname == ALLOW_FILE and node.ref is None:
            if vals:
                errors.append(f"{where}: allowlisted implicit "
                              f"provider gained status {vals}")
            continue
        if covered(node):
            disabled += 1
        else:
            errors.append(f"{where}: provider {kinds} not disabled "
                          f"(implicit okay = flip by omission)")
    if okay_seen != 1:
        errors.append(f"expected exactly 1 okay (&{OKAY_LABEL}), "
                      f"saw {okay_seen}")
    if providers < MIN_PROVIDERS:
        errors.append(f"only {providers} providers "
                      f"(<{MIN_PROVIDERS}): surface deleted?")
    if disabled < MIN_DISABLED:
        errors.append(f"only {disabled} disabled providers "
                      f"(<{MIN_DISABLED})")
    for err in errors:
        print(f"FAIL: {err}", file=sys.stderr)
    if errors:
        return 1
    print(f"providers-disabled OK: {providers} providers, "
          f"{disabled} disabled, {len(ALLOW_IMPLICIT)} implicit "
          f"allowlisted, 1 okay (&{OKAY_LABEL}), {len(files)} files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
