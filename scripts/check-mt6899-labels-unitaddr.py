#!/usr/bin/env python3
"""Fail-closed audit: labels, node names, unit-address vs reg (mt6899 DTS).

Usage: check-mt6899-labels-unitaddr.py <dts-dir> [top.dts]

Expands local #include "..." from the top DTS (default mt6899-rodin.dts),
parses the merged tree and reports, with file:line:

  ERROR  duplicate label definition
  ERROR  &label reference to an undefined label
  ERROR  missing/unreadable include, unparseable structure, empty tree
  ERROR  reg first address != unit-address
  ERROR  reg not plain cells (macro/garbage token: unchecked reg
         must never pass as WARN) or malformed #address/#size-cells
         (not exactly one plain cell: no silent default fallback)
  ERROR  reg arity: empty, or cell count not a multiple of the
         parent stride (#address-cells + #size-cells) -- a truncated
         last entry would be read shifted by dtc/kernel; reg-names
         without reg, duplicated, or count != reg entries
  ERROR  ranges/dma-ranges truncated: cell count not a multiple of
         (own #address-cells + parent #address-cells + own
         #size-cells); empty (identity mapping) stays valid
  ERROR  interrupts with no resolvable interrupt-parent chain to a
         node carrying #interrupt-cells, or token count not a
         multiple of #interrupt-cells (macros count as one cell)
  WARN   sibling reg ranges overlapping (syscon alias in real tree)
  ERROR  status = "okay"/"ok" on anything but the uart0 label
  ERROR  compatible node with no status (enabled by default) except
         structural containers listed in NO_STATUS_OK and uart0
  WARN   node with reg but no unit-address (or vice versa)
  WARN   same node path defined more than once (dtc merges silently)
  ERROR  node name with '_' (generic DT names use '-'; labels may
         keep '_', e.g. mt6685_rtc: rtc { })
  WARN   node name uppercase / unit-address with leading zeros or
         uppercase hex (dtc style)
  WARN   .dtsi in the dir not reachable from the top DTS (orphan)

Exit 0 only if no ERROR.  WARNs are printed but do not fail, except
with --strict-warn.  NAO-FLASHABLE: read-only, never touches hardware.
"""
import os
import re
import sys

# Compatible-bearing containers that legitimately carry no status:
# they are buses/clock containers, not probed peripherals.  Keyed by
# node name (without unit-address).  Keep this list explicit and
# small -- a new entry must be justified in the lane STAGING.md.
NO_STATUS_OK = {
    "soc", "cpus", "cpu-map", "cluster0", "cluster1", "cluster2",
    "reserved-memory", "chosen", "aliases", "memory",
    "interrupt-controller", "clocks", "clock-controller",
    "pinctrl", "gpio-controller", "power-controller",
    "firmware", "psci", "timer", "idle-states", "opp-table",
    "thermal-zones", "cooling-maps", "ports", "port", "endpoint",
    "leds", "regulators", "fixed-regulator",
    "cpu", "odm",  # cpu nodes + vendor odm container: not probed
}
# Compatible strings that are never status-gated peripherals.
NO_STATUS_COMPAT = {"arm,idle-state", "fixed-clock"}
ALLOWED_OKAY_LABEL = "uart0"
# Exact (path, reg-addr, unit) triples where unit-address != reg is the
# upstream MediaTek xsphy convention (unit = PHY block base, reg = the
# xhci-facing sub-block; same shape as mt8195.dtsi u3phy0).  Any other
# mismatch, or a changed value here, is an ERROR.
UNIT_REG_ALLOW = {
    ("/soc/usb-phy0@11c90000", 0x11C93000, 0x11C90000),
    ("/soc/usb-phy0@11c90000/usb3-phy0@11c93000", 0x11C93400, 0x11C93000),
    # Vendor-inherent (mt6899-apu.dtsi header): unit = apu_rpc reg,
    # first reg is sys_vlp.  Renaming breaks the vendor path and
    # scripts/check-rodin-apu-iommu-power-disabled.sh.
    ("/soc/apu-top-3@190f0000", 0x1C000000, 0x190F0000),
}

INC_RE = re.compile(r'^\s*#include\s+"([^"]+)"')
LABEL_RE = re.compile(r'^([A-Za-z_][A-Za-z0-9_]*)\s*:\s*(.*)$', re.S)
REF_RE = re.compile(r'^&\s*(?:\{\s*([^}]+)\}|([A-Za-z_][A-Za-z0-9_]*))$')
NODE_RE = re.compile(r'^([A-Za-z0-9][A-Za-z0-9,._+\-]*)(?:@([0-9A-Fa-f,]+))?$')


class Fail(Exception):
    pass


def expand(dts_dir, top):
    """Return (lines, included_files); lines = [(file, lineno, text)]."""
    out, included, stack = [], set(), []

    def walk(fname):
        path = os.path.join(dts_dir, fname)
        if not os.path.isfile(path):
            raise Fail(f"missing include: {fname}")
        if fname in stack:
            raise Fail(f"include cycle: {' -> '.join(stack + [fname])}")
        included.add(fname)
        stack.append(fname)
        with open(path, encoding="utf-8", errors="strict") as fh:
            for lineno, raw in enumerate(fh, 1):
                m = INC_RE.match(raw)
                if m:
                    walk(m.group(1))
                elif re.match(r"\s*#(include|define|undef|if|ifdef|"
                              r"ifndef|else|elif|endif|error)\b", raw):
                    continue  # preprocessor only; #address-cells is DTS
                else:
                    out.append((fname, lineno, raw.rstrip("\n")))
        stack.pop()

    walk(top)
    if not out:
        raise Fail("empty tree after include expansion")
    return out, included


def strip_comments(lines):
    """Blank /* */ and // comments, preserving strings and lines."""
    out, in_block = [], False
    for fname, lineno, text in lines:
        buf, i, in_str = [], 0, False
        while i < len(text):
            two = text[i:i + 2]
            if in_block:
                if two == "*/":
                    in_block, i = False, i + 2
                else:
                    i += 1
            elif in_str:
                buf.append(text[i])
                if text[i] == '"':
                    in_str = False
                i += 1
            elif two == "/*":
                in_block, i = True, i + 2
            elif two == "//":
                break
            else:
                buf.append(text[i])
                if text[i] == '"':
                    in_str = True
                i += 1
        out.append((fname, lineno, "".join(buf)))
    if in_block:
        raise Fail("unterminated /* comment")
    return out


class Node:
    __slots__ = ("path", "name", "unit", "labels", "props", "defs",
                 "parent", "children", "via_ref")

    def __init__(self, path, name, unit, parent):
        self.path, self.name, self.unit = path, name, unit
        self.labels, self.props, self.defs = [], {}, []
        self.parent, self.children, self.via_ref = parent, {}, False


def parse(lines):
    """Structural parse: statement before '{' = node, before ';' = prop."""
    labels = {}          # label -> Node
    errors, warns = [], []
    root = Node("/", "", None, None)
    stack = [root]
    pending_refs = []    # (label, file, line, [child statements]) resolved later
    buf, buf_origin = [], None

    def origin():
        return buf_origin or ("?", 0)

    def open_node(header):
        fname, lineno = origin()
        header = " ".join(header.split())
        if header in ("/", ""):
            stack.append(root)
            root.defs.append((fname, lineno))
            return
        node_labels = []
        while True:
            m = LABEL_RE.match(header)
            if not m:
                break
            node_labels.append(m.group(1))
            header = m.group(2).strip()
        m = REF_RE.match(header)
        if m:
            if m.group(2):  # &label
                target = labels.get(m.group(2))
                if target is None:
                    pending_refs.append((m.group(2), fname, lineno))
                    # Placeholder so children parse; merged at the end
                    # is unnecessary for checks keyed on real paths,
                    # but props under it (status) must be attributed.
                    target = Node(f"&{m.group(2)}", f"&{m.group(2)}",
                                  None, None)
                    target.via_ref = True
                    labels.setdefault(f"\0ref:{m.group(2)}", target)
                else:
                    target.via_ref = True
                stack.append(target)
                target.defs.append((fname, lineno))
                return
            raise Fail(f"{fname}:{lineno}: &{{path}} refs unsupported")
        m = NODE_RE.match(header)
        if not m:
            raise Fail(f"{fname}:{lineno}: unparseable node header "
                       f"{header!r}")
        name, unit = m.group(1), m.group(2)
        parent = stack[-1]
        seg = name + ("@" + unit if unit else "")
        path = (parent.path.rstrip("/") + "/" + seg) if parent.path != "/" \
            else "/" + seg
        node = parent.children.get(seg)
        if node is None:
            node = Node(path, name, unit, parent)
            parent.children[seg] = node
        elif node.defs:
            warns.append(f"node redefined (dtc merges): {path} at "
                         f"{fname}:{lineno}, first at "
                         f"{node.defs[0][0]}:{node.defs[0][1]}")
        node.defs.append((fname, lineno))
        for lab in node_labels:
            if lab in labels and labels[lab] is not node:
                prev = labels[lab]
                errors.append(
                    f"duplicate label {lab!r}: {fname}:{lineno} ({path}) "
                    f"vs {prev.defs[0][0]}:{prev.defs[0][1]} ({prev.path})")
            else:
                labels[lab] = node
                if lab not in node.labels:
                    node.labels.append(lab)
        if "_" in name:
            errors.append(f"node name with '_': {path} at {fname}:{lineno}")
        if name != name.lower():
            warns.append(f"node name not lowercase: {path} at "
                         f"{fname}:{lineno}")
        if unit:
            if unit != unit.lower():
                warns.append(f"unit-address uppercase hex: {path} at "
                             f"{fname}:{lineno}")
            if re.match(r"^0[0-9a-f]", unit):
                warns.append(f"unit-address leading zero: {path} at "
                             f"{fname}:{lineno}")
        stack.append(node)

    def add_prop(stmt):
        fname, lineno = origin()
        stmt = stmt.strip()
        if not stmt or stmt.startswith("/dts-v1/") or \
                stmt.startswith("/plugin/"):
            return
        if "=" in stmt:
            name, value = stmt.split("=", 1)
            name, value = name.strip(), value.strip()
        else:
            name, value = stmt, None
        if not re.match(r"^[#A-Za-z0-9][#A-Za-z0-9,._+\-]*$", name):
            raise Fail(f"{fname}:{lineno}: unparseable property {stmt!r}")
        stack[-1].props[name] = (value, fname, lineno)

    for fname, lineno, text in lines:
        i = 0
        while i < len(text):
            ch = text[i]
            if ch in "{};":
                stmt = "".join(buf)
                if ch == "{":
                    if buf_origin is None:
                        buf_origin = (fname, lineno)
                    open_node(stmt)
                elif ch == ";":
                    add_prop(stmt)
                else:
                    if len(stack) <= 1:
                        raise Fail(f"{fname}:{lineno}: unbalanced '}}'")
                    stack.pop()
                buf, buf_origin = [], None
                i += 1
            else:
                if buf_origin is None and not ch.isspace():
                    buf_origin = (fname, lineno)
                buf.append(ch)
                i += 1
        buf.append("\n")
    if len(stack) != 1:
        raise Fail(f"unbalanced braces: {len(stack) - 1} node(s) unclosed")
    for lab, fname, lineno in pending_refs:
        if lab not in labels:
            errors.append(f"&{lab} at {fname}:{lineno}: undefined label")
        else:
            # Attribute placeholder props (e.g. status) to the target.
            ph = labels.pop(f"\0ref:{lab}", None)
            if ph is not None:
                labels[lab].props.update(ph.props)
                labels[lab].defs.extend(ph.defs)
    return root, labels, errors, warns


def cells(value):
    """Integer cells of a <...> property value, or None if not plain."""
    if value is None:
        return None
    flat = " ".join(value.split())
    groups = re.findall(r"<([^>]*)>", flat)
    if not groups or re.sub(r"<[^>]*>", "", flat).strip(" ,"):
        return None
    out = []
    for tok in " ".join(groups).split():
        try:
            out.append(int(tok, 0))
        except ValueError:
            return None
    return out


def prop_cells(node, name, default):
    if name in node.props:
        vals = cells(node.props[name][0])
        if vals and len(vals) == 1:
            return vals[0]
    return default


def cell_tokens(value):
    """Tokens inside <...> groups (macro = 1 cell), or None.

    None when the value is not plain <...> groups of int/identifier
    tokens: an expression form this checker cannot count must fail
    closed, never pass uncounted.
    """
    if value is None:
        return None
    flat = " ".join(value.split())
    groups = re.findall(r"<([^>]*)>", flat)
    if not groups or re.sub(r"<[^>]*>", "", flat).strip(" ,"):
        return None
    toks = " ".join(groups).split()
    if any(not re.fullmatch(r"[A-Za-z_]\w*|0[xX][0-9A-Fa-f]+|\d+", t)
           for t in toks):
        return None
    return toks


def interrupt_cells(node, labels):
    """#interrupt-cells of node's interrupt parent, or None.

    Walks node+ancestors for interrupt-parent = <&label> (resolving
    &label placeholder ancestors to their real node), falling back
    to an ancestor interrupt-controller.  None = unresolvable: the
    interrupts tuple arity cannot be checked, so it must not pass.
    """
    seen, cur = set(), node
    while cur is not None and id(cur) not in seen:
        seen.add(id(cur))
        raw = (cur.props.get("interrupt-parent") or ("",))[0] or ""
        m = re.search(r"&([A-Za-z_]\w*)", raw)
        if m:
            target = labels.get(m.group(1))
            if target is None:
                return None
            vals = cells((target.props.get("#interrupt-cells")
                          or (None,))[0])
            return vals[0] if vals and len(vals) == 1 else None
        if "interrupt-controller" in cur.props and cur is not node:
            vals = cells((cur.props.get("#interrupt-cells")
                          or (None,))[0])
            if vals and len(vals) == 1:
                return vals[0]
        if cur.via_ref and cur.name.startswith("&"):
            cur = labels.get(cur.name[1:], cur.parent)
        else:
            cur = cur.parent
    return None


def walk_nodes(node):
    yield node
    for child in node.children.values():
        yield from walk_nodes(child)


def check(root, labels):
    errors, warns = [], []
    nodes = [n for n in walk_nodes(root) if n is not root]
    if not nodes:
        raise Fail("no nodes parsed")
    for node in [root] + nodes:
        for name in ("#address-cells", "#size-cells",
                     "#interrupt-cells"):
            if name in node.props:
                vals = cells(node.props[name][0])
                if not vals or len(vals) != 1:
                    fname, lineno = node.props[name][1], node.props[name][2]
                    errors.append(
                        f"{name} malformed (not one plain cell): "
                        f"{node.path} at {fname}:{lineno}")
    for node in nodes:
        fname, lineno = node.defs[0]
        parent = node.parent
        addr_cells = prop_cells(parent, "#address-cells", 2) \
            if parent is not None else 2
        size_cells = prop_cells(parent, "#size-cells", 1) \
            if parent is not None else 1
        reg = cells(node.props["reg"][0]) if "reg" in node.props else None
        if "reg" in node.props and reg is None:
            errors.append(f"reg not plain cells, unchecked: {node.path} "
                          f"at {fname}:{lineno}")
        unit_val = None
        if node.unit:
            try:
                unit_val = int(node.unit.split(",")[0], 16)
            except ValueError:
                errors.append(f"unit-address not hex: {node.path} at "
                              f"{fname}:{lineno}")
        if reg is not None and addr_cells > 0:
            if len(reg) < addr_cells:
                errors.append(f"reg shorter than #address-cells="
                              f"{addr_cells}: {node.path} at "
                              f"{fname}:{lineno}")
            else:
                addr = 0
                for c in reg[:addr_cells]:
                    addr = (addr << 32) | c
                if unit_val is None:
                    warns.append(f"reg=<{addr:#x}..> but no unit-address: "
                                 f"{node.path} at {fname}:{lineno}")
                elif (node.path, addr, unit_val) in UNIT_REG_ALLOW:
                    warns.append(f"unit-address != reg, allowlisted "
                                 f"xsphy convention: {node.path} at "
                                 f"{fname}:{lineno}")
                elif size_cells == 0 and addr_cells == 2 \
                        and reg[1] == 0 and reg[0] == unit_val:
                    pass  # SPMI: reg = <usid 0>, unit = usid
                elif addr != unit_val:
                    errors.append(
                        f"reg address {addr:#x} != unit-address "
                        f"{node.unit} ({unit_val:#x}): {node.path} at "
                        f"{fname}:{lineno}")
        elif unit_val is not None and "reg" not in node.props:
            warns.append(f"unit-address but no reg: {node.path} at "
                         f"{fname}:{lineno}")
        # reg / reg-names / ranges / interrupts arity (fail-closed:
        # presence of the first tuple is not enough -- dtc/kernel
        # walk these properties in fixed strides, so a truncated
        # tail shifts every following entry)
        stride = addr_cells + size_cells
        if reg is not None:
            if not reg or stride == 0 or len(reg) % stride:
                errors.append(
                    f"reg arity: {len(reg)} cells not a multiple of "
                    f"parent stride {stride} (#address-cells="
                    f"{addr_cells} + #size-cells={size_cells}): "
                    f"{node.path} at {fname}:{lineno}")
        if "reg-names" in node.props:
            raw = node.props["reg-names"][0] or ""
            names = re.findall(r'"([^"]*)"', raw)
            if "reg" not in node.props:
                errors.append(f"reg-names without reg: {node.path} "
                              f"at {fname}:{lineno}")
            elif not names or len(names) != len(set(names)):
                errors.append(f"reg-names empty/duplicated {names}: "
                              f"{node.path} at {fname}:{lineno}")
            elif reg is not None and stride and \
                    len(names) != len(reg) // stride:
                errors.append(
                    f"reg-names={len(names)} != reg entries "
                    f"{len(reg) // stride}: {node.path} at "
                    f"{fname}:{lineno}")
        for prop in ("ranges", "dma-ranges"):
            if prop not in node.props:
                continue
            value = node.props[prop][0]
            if value is None:
                continue  # bare ranges; = identity mapping, valid
            vals = cells(value)
            own_addr = prop_cells(node, "#address-cells", 2)
            own_size = prop_cells(node, "#size-cells", 1)
            par_addr = prop_cells(parent, "#address-cells", 2) \
                if parent is not None else 2
            tuple_cells = own_addr + par_addr + own_size
            if vals is None:
                errors.append(f"{prop} not plain cells, unchecked: "
                              f"{node.path} at {fname}:{lineno}")
            elif vals and (tuple_cells == 0
                           or len(vals) % tuple_cells):
                errors.append(
                    f"{prop} arity: {len(vals)} cells not a multiple "
                    f"of tuple {tuple_cells} (own #address-cells="
                    f"{own_addr} + parent #address-cells={par_addr} "
                    f"+ own #size-cells={own_size}): {node.path} "
                    f"at {fname}:{lineno}")
        if "interrupts" in node.props:
            toks = cell_tokens(node.props["interrupts"][0])
            icells = interrupt_cells(node, labels)
            if toks is None:
                errors.append(f"interrupts not countable cells, "
                              f"unchecked: {node.path} at "
                              f"{fname}:{lineno}")
            elif not icells:
                errors.append(
                    f"interrupts without resolvable "
                    f"#interrupt-cells (no interrupt-parent chain): "
                    f"{node.path} at {fname}:{lineno}")
            elif not toks or len(toks) % icells:
                errors.append(
                    f"interrupts arity: {len(toks)} cells not a "
                    f"multiple of #interrupt-cells={icells}: "
                    f"{node.path} at {fname}:{lineno}")
        # status discipline
        status = None
        if "status" in node.props:
            raw = node.props["status"][0] or ""
            m = re.match(r'^"([^"]*)"$', raw.strip())
            status = m.group(1) if m else raw.strip()
        is_uart0 = ALLOWED_OKAY_LABEL in node.labels
        if status in ("okay", "ok") and not is_uart0:
            sf, sl = node.props["status"][1], node.props["status"][2]
            errors.append(f'status="{status}" on non-uart0 node '
                          f"{node.path} labels={node.labels} at {sf}:{sl}")
        compat = node.props.get("compatible", ("",))[0] or ""
        if status is None and "compatible" in node.props \
                and node.name not in NO_STATUS_OK and not is_uart0 \
                and not any(c in compat for c in NO_STATUS_COMPAT):
            errors.append(f"compatible node with no status (enabled by "
                          f"default): {node.path} labels={node.labels} "
                          f"at {fname}:{lineno}")
    # sibling reg overlap
    for parent in walk_nodes(root):
        addr_cells = prop_cells(parent, "#address-cells", 2)
        size_cells = prop_cells(parent, "#size-cells", 1)
        if addr_cells == 0 or size_cells == 0:
            continue
        ranges = []
        for child in parent.children.values():
            if "reg" not in child.props:
                continue
            reg = cells(child.props["reg"][0])
            stride = addr_cells + size_cells
            if not reg or len(reg) < stride or len(reg) % stride:
                continue
            for off in range(0, len(reg), stride):
                addr = size = 0
                for c in reg[off:off + addr_cells]:
                    addr = (addr << 32) | c
                for c in reg[off + addr_cells:off + stride]:
                    size = (size << 32) | c
                if size:
                    ranges.append((addr, addr + size, child))
        ranges.sort(key=lambda r: (r[0], r[1], r[2].path))
        for (a0, a1, n0), (b0, b1, n1) in zip(ranges, ranges[1:]):
            if b0 < a1 and n0 is not n1:
                warns.append(
                    f"sibling reg overlap (syscon alias?): {n0.path} "
                    f"[{a0:#x},{a1:#x}) vs {n1.path} [{b0:#x},{b1:#x})")
    return errors, warns, len(nodes), len(labels)


def main(argv):
    strict = "--strict-warn" in argv
    args = [a for a in argv[1:] if not a.startswith("--")]
    if not args or len(args) > 2:
        print(__doc__, file=sys.stderr)
        return 2
    dts_dir = args[0]
    top = args[1] if len(args) == 2 else "mt6899-rodin.dts"
    try:
        lines, included = expand(dts_dir, top)
        root, labels, errors, warns = parse(strip_comments(lines))
        e2, w2, nnodes, nlabels = check(root, labels)
        errors += e2
        warns += w2
        orphans = sorted(f for f in os.listdir(dts_dir)
                         if f.endswith(".dtsi") and f not in included)
        for orphan in orphans:
            warns.append(f"orphan .dtsi not included from {top}: {orphan}")
            with open(os.path.join(dts_dir, orphan),
                      encoding="utf-8") as fh:
                for lab in re.findall(r"(?m)^\s*([A-Za-z_]\w*)\s*:",
                                      fh.read()):
                    if lab in labels:
                        warns.append(
                            f"orphan {orphan} label {lab!r} collides "
                            f"with included tree ({labels[lab].path}); "
                            f"including both would not compile")
    except (Fail, OSError, UnicodeDecodeError) as exc:
        print(f"FAIL: {exc}")
        return 1
    for w in warns:
        print(f"WARN {w}")
    for e in errors:
        print(f"ERROR {e}")
    print(f"nodes={nnodes} labels={nlabels} files={len(included)} "
          f"errors={len(errors)} warns={len(warns)}")
    if errors or (strict and warns):
        print("FAIL")
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
