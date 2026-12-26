#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Fail-closed checker: rodin (MT6899) fingerprint stays disabled.

NAO-FLASHABLE / HW=0 guard for the consolidated Linux 7.3 DTS.
There is no Goodix/Xiaomi fingerprint driver and no TEE/mitee path
in this tree, so the sensor must never be enrolled, probed or
flipped on.  Parses the board DTS as text, expanding #include "..."
recursively in order (comments stripped, so prohibition comments
mentioning enroll/okay/TEE do not trip this).

Rules, all must hold or exit 1:
  1. Exactly one definition each, no duplicate/alias node:
       xiaomi_fingerprint: xiaomi-fingerprint@0 ("xiaomi,xiaomi-fp")
       goodix_fp:          fingerprint         ("mediatek,goodix-fp")
       spi2:               spi2@11012800       ("mediatek,mt6899-spi")
     Any other node whose label/name/compatible looks like a
     fingerprint sensor (incl. a child under spi2, or a second
     spi@11012800) is a duplicate and fails.  spi2 has no children:
     the vendor sensor node lives under &odm, not on the SPI bus.
  2. Every status assignment to those three (definition plus the
     board &label override, >= 2 each: defence in depth) is
     "disabled".  Missing status (DT default = enabled), "okay"
     and the DT alias "ok" all fail.
  3. Exactly one status = "okay" in the whole expanded tree and it
     belongs to uart0; any status outside {okay, disabled} fails.
  4. No enroll/DL0/TEE wiring in code: enroll, dl0, mitee, optee,
     trustzone, biometric tokens, and no probe-enabling properties
     (pinctrl-*, *-supply, clocks, gpio/irq props) on the three
     nodes, until a driver+TEE lane lands with explicit authorisation.
  5. Missing include, include cycle, unbalanced braces,
     /delete-node/, /delete-property/, /incbin/ or a .dtb include
     fail closed (semantics this text parser does not model).

Usage: check_fingerprint_disabled.py [mt6899-rodin.dts]
Exit: 0 PASS, 1 FAIL (rule violated / unprovable), 2 usage error.
"""
import re
import sys
from pathlib import Path

DEFAULT_DTS = (
    Path(__file__).resolve().parent
    / ".." / "arch" / "arm64" / "boot" / "dts" / "mediatek"
    / "mt6899-rodin.dts"
)

# (label, node-name, exact compatible)
REQUIRED = [
    ("xiaomi_fingerprint", "xiaomi-fingerprint@0", "xiaomi,xiaomi-fp"),
    ("goodix_fp", "fingerprint", "mediatek,goodix-fp"),
    ("spi2", "spi2@11012800", "mediatek,mt6899-spi"),
]
UART0_LABEL, UART0_NAME = "uart0", "serial@11001000"

# A fingerprint-looking node that is not one of REQUIRED is a duplicate.
SCOPE_RE = re.compile(
    r"(?i)fingerprint|goodix-fp|xiaomi-fp|spi2@|spi@11012800")
FORBIDDEN = [
    ("enroll", re.compile(r"(?i)enroll")),
    ("DL0", re.compile(r"(?i)\bdl0\b")),
    ("TEE", re.compile(r"(?i)\b(mitee|optee|trustzone|biometric)\b")),
]
# Probe-enabling wiring must not appear on the three nodes yet.
WIRING_RE = re.compile(
    r"^(pinctrl-\d+|pinctrl-names|clocks|clock-names|interrupts|"
    r"interrupt-parent|[\w,-]+-supply|[\w,-]*gpio[\w,-]*|"
    r"firmware-name|[\w,-]*firmware[\w,-]*)\s*=")
# spi2 legitimately carries its vendor interrupt line (inert, disabled).
WIRING_OK = {("spi2", "interrupts")}

INCLUDE_RE = re.compile(r'^\s*#include\s+"([^"]+)"')
ANGLE_INCLUDE_RE = re.compile(r"^\s*#include\s+<([^>]+)>")
DEFINE_RE = re.compile(r"^\s*#define\s+([A-Za-z0-9_]+)\s+([^\s;{}\"]+)\s*$")
STATUS_RE = re.compile(r'^status\s*=\s*"([^"]*)"\s*$')
COMPAT_RE = re.compile(r'^compatible\s*=\s*(.+)$', re.S)


class Fail(Exception):
    pass


def strip_comments(text, where):
    """Remove /* */ and // comments, preserving strings and newlines."""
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
    """Prove a <dt-bindings/...> header hides no node/status/enroll."""
    for anc in [from_dir, *from_dir.parents]:
        cand = anc / "include" / inc
        if cand.is_file():
            break
    else:
        raise Fail(f"{where}: angle include <{inc}> not found under "
                   "any ancestor include/")
    text = strip_comments(cand.read_text(encoding="utf-8", errors="strict"),
                          cand.name)
    for lineno, line in enumerate(text.splitlines(), 1):
        s = line.strip()
        if not s:
            continue
        if not s.startswith("#") or re.search(r"[;{}]", s):
            raise Fail(f"{cand.name}:{lineno}: non-preprocessor code in "
                       f"header, fail closed: {s}")
        if re.search(r"(?i)status|okay|enroll|\bdl0\b|mitee|optee", s):
            raise Fail(f"{cand.name}:{lineno}: forbidden token in "
                       f"header: {s}")
    return cand


def expand(path, stack, files):
    """Return [(file, lineno, code-line)] with includes inlined in order."""
    path = path.resolve()
    if path in stack:
        raise Fail(f"include cycle: {' -> '.join(str(p) for p in stack + [path])}")
    if not path.is_file():
        raise Fail(f"missing DTS/include: {path}")
    files.append(path)
    lines, cond_depth = [], 0
    raw = path.read_text(encoding="utf-8", errors="strict")
    for lineno, line in enumerate(
            strip_comments(raw, path.name).splitlines(), 1):
        where = f"{path.name}:{lineno}"
        m = INCLUDE_RE.match(line)
        if m:
            if cond_depth:
                raise Fail(f"{where}: #include inside conditional, fail closed")
            inc = m.group(1)
            if inc.endswith((".dtb", ".dtbo", ".h")) or "incbin" in line:
                raise Fail(f"{where}: raw blob/header include forbidden: "
                           f"{line.strip()}")
            lines.extend(expand(path.parent / inc, stack + [path], files))
        elif ANGLE_INCLUDE_RE.match(line):
            if cond_depth:
                raise Fail(f"{where}: #include inside conditional, fail closed")
            hdr = check_angle_header(ANGLE_INCLUDE_RE.match(line).group(1),
                                     path.parent, where)
            files.append(hdr)
        elif re.match(r"\s*#ifndef\s+[A-Za-z0-9_]+\s*$", line):
            cond_depth += 1
        elif re.match(r"\s*#endif\s*$", line):
            cond_depth -= 1
            if cond_depth < 0:
                raise Fail(f"{where}: #endif without #ifndef")
        elif re.match(r"\s*#define\b", line):
            if not DEFINE_RE.match(line) or re.search(
                    r"(?i)status|okay|disabled|enroll|\bdl0\b", line):
                raise Fail(f"{where}: unmodelled #define, fail closed: "
                           f"{line.strip()}")
        elif re.match(r"\s*#\s*(include|ifdef|else|elif|undef|error)\b", line):
            raise Fail(f"{where}: unmodelled preprocessor line: {line.strip()}")
        else:
            if cond_depth and line.strip():
                raise Fail(f"{where}: code inside #ifndef conditional, "
                           "fail closed")
            lines.append((path, lineno, line))
    if cond_depth:
        raise Fail(f"{path.name}: unterminated #ifndef")
    return lines


class Node:
    __slots__ = ("labels", "name", "ref_label", "where", "statuses",
                 "compatibles", "props", "parent")

    def __init__(self, labels, name, ref_label, where, parent):
        self.labels, self.name, self.ref_label = labels, name, ref_label
        self.where, self.parent = where, parent
        self.statuses, self.compatibles, self.props = [], [], []

    def key(self):
        return self.ref_label or (self.labels[0] if self.labels else self.name)


def parse(lines):
    """Brace-structure parse. Returns list of Node in opening order."""
    nodes, stack, buf, buf_where = [], [], [], None
    stream = []
    for path, lineno, line in lines:
        stream.extend((ch, path, lineno) for ch in line + "\n")

    def flush_stmt(where):
        stmt = " ".join("".join(buf).split())
        buf.clear()
        if not stmt:
            return
        if stmt.startswith(("/delete-node/", "/delete-property/")):
            raise Fail(f"{where}: {stmt.split()[0]} not modelled, fail closed")
        if not stack:
            if stmt in ("/dts-v1/", "/plugin/"):
                return
            raise Fail(f"{where}: statement outside any node: {stmt!r}")
        node = stack[-1]
        m = STATUS_RE.match(stmt)
        if m:
            node.statuses.append((m.group(1), where))
        elif stmt.startswith("status"):
            raise Fail(f"{where}: unparsable status statement: {stmt!r}")
        m = COMPAT_RE.match(stmt)
        if m:
            node.compatibles.extend(re.findall(r'"([^"]*)"', m.group(1)))
        pm = re.match(r"^([\w,-]+)\s*=", stmt)
        if pm:
            node.props.append((pm.group(1), stmt, where))

    i, in_str = 0, False
    while i < len(stream):
        ch, path, lineno = stream[i]
        where = f"{path.name}:{lineno}"
        if in_str:
            buf.append(ch)
            if ch == "\\" and i + 1 < len(stream):
                buf.append(stream[i + 1][0])
                i += 1
            elif ch == '"':
                in_str = False
        elif ch == '"':
            in_str = True
            if not buf:
                buf_where = where
            buf.append(ch)
        elif ch == "{":
            header = " ".join("".join(buf).split())
            buf.clear()
            if "/incbin/" in header:
                raise Fail(f"{where}: /incbin/ raw blob forbidden")
            labels, ref, name = [], None, header
            if header.startswith("&"):
                ref, name = header[1:].strip(), None
                if not re.fullmatch(r"[A-Za-z0-9_]+", ref):
                    raise Fail(f"{where}: unparsable node reference {header!r}")
            else:
                parts = [p.strip() for p in header.split(":")]
                labels, name = parts[:-1], parts[-1]
                if not name or not all(
                        re.fullmatch(r"[A-Za-z0-9_]+", lb) for lb in labels):
                    raise Fail(f"{where}: unparsable node header {header!r}")
            node = Node(labels, name, ref, buf_where or where,
                        stack[-1] if stack else None)
            nodes.append(node)
            stack.append(node)
            buf_where = None
        elif ch == ";":
            flush_stmt(buf_where or where)
            buf_where = None
        elif ch == "}":
            if "".join(buf).strip():
                raise Fail(f"{where}: junk before '}}': "
                           f"{''.join(buf).strip()!r}")
            buf.clear()
            if not stack:
                raise Fail(f"{where}: unbalanced '}}'")
            stack.pop()
            buf_where = None
        else:
            if not buf and not ch.isspace():
                buf_where = where
            buf.append(ch)
        i += 1
    if in_str:
        raise Fail("unterminated string at EOF")
    if stack:
        raise Fail(f"unbalanced '{{': {len(stack)} node(s) never closed")
    if "".join(buf).strip():
        raise Fail(f"trailing junk at EOF: {''.join(buf).strip()!r}")
    if not nodes:
        raise Fail("no nodes parsed (empty DTS?)")
    return nodes


def check(lines):
    errors, notes = [], []

    for path, lineno, line in lines:
        for token, rx in FORBIDDEN:
            if rx.search(line):
                errors.append(f"{path.name}:{lineno}: forbidden {token} "
                              f"token: {line.strip()}")

    nodes = parse(lines)
    defs = [n for n in nodes if n.name is not None]

    for label, name, compat in REQUIRED:
        by_label = [n for n in defs if label in n.labels]
        by_name = [n for n in defs if n.name == name]
        if len(by_label) != 1 or len(by_name) != 1 or by_label != by_name:
            errors.append(
                f"{label} ({name}): want exactly 1 definition, found "
                f"label x{len(by_label)} name x{len(by_name)} "
                f"at {[n.where for n in by_label + by_name]}")
            continue
        node = by_label[0]
        if node.compatibles != [compat]:
            errors.append(f"{label}: compatible {node.compatibles} != "
                          f"[{compat!r}] at {node.where}")
        blocks = [node] + [n for n in nodes if n.ref_label == label]
        sts = [s for b in blocks for s in b.statuses]
        if len(sts) < 2:
            errors.append(f"{label} ({name}): only {len(sts)} status "
                          "assignment(s), want definition + board "
                          "override, both disabled (fail closed)")
        for value, where in sts:
            if value != "disabled":
                errors.append(f"{label} ({name}) status={value!r} at "
                              f"{where}, want 'disabled' (no enroll/flip)")
        if len(sts) >= 2 and all(v == "disabled" for v, _ in sts):
            notes.append(f"{label} ({name}) disabled x{len(sts)}")
        for b in blocks:
            for prop, stmt, where in b.props:
                if WIRING_RE.match(stmt) and (label, prop) not in WIRING_OK:
                    errors.append(f"{where}: {label} wiring {prop!r} "
                                  "before driver+TEE lane, fail closed")

    # No duplicate sensor: any other fingerprint-looking definition,
    # and no child at all under the spi2 definition.
    required_ids = {id(n) for label, name, _ in REQUIRED
                    for n in defs if label in n.labels and n.name == name}
    spi2_defs = [n for n in defs if "spi2" in n.labels]
    for node in defs:
        ident = " ".join(node.labels + [node.name] + node.compatibles)
        # Inert pinctrl groups (spi2-fingerprint-pins etc., no
        # compatible) are not sensor nodes; wiring them is rule 4.
        pinmux_group = node.name.endswith("-pins") and not node.compatibles
        if (id(node) not in required_ids and not pinmux_group
                and SCOPE_RE.search(ident)):
            errors.append(f"{node.where}: duplicate/alias fingerprint "
                          f"node {node.key()} ({node.name}) "
                          f"compatible={node.compatibles}")
        if spi2_defs and (node.parent is spi2_defs[0]
                          or (node.parent is not None
                              and node.parent.ref_label == "spi2")):
            errors.append(f"{node.where}: child {node.name} under spi2 "
                          "duplicates the &odm sensor node, fail closed")

    okay = []
    for node in nodes:
        for value, where in node.statuses:
            if value not in ("okay", "disabled"):
                errors.append(f"{where}: {node.key()} status={value!r} "
                              "not in (okay, disabled), fail closed")
            if value == "okay":
                okay.append((node.key(), node.name, where))
    if len(okay) != 1:
        errors.append(f"exactly 1 status=\"okay\" required (uart0), "
                      f"found {len(okay)}: {okay}")
    elif okay[0][0] != UART0_LABEL and okay[0][1] != UART0_NAME:
        errors.append(f"the single okay must be uart0, found {okay[0]}")
    else:
        notes.append(f"uart0: sole status=\"okay\" at {okay[0][2]}")
    return errors, notes, len(nodes)


def main(argv):
    if len(argv) > 2 or (len(argv) == 2 and argv[1] in ("-h", "--help")):
        print("usage: check_fingerprint_disabled.py [mt6899-rodin.dts]",
              file=sys.stderr)
        return 2
    target = Path(argv[1]) if len(argv) == 2 else DEFAULT_DTS
    try:
        files = []
        lines = expand(target, [], files)
        errors, notes, nnodes = check(lines)
    except Fail as exc:
        print(f"FAIL: {exc}")
        return 1
    except (OSError, UnicodeDecodeError) as exc:
        print(f"FAIL: cannot read/parse {target}: {exc}")
        return 1
    for note in notes:
        print(f"  ok: {note}")
    print(f"  expanded {len(files)} file(s), {nnodes} node block(s), "
          "zero enroll/DL0/TEE in code")
    if errors:
        for err in errors:
            print(f"FAIL: {err}")
        return 1
    print("PASS: fingerprint xiaomi/goodix/spi2 disabled, no duplicate, "
          "sole okay = uart0, zero enroll/DL0/TEE")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
