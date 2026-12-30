#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Consolidated DTS integrity gate for mt6899-rodin (Linux 7.3).

NAO-FLASHABLE, HW=0.  Read-only: parses the include closure of
mt6899-rodin.dts as text (no dtc, no hardware) and fails closed if
any of these invariants break:

  1. Exactly one effective status="okay" node: &uart0.  Every other
     compatible-bearing node is explicitly disabled or sits under a
     disabled ancestor (a missing status means "okay" in DT, so an
     implicit-okay compatible node is a failure, not a pass).
  2. No orphan .dtsi fragments, no duplicate includes.
  3. No duplicate labels; every &phandle / &label override resolves.
     Local #define must be simple numeric: a structural/alias
     macro ('#define FLIP status = "okay"', '#define ST status')
     expands in cpp but is invisible to this parser.
  4. GPIO143/144 double-claim guard: the only pinmux claim is
     i2c3-pins SCL3/SDA3, no pcie pinmux group, no <&pio 143/144>
     gpio-specifier consumer, no pinctrl-0 consumer anywhere, and
     i2c3/nfc/pcie0/pio all stay disabled (owner unresolved).
  5. 0x10005000 double-claim guard: exactly the known claimants
     (pio reg[0], nested gpio@10005000, consys reg[2]) describe the
     window and every one of them stays disabled.
  6. No pin is claimed by two pinmux groups.

Usage: check-rodin-dts-integrity.py [--dts-dir DIR] [--verbose]
Exit 0 = PASS, 1 = FAIL.
"""
import argparse
import re
import sys
from pathlib import Path

ENTRY = "mt6899-rodin.dts"
WINDOW = (0x10005000, 0x10006000)
EXPECTED_WINDOW_CLAIMANTS = {"pio", "gpio", "consys"}


class Node:
    __slots__ = ("name", "label", "labels", "props", "children", "parent")

    def __init__(self, name, label=None):
        self.name, self.label = name, label
        self.labels = {label} if label else set()
        self.props = {}          # name -> list of value tokens
        self.children = {}       # name -> Node
        self.parent = None

    def path(self):
        parts, n = [], self
        while n is not None and n.name != "/":
            parts.append(n.name)
            n = n.parent
        return "/" + "/".join(reversed(parts))


def strip_comments(text):
    out, i, n = [], 0, len(text)
    while i < n:
        if text.startswith("/*", i):
            j = text.find("*/", i + 2)
            i = n if j < 0 else j + 2
        elif text.startswith("//", i):
            j = text.find("\n", i)
            i = n if j < 0 else j
        elif text[i] == '"':
            j = i + 1
            while j < n and text[j] != '"':
                j += 2 if text[j] == "\\" else 1
            out.append(text[i:j + 1])
            i = j + 1
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def expand(dts_dir, errors):
    """Return (merged text, closure list). Local includes only."""
    closure, seen = [], {}

    def rec(fname):
        if fname in seen:
            errors.append(f"duplicate include: {fname}")
            return ""
        # Containment on the resolved path: "../x", an absolute
        # include, or a symlink inside dts_dir pointing outside
        # would otherwise read a file that is not in the tree and
        # mask a missing/wrong fragment (is_file follows links).
        # Same guard as check-rodin-dts-disabled-coerente.py.
        path = (dts_dir / fname).resolve()
        if dts_dir.resolve() not in path.parents:
            errors.append(f"include fora do dts-dir: {fname}")
            return ""
        if not path.is_file():
            errors.append(f"missing include: {fname}")
            return ""
        seen[fname] = True
        closure.append(fname)
        text = strip_comments(path.read_text(errors="replace"))
        # Fail closed on include forms this parser does not expand:
        # dtc's /include/ "..." and cpp variants (# include,
        # computed #include MACRO, angle include outside
        # dt-bindings/, line continuation) pull a fragment into
        # the DTB that the closure/status checks never see; a
        # .dts fragment is also invisible to the orphan check,
        # which only covers *.dtsi.  Only the canonical forms
        # below are expanded (quoted) or known-safe (dt-bindings
        # headers, whose macros cannot flip a node unseen: a
        # macro status value is a non-standard status, a macro
        # node invocation is an unexpected top-level token).
        probe = re.sub(r'"(?:[^"\\]|\\.)*"', '""', text)
        if re.search(r'/\s*include\s*/', probe):
            errors.append(f"/include/ nao expandido: {fname}")
        if "\\\n" in probe:
            errors.append(f"continuacao de linha nao suportada: {fname}")
        for m in re.finditer(r'(?m)^[ \t]*#[ \t]*include\b[^\n]*', text):
            line = m.group(0)
            if re.fullmatch(r'[ \t]*#include[ \t]*"[^"]*"[ \t]*', line):
                continue
            if re.fullmatch(
                    r'[ \t]*#include[ \t]*<dt-bindings/[^>]+>[ \t]*', line):
                continue
            errors.append(
                f"include nao-canonico nao expandido: {fname}: "
                f"{line.strip()}")
        # Local #define lines are dropped below, but cpp expands
        # them first: '#define FLIP status = "okay"' + '&i2c3 {
        # FLIP; };' flips a node this parser only sees as a bare
        # "FLIP" property, and '#define ST status' + 'ST =
        # "okay";' hides the key the same way (fail-open; the
        # coerente checker already gates this).  Only a simple
        # numeric define (GIC_SPI 0, the only kind in the tree)
        # is provable; anything else fails closed.
        for m in re.finditer(r'(?m)^[ \t]*#[ \t]*define[ \t]+'
                             r'[A-Za-z_]\w*(\([^)]*\))?[ \t]*(.*)$',
                             text):
            body = m.group(2).strip()
            if m.group(1) or (body and not re.fullmatch(
                    r'-?(?:0[xX][0-9a-fA-F]+|\d+)[uUlL]*', body)):
                errors.append(
                    f"#define nao provavel (so numerico simples): "
                    f"{fname}: {m.group(0).strip()!r}")
        text = re.sub(r'#include\s*<[^>]*>', "", text)  # dt-bindings
        text = re.sub(r'#include\s*"([^"]+)"',
                      lambda m: rec(m.group(1)), text)
        return re.sub(r'(?m)^\s*#.*$', "", text)  # defines/guards

    return rec(ENTRY), closure


TOKEN = re.compile(r'''
    "(?:[^"\\]|\\.)*"          # string
  | &[A-Za-z_][\w-]*           # phandle / override target
  | /[A-Za-z][\w-]*            # /dts-v1/ style
  | [A-Za-z_#][\w,.\-]*        # identifier / property name
  | 0[xX][0-9a-fA-F]+|[0-9][0-9a-fA-F]*  # number / unit-addr
  | [{}=;<>,()@:/+\-*|&!~]     # punctuation
''', re.X)


class Parser:
    def __init__(self, text, errors):
        self.toks = TOKEN.findall(strip_comments(text))
        self.i, self.errors = 0, errors
        self.labels = {}       # label -> Node
        self.dup_labels = []
        self.refs = []         # &label phandle references
        self.overrides = []    # (label, body Node) in order
        self.status_assignments = []  # (owner label/name, value)

    def peek(self, k=0):
        j = self.i + k
        return self.toks[j] if j < len(self.toks) else None

    def next(self):
        t = self.peek()
        self.i += 1
        return t

    def collect_labels(self, root):
        """Labels count only on the attached tree; detached merge
        bodies would otherwise register discarded node objects."""
        self.labels, self.dup_labels = {}, []
        for node in self.walk(root):
            for lbl in node.labels:
                if lbl in self.labels and self.labels[lbl] is not node:
                    self.dup_labels.append(lbl)
                else:
                    self.labels[lbl] = node

    def parse(self):
        root = Node("/")
        while self.peek() is not None:
            t = self.peek()
            if t.startswith("&"):
                self.next()
                body = self.parse_body(t[1:])
                self.overrides.append((t[1:], body))
            elif t == "/":
                self.next()
                self.merge(root, self.parse_body("/"))
            elif t.startswith("/"):
                while self.peek() not in (None, ";"):
                    self.next()
                self.next()  # ;
            else:
                self.errors.append(f"unexpected top-level token: {t!r}")
                self.next()
        # Overrides may define labels later overrides target
        # (&pio { gpio: ... } then &gpio { ... }): iterate to fixpoint.
        pending = list(self.overrides)
        while pending:
            self.collect_labels(root)
            ready = [(l, b) for l, b in pending if l in self.labels]
            if not ready:
                for label, _ in pending:
                    self.errors.append(
                        f"override of undefined label &{label}")
                break
            for label, body in ready:
                self.merge(self.labels[label], body)
                pending.remove((label, body))
        self.collect_labels(root)
        return root

    def parse_body(self, owner):
        """Parse '{ ... };' into a detached Node."""
        node = Node(owner)
        if self.next() != "{":
            self.errors.append(f"expected '{{' after {owner}")
            return node
        while self.peek() not in (None, "}"):
            self.parse_member(node)
        self.next()  # }
        if self.peek() == ";":
            self.next()
        return node

    def parse_member(self, parent):
        t = self.peek()
        if t is None:
            return
        if t.startswith("&"):  # nested override, e.g. inside / { }
            self.next()
            self.overrides.append((t[1:], self.parse_body(t[1:])))
            return
        # label: name {  |  name {  |  name = value;  |  name;
        label = None
        if self.peek(1) == ":":
            label = self.next()
            self.next()  # :
            t = self.peek()
        name = self.next()
        if self.peek() == "@":
            self.next()
            name = f"{name}@{self.next()}"
        if self.peek() == "{":
            child = parent.children.get(name)
            if child is None:
                child = Node(name, label)
                child.parent = parent
                parent.children[name] = child
            elif label:
                child.labels.add(label)
                if not child.label:
                    child.label = label
            body = self.parse_body(name)  # labels register on merge
            self.merge(child, body)
        elif self.peek() == "=":
            self.next()
            value = []
            depth = 0
            while self.peek() is not None:
                tok = self.next()
                if tok in ("<", "(", "["):
                    depth += 1
                elif tok in (">", ")", "]"):
                    depth -= 1
                if tok == ";" and depth <= 0:
                    break
                value.append(tok)
                if tok.startswith("&"):
                    self.refs.append(tok[1:])
            parent.props[name] = value
            if name == "status":
                val = value[0].strip('"') if value else ""
                self.status_assignments.append(
                    (parent.label or parent.name, val))
        elif self.peek() == ";":
            self.next()
            parent.props[name] = []
        else:
            self.errors.append(
                f"unparsable member {name!r} in {parent.name}")

    def merge(self, dst, src):
        for k, v in src.props.items():
            dst.props[k] = v
        for name, child in src.children.items():
            if name in dst.children:
                keep = dst.children[name]
                keep.labels |= child.labels
                if child.label and not keep.label:
                    keep.label = child.label
                self.merge(keep, child)
            else:
                child.parent = dst
                dst.children[name] = child

    def walk(self, node):
        yield node
        for c in node.children.values():
            yield from self.walk(c)


def num(tok):
    try:
        return int(tok, 0)
    except (ValueError, TypeError):
        return None


def reg_windows(node):
    """(addr, size) pairs from 4-cell reg groups; macros skipped."""
    toks = node.props.get("reg", [])
    out, group = [], None
    for tok in toks:
        if tok == "<":
            group = []
        elif tok == ">":
            if group is not None and len(group) == 4:
                vals = [num(g) for g in group]
                if all(v is not None for v in vals):
                    out.append(((vals[0] << 32) | vals[1],
                                (vals[2] << 32) | vals[3]))
            group = None
        elif group is not None:
            group.append(tok)
    return out


def effective_status(node):
    n = node
    while n is not None:
        if "status" in n.props:
            v = n.props["status"]
            return v[0].strip('"') if v else ""
        n = n.parent
    return None  # implicit okay


def is_structural(node):
    """Nodes DT semantics enable by design, exact path+compatible
    only (lane07 caca2): a simple-bus/fixed-clock compatible on any
    other node, or mixed with a device compatible, is an implicit
    flip, not structural."""
    compat = {c for t in node.props.get("compatible", [])
              for c in re.findall(r'"([^"]+)"', t)}
    path = node.path()
    if path == "/":
        return compat <= {"xiaomi,rodin", "mediatek,mt6899"}
    if path in ("/soc", "/odm"):
        return compat == {"simple-bus"} and "reg" not in node.props
    if path.startswith("/cpus/cpu@"):
        return compat == {"arm,armv8"}
    return (path, frozenset(compat)) in {
        ("/cpus/idle-states",
         frozenset({"mediatek,mt6899-idle-states"})),
        ("/psci", frozenset({"arm,psci-1.0"})),
        ("/timer", frozenset({"arm,armv8-timer"})),
        ("/interrupt-controller@c400000",
         frozenset({"arm,gic-v3"})),
        ("/clk26m", frozenset({"fixed-clock"})),
        ("/clk13m", frozenset({"fixed-clock"})),
        ("/ulposc", frozenset({"fixed-clock"})),
    }


def check(dts_dir, verbose=False):
    errors, warns = [], []
    text, closure = expand(dts_dir, errors)
    on_disk = {p.name for p in dts_dir.glob("*.dtsi")}
    orphans = sorted(on_disk - set(closure))
    if orphans:
        errors.append(f"orphan .dtsi not in include closure: {orphans}")

    parser = Parser(text, errors)
    root = parser.parse()
    nodes = list(parser.walk(root))
    labels = parser.labels

    if parser.dup_labels:
        errors.append(f"duplicate labels: {sorted(set(parser.dup_labels))}")
    undefined = sorted({r for r in parser.refs if r not in labels})
    if undefined:
        errors.append(f"undefined phandle references: {undefined}")

    # 1. exactly one okay, and it is uart0; no implicit-okay compatible
    okay_textual = [o for o, v in parser.status_assignments if v == "okay"]
    if okay_textual != ["uart0"]:
        errors.append(
            f'status="okay" assignments must be exactly [&uart0], '
            f"got {okay_textual}")
    bad_values = sorted({v for _, v in parser.status_assignments
                         if v not in ("okay", "disabled")})
    if bad_values:
        errors.append(f"non-standard status values: {bad_values}")
    okay_nodes, implicit = [], []
    for n in nodes:
        if "compatible" not in n.props:
            continue
        st = effective_status(n)
        if st == "okay":
            okay_nodes.append(n)
        elif st is None and not is_structural(n):
            implicit.append(n)
    if [n.label for n in okay_nodes] != ["uart0"]:
        errors.append("effective okay compatible nodes must be exactly "
                      f"[uart0], got {[(n.label, n.path()) for n in okay_nodes]}")
    if implicit:
        errors.append("compatible nodes with implicit okay (no status, "
                      "no disabled ancestor): "
                      f"{[(n.label, n.path()) for n in implicit]}")

    # 4/6. pinmux claims
    pin_claims = {}   # pin -> [(group label, function)]
    for n in nodes:
        for tok in n.props.get("pinmux", []):
            m = re.fullmatch(r"PINMUX_GPIO(\d+)__FUNC_(\w+)", tok)
            if m:
                pin_claims.setdefault(int(m.group(1)), []).append(
                    (n.label or n.name, m.group(2)))
    for pin, claims in sorted(pin_claims.items()):
        if len(claims) > 1:
            errors.append(f"GPIO{pin} claimed by multiple groups: {claims}")
    for pin, func in ((143, "SCL3"), (144, "SDA3")):
        if pin_claims.get(pin) != [("i2c3_pins", func)]:
            errors.append(
                f"GPIO{pin} claim must be exactly i2c3_pins/{func} "
                f"(pcie0 PERSTN/CLKREQN rival claim unresolved), "
                f"got {pin_claims.get(pin)}")
    pcie_groups = [n.label or n.name for n in nodes
                   if "pinmux" in n.props
                   and "pcie" in (n.label or n.name).lower()]
    if pcie_groups:
        errors.append(f"pcie pinmux group described despite unresolved "
                      f"GPIO143/144 owner: {pcie_groups}")
    pinctrl0 = [n.path() for n in nodes if "pinctrl-0" in n.props]
    if pinctrl0:
        errors.append(f"pinctrl-0 consumers present (pio unproven): {pinctrl0}")
    for n in nodes:
        for prop, toks in n.props.items():
            for i, a in enumerate(toks):
                if a != "&pio":
                    continue
                # Pin cell may be hex (0x8f == 143), parenthesised, a
                # macro, or a constant expression: a decimal-string
                # compare lets all of those claim GPIO143/144 unseen.
                # Parse it numerically and fail closed on anything
                # that cannot be proven to be another pin.
                j = i + 1
                while j < len(toks) and toks[j] == "(":
                    j += 1
                if j >= len(toks) or toks[j] in (">", ","):
                    continue  # bare <&pio>: no pin claimed
                pin = num(toks[j])
                k = j + 1
                while k < len(toks) and toks[k] == ")":
                    k += 1
                if pin is None or (k < len(toks) and toks[k] in
                                   ("+", "-", "*", "/", "|", "^", "~", "<")):
                    errors.append(
                        f"<&pio {toks[j]} ...> consumer in {n.path()} "
                        f"{prop} has a pin cell that cannot be proven "
                        "to avoid unresolved GPIO143/144")
                elif pin in (143, 144):
                    errors.append(
                        f"<&pio {pin}> consumer in {n.path()} {prop} "
                        "claims unresolved GPIO143/144")
    for lbl in ("pio", "i2c3", "nfc_nxp", "pcie0"):
        node = labels.get(lbl)
        if node is None:
            errors.append(f"expected label &{lbl} missing")
        elif effective_status(node) != "disabled":
            errors.append(f"&{lbl} must stay disabled, got "
                          f"{effective_status(node)!r}")

    # 5. 0x10005000 window claimants
    claimants = {}
    for n in nodes:
        for addr, size in reg_windows(n):
            if addr < WINDOW[1] and addr + max(size, 1) > WINDOW[0]:
                claimants[n.label or n.name] = (n, addr, size)
    if set(claimants) != EXPECTED_WINDOW_CLAIMANTS:
        errors.append(
            f"0x10005000 window claimants must be exactly "
            f"{sorted(EXPECTED_WINDOW_CLAIMANTS)}, got "
            f"{sorted(claimants)}")
    for lbl, (n, addr, size) in sorted(claimants.items()):
        if effective_status(n) != "disabled":
            errors.append(
                f"0x10005000 claimant &{lbl} ({n.path()} "
                f"reg {addr:#x}+{size:#x}) must stay disabled, got "
                f"{effective_status(n)!r}")

    stats = (f"files={len(closure)} orphans={len(orphans)} "
             f"labels={len(labels)} refs={len(parser.refs)} "
             f"nodes={len(nodes)} okay={[n.label for n in okay_nodes]} "
             f"pinmux_pins={len(pin_claims)} "
             f"window_claimants={sorted(claimants)}")
    if verbose or not errors:
        print(stats)
    for w in warns:
        print(f"WARN: {w}")
    for e in errors:
        print(f"FAIL: {e}")
    print("PASS: dts integrity (1 okay uart0, rest disabled, no "
          "orphans/dup labels/undefined phandles, GPIO143/144 + "
          "0x10005000 double-claims fail-closed)"
          if not errors else f"FAIL: {len(errors)} integrity error(s)")
    return 1 if errors else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dts-dir", type=Path, default=(
        Path(__file__).resolve().parent.parent
        / "arch/arm64/boot/dts/mediatek"))
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args(argv)
    if not (args.dts_dir / ENTRY).is_file():
        print(f"FAIL: {ENTRY} not found in {args.dts_dir}")
        return 1
    return check(args.dts_dir, args.verbose)


if __name__ == "__main__":
    sys.exit(main())
