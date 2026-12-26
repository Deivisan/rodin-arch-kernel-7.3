#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Fail-closed TOTAL status coverage for rodin (MT6899) Linux 7.3 DTS.

NAO-FLASHABLE guard, HW=0.  Unlike the fixed path list in
scripts/build-rodin-dtb.sh (which only samples named nodes), this
checker enumerates EVERY node of the merged tree obtained by
expanding #include "..." from mt6899-rodin.dts in order, merging
re-opened nodes (&label { } and repeated / { soc { } }) by full
path, and classifies each merged node exactly once:

  okay-explicit        status = "okay"      (must be uart0 only)
  disabled-explicit    status = "disabled"
  no-status/ancestor-disabled
                       no own status, nearest status-bearing
                       ancestor is "disabled" (effectively off)
  no-status/implicit   no own status and no disabled ancestor.
                       Per DT spec a missing status means enabled,
                       so this is treated fail-closed: it is only
                       allowed for structural / core-infra nodes
                       (root, aliases, chosen, cpus subtree, psci,
                       gic, timer, fixed clocks, soc/odm containers,
                       memory, reserved-memory+pmsg, thermal-zones
                       subtree).  Any other implicitly-enabled node
                       -- e.g. a new /soc/foo@... with a compatible
                       and no status, or a disabled node whose
                       status line was deleted -- FAILS.

Rules, all must hold or exit 1:
  1. Exactly one status = "okay" assignment in the whole expanded
     tree, on uart0 (/soc/serial@11001000).  An "okay" assignment
     to any other node fails even if a later override disables it
     again, and even if the node is outside every fixed list and
     even under a disabled parent.  The DT alias "ok" and any
     other status value (or a non-string status) fail.
  2. Pinned inventory (measured on the consolidated tree at
     2cab468; re-baseline deliberately, never silently):
     409 merged nodes = 1 okay + 164 disabled + 244 no-status
     (110 ancestor-disabled + 134 implicit-structural).
     Adding/removing any node, or moving a node between classes,
     fails until the pin is updated with the change reviewed.
     Re-baseline 158/116/220 -> 164/110/230 reviewed node by
     node (lane07 coord-dts-1127): +6 connsys connfem children
     (nofem/wlan7207h/wlan7207c/qm42195/qm45197/vc536411) moved
     ancestor-disabled -> disabled-explicit, +5 rodin.dts USB
     re-disable overrides (ssusb/usb_host/u3phy/u2port0/
     u3port0, class unchanged), -1 goodix spi1 dedup assignment
     (merged node stays disabled via mt6899-i2c-spi.dtsi).
     Total/okay/implicit/labels/files unchanged; the single
     okay is still uart0 only.
  3. Missing include, include cycle, unknown &label, label
     redefined onto a different path, unbalanced braces, a line
     this parser does not model, /delete-node/, /delete-property/,
     /incbin/, or an angle-bracket header that is not pure
     preprocessor (no braces/semicolons/status tokens) all fail
     closed instead of being guessed at.

Usage: check-rodin-status-coverage-v2.py [--inventory] [tree-root|mt6899-rodin.dts]
  tree-root: repo root containing arch/arm64/boot/dts/mediatek/.
  --inventory: also print every merged node and its class.
Exit: 0 PASS, 1 FAIL (rule violated / unprovable), 2 usage/IO error.
"""
import re
import sys
from collections import Counter
from pathlib import Path

UART0_PATH = "/soc/serial@11001000"
UART0_LABEL = "uart0"

# Pinned measured inventory on consolidated 2cab468 (lane07
# re-baseline, accounting in the docstring rule 2 above).
PIN = {
    "total": 409,
    "okay-explicit": 1,
    "disabled-explicit": 164,
    "no-status/ancestor-disabled": 110,
    "no-status/implicit": 134,
    "status-assignments": 230,   # 229 disabled + 1 okay, pre-merge
    "labels": 267,
    "files": 28,
}

INCLUDE_RE = re.compile(r'^\s*#include\s+"([^"]+)"\s*$')
ANGLE_RE = re.compile(r"^\s*#include\s+<([^>]+)>\s*$")
DEFINE_RE = re.compile(r"^\s*#define\s+([A-Za-z_][A-Za-z0-9_]*)\s+([0-9xXa-fA-F]+)\s*$")
NODE_RE = re.compile(
    r"^(?:([A-Za-z_][A-Za-z0-9_-]*)\s*:\s*)?"
    r"([A-Za-z0-9_,.@#+-]+|/)\s*\{$")
REF_RE = re.compile(r"^&([A-Za-z_][A-Za-z0-9_-]*)\s*\{$")
# One-line node, e.g. cpu-map:  core0 { cpu = <&cpu0>; };
ONELINE_RE = re.compile(
    r"^(?:([A-Za-z_][A-Za-z0-9_-]*)\s*:\s*)?"
    r"([A-Za-z0-9_,.@#+-]+)\s*\{\s*(.*?)\s*\};$")
PROP_RE = re.compile(r"^([#A-Za-z_][A-Za-z0-9_#.,@+-]*)\s*(?:=\s*(.+))?$", re.S)
STATUS_VAL_RE = re.compile(r'^"([^"]*)"$')


class Fail(Exception):
    pass


def strip_comments(text, where):
    """Remove /* */ and // comments, preserving strings/newlines."""
    out, i, n = [], 0, len(text)
    while i < n:
        c = text[i]
        if c == '"':
            j = i + 1
            while j < n and text[j] != '"':
                j += 2 if text[j] == "\\" else 1
            if j >= n:
                raise Fail(f"{where}: unterminated string")
            out.append(text[i:j + 1])
            i = j + 1
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            if j < 0:
                raise Fail(f"{where}: unterminated /* comment")
            out.append("\n" * text[i:j + 2].count("\n"))
            i = j + 2
        elif text.startswith("//", i):
            j = text.find("\n", i)
            i = n if j < 0 else j
        else:
            out.append(c)
            i += 1
    return "".join(out)


def check_angle_header(inc, from_dir, where):
    """A <dt-bindings/...> header must hide no node/status: resolve
    under an ancestor include/ and require preprocessor-only lines
    with no braces, semicolons or status tokens."""
    for anc in [from_dir, *from_dir.parents]:
        cand = anc / "include" / inc
        if cand.is_file():
            break
    else:
        raise Fail(f"{where}: angle include <{inc}> not found "
                   "under any ancestor include/")
    text = strip_comments(cand.read_text(encoding="utf-8", errors="strict"),
                          cand.name)
    for lineno, line in enumerate(text.splitlines(), 1):
        s = line.strip()
        if not s:
            continue
        if not s.startswith("#") or re.search(r"[;{}]", s):
            raise Fail(f"{cand.name}:{lineno}: non-preprocessor code "
                       f"in header, fail closed: {s}")
        if re.search(r"(?i)status|okay|disabled", s):
            raise Fail(f"{cand.name}:{lineno}: status token in header: {s}")


def expand(path, stack, files, out):
    """Append (file, lineno, code-line) with includes inlined in order."""
    path = path.resolve()
    if path in stack:
        raise Fail(f"include cycle: {' -> '.join(p.name for p in stack)}"
                   f" -> {path.name}")
    if not path.is_file():
        raise Fail(f"missing include/file: {path.name}")
    files.append(path)
    text = strip_comments(path.read_text(encoding="utf-8", errors="strict"),
                          path.name)
    stack.append(path)
    for lineno, line in enumerate(text.splitlines(), 1):
        m = INCLUDE_RE.match(line)
        if m:
            expand(path.parent / m.group(1), stack, files, out)
            continue
        m = ANGLE_RE.match(line)
        if m:
            check_angle_header(m.group(1), path.parent,
                               f"{path.name}:{lineno}")
            continue
        out.append((path.name, lineno, line))
    stack.pop()


def is_implicit_structural(path):
    """Category rule (not a device list): structural containers and
    core infra that DT describes without a status property."""
    if path in ("/", "/aliases", "/chosen", "/soc", "/odm", "/psci",
                "/timer", "/clk13m", "/clk26m", "/reserved-memory",
                "/reserved-memory/pmsg@6ec00000"):
        return True
    if path.startswith(("/cpus", "/thermal-zones")):
        return path in ("/cpus", "/thermal-zones") or \
            path.startswith(("/cpus/", "/thermal-zones/"))
    if re.match(r"^/(interrupt-controller|memory)@[0-9a-f]+$", path):
        return True
    return False


def parse(lines):
    """Merge expanded lines into {path: node}; fail closed on any
    construct not modelled."""
    nodes, labels, stack = {}, {}, []
    assignments = 0
    pending = None  # (file, lineno, text) multi-line property
    cond_depth = 0  # inside #ifndef: only #define may appear

    def node_for(path):
        return nodes.setdefault(path, {"status": [], "labels": set(),
                                       "props": set(), "src": []})

    def handle_property(fname, lineno, stmt):
        nonlocal assignments
        if not stack:
            raise Fail(f"{fname}:{lineno}: property outside any node: {stmt}")
        m = PROP_RE.match(stmt)
        if not m:
            raise Fail(f"{fname}:{lineno}: unmodelled line, fail closed: {stmt}")
        prop, val = m.group(1), (m.group(2) or "").strip()
        cur = node_for(stack[-1])
        cur["props"].add(prop)
        if prop == "status":
            assignments += 1
            vm = STATUS_VAL_RE.match(val)
            if not vm:
                raise Fail(f"{fname}:{lineno}: non-string status on "
                           f"{stack[-1]}: {val!r}")
            cur["status"].append((vm.group(1), fname, lineno))

    for fname, lineno, raw in lines:
        s = raw.strip()
        if pending is not None:
            pf, pl, ptext = pending
            joined = ptext + " " + s
            if s.endswith(";"):
                handle_property(pf, pl, joined[:-1].strip())
                pending = None
            else:
                pending = (pf, pl, joined)
            continue
        if not s or s == "/dts-v1/;":
            continue
        if re.match(r"#(define|include|ifndef|ifdef|if|else|endif|undef|error)\b", s):
            # #address-cells/#size-cells/#interrupt-cells are DT
            # properties, not preprocessor, and fall through below.
            if re.match(r"#ifndef\s+[A-Za-z_][A-Za-z0-9_]*\s*$", s):
                cond_depth += 1
            elif s == "#endif":
                cond_depth -= 1
                if cond_depth < 0:
                    raise Fail(f"{fname}:{lineno}: #endif without #ifndef")
            elif not DEFINE_RE.match(s):
                raise Fail(f"{fname}:{lineno}: unmodelled preprocessor "
                           f"line, fail closed: {s}")
            continue
        if cond_depth:
            raise Fail(f"{fname}:{lineno}: non-#define inside #ifndef, "
                       f"fail closed (cpp could drop it): {s}")
        if re.search(r"/delete-node/|/delete-property/|/incbin/", s):
            raise Fail(f"{fname}:{lineno}: unmodelled directive, "
                       f"fail closed: {s}")
        if s == "};":
            if not stack:
                raise Fail(f"{fname}:{lineno}: unbalanced '}};'")
            stack.pop()
            continue
        m = REF_RE.match(s)
        if m:
            lab = m.group(1)
            if lab not in labels:
                raise Fail(f"{fname}:{lineno}: &{lab} override of "
                           "unknown label, fail closed")
            stack.append(labels[lab])
            node_for(labels[lab])["src"].append(f"{fname}:{lineno}")
            continue
        m = ONELINE_RE.match(s)
        inner = None
        if m:
            lab, name, inner = m.groups()
        else:
            m = NODE_RE.match(s)
            if m:
                lab, name = m.groups()
        if m:
            parent = stack[-1] if stack else None
            if name == "/":
                path = "/"
            elif parent in (None, "/"):
                if parent is None:
                    raise Fail(f"{fname}:{lineno}: node {name} outside "
                               "root, fail closed")
                path = "/" + name
            else:
                path = parent + "/" + name
            node = node_for(path)
            node["src"].append(f"{fname}:{lineno}")
            if lab:
                if lab in labels and labels[lab] != path:
                    raise Fail(f"{fname}:{lineno}: label {lab} redefined "
                               f"{labels[lab]} -> {path}, fail closed")
                labels[lab] = path
                node["labels"].add(lab)
            stack.append(path)
            if inner is not None:
                if inner:
                    if not inner.endswith(";") or "{" in inner:
                        raise Fail(f"{fname}:{lineno}: unmodelled "
                                   f"one-line node body: {inner}")
                    for stmt in inner[:-1].split(";"):
                        if stmt.strip():
                            handle_property(fname, lineno, stmt.strip())
                stack.pop()
            continue
        if s.endswith(";"):
            handle_property(fname, lineno, s[:-1].strip())
            continue
        if "=" in s:  # multi-line property value
            pending = (fname, lineno, s)
            continue
        raise Fail(f"{fname}:{lineno}: unmodelled line, fail closed: {s}")
    if pending is not None:
        raise Fail(f"{pending[0]}:{pending[1]}: unterminated property")
    if cond_depth:
        raise Fail("unterminated #ifndef")
    if stack:
        raise Fail(f"unbalanced braces: still open {stack}")
    return nodes, labels, assignments


def classify(nodes):
    """Return {path: class}; enforce the okay/implicit rules."""
    classes = {}
    for path in sorted(nodes):
        node = nodes[path]
        for value, fname, lineno in node["status"]:
            if value not in ("okay", "disabled"):
                raise Fail(f"{path}: status {value!r} at {fname}:{lineno} "
                           "is not okay/disabled, fail closed")
            if value == "okay" and path != UART0_PATH:
                raise Fail(f"{path}: status \"okay\" at {fname}:{lineno} "
                           "-- only uart0 may be okay (total coverage, "
                           "no fixed-list exemption)")
        eff = node["status"][-1][0] if node["status"] else None
        if eff == "okay":
            classes[path] = "okay-explicit"
        elif eff == "disabled":
            classes[path] = "disabled-explicit"
        else:
            # No own status: implicit-enabled unless a disabled
            # ancestor turns the whole subtree off.
            ancestor_disabled = False
            parts = path.split("/")
            for i in range(len(parts) - 1, 0, -1):
                anc = "/".join(parts[:i]) or "/"
                if anc in nodes and nodes[anc]["status"]:
                    ancestor_disabled = \
                        nodes[anc]["status"][-1][0] == "disabled"
                    break
            if ancestor_disabled:
                classes[path] = "no-status/ancestor-disabled"
            elif is_implicit_structural(path):
                classes[path] = "no-status/implicit"
            else:
                raise Fail(f"{path}: no status and no disabled ancestor "
                           "-- implicitly enabled non-structural node, "
                           "fail closed (add status = \"disabled\" or "
                           "review as core infra)")
    return classes


def resolve_input(arg):
    p = Path(arg)
    if p.is_dir():
        p = p / "arch" / "arm64" / "boot" / "dts" / "mediatek" / \
            "mt6899-rodin.dts"
    if not p.is_file():
        raise Fail(f"input not found: {arg}")
    return p


def main(argv):
    args = [a for a in argv[1:] if a != "--inventory"]
    inventory = "--inventory" in argv[1:]
    if len(args) > 1:
        print(__doc__.split("Usage:")[1].strip(), file=sys.stderr)
        return 2
    default = (Path(__file__).resolve().parent / ".." / "arch" / "arm64"
               / "boot" / "dts" / "mediatek" / "mt6899-rodin.dts")
    try:
        dts = resolve_input(args[0]) if args else resolve_input(str(default))
        files, lines = [], []
        expand(dts, [], files, lines)
        nodes, labels, assignments = parse(lines)
        classes = classify(nodes)
    except Fail as e:
        print(f"FAIL: {e}")
        return 1
    except OSError as e:
        print(f"FAIL: IO error: {e}")
        return 2

    counts = Counter(classes.values())
    got = {
        "total": len(nodes),
        "okay-explicit": counts["okay-explicit"],
        "disabled-explicit": counts["disabled-explicit"],
        "no-status/ancestor-disabled":
            counts["no-status/ancestor-disabled"],
        "no-status/implicit": counts["no-status/implicit"],
        "status-assignments": assignments,
        "labels": len(labels),
        "files": len(set(files)),
    }
    if inventory:
        for path in sorted(nodes):
            labs = ",".join(sorted(nodes[path]["labels"])) or "-"
            print(f"{classes[path]:32s} {path}  [{labs}]")
    uart0 = nodes.get(UART0_PATH)
    if not uart0 or UART0_LABEL not in uart0["labels"] or \
            classes.get(UART0_PATH) != "okay-explicit":
        print(f"FAIL: uart0 {UART0_PATH} is not the okay node")
        return 1
    drift = {k: (PIN[k], got[k]) for k in PIN if PIN[k] != got[k]}
    if drift:
        for k, (want, have) in sorted(drift.items()):
            print(f"FAIL: pinned {k}={want}, measured {have} "
                  "(inventory drift; re-baseline only with review)")
        return 1
    print(f"PASS: {got['total']} merged nodes = {got['okay-explicit']} okay "
          f"(uart0 {UART0_PATH}) + {got['disabled-explicit']} disabled + "
          f"{got['no-status/ancestor-disabled']} no-status/ancestor-disabled"
          f" + {got['no-status/implicit']} no-status/implicit-structural; "
          f"{got['status-assignments']} status assignments, "
          f"{got['labels']} labels, {got['files']} files")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
