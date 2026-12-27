#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Fail-closed checker: rodin (MT6899) display/touch/MIPI stay disabled.

NAO-FLASHABLE guard for the consolidated Linux 7.3 DTS.  Parses the
board DTS as text, expanding #include "..." recursively in order
(dtc/fdtget are not required; a .dtb input is accepted only when
fdtdump is available to turn it back into DTS text, otherwise this
fails closed instead of guessing).

Rules, all must hold or exit 1:
  1. Required display/touch/MIPI nodes exist and EVERY status
     assignment to them (definition and any &label override, in
     include-expansion order) is "disabled":
       display: dsi0 (dsi@1420a000), panel1@0, panel2@1,
                dispsys_config_clk, dispsys1_config_clk,
                ovlsys_config_clk (display clock providers),
                disp_dsc_wrap0, smi_disp_common, disp_iommu
                (DSC wrap + SMI/IOMMU do caminho de display)
       mipi:    mipi_tx_config0, mipi_tx_config1
       touch:   goodix_touch (touch@0), spi1 (spi@11011800, touch bus)
     The LAST assignment of each required node, in include-expansion
     order, must live in the board file mt6899-rodin.dts (after the
     last include): a fragment flip can then never have the final
     word, even if this checker is not run.  (.dtb input exempt:
     fdtdump output has no source files; rule 1 still applies.)
  2. Exactly one status = "okay" in the whole expanded tree, and it
     belongs to uart0 (serial@11001000).  Any other status value
     (including the DT alias "ok") fails.
  3. Any other node whose label/name/compatible looks like
     display/touch/MIPI/DSI/panel/focaltech/disp-pipeline/
     backlight/lcd/brightness/DRM/CRTC/HDMI/LVDS/screen/OLED/
     digitizer/touch-IC-vendor (chipone/raydium/sitronix/cyttsp/
     eeti/egalax/wacom/melfas/parade/hid-over-i2c) and carries a
     status must be "disabled"; such a
     device node (with compatible) and no status at all also
     fails, since absence of status is implicit "okay" in DT.
     Framebuffer/videolfb/fbdev nodes are forbidden outright,
     any status: the LK framebuffer (atag,videolfb) is
     deliberately not described in mt6899-rodin.dts and has no
     vendor reg, so any such node is invented display data
     claiming a scanout path without a proven provider.
  4. Zero DL0 / enroll / raw tokens in code (comments stripped, so
     prohibition comments mentioning them do not trip this), and no
     raw blob inclusion (#include of a .dtb, /incbin/).
     One documented exception: the camera lane's disabled
     cam_raw_a node (mt6899-camera.dtsi) -- exactly its definition
     and compatible lines, and only while that node is disabled.
     Any other raw token fails.
  5. Missing include, include cycle, unbalanced braces,
     /delete-node/ or /delete-property/ (semantics this text parser
     does not model) all fail closed.

Usage: check_display_touch_disabled.py [mt6899-rodin.dts|.dtb]
Default input: the consolidated board DTS in this repo.
Exit: 0 PASS, 1 FAIL (rule violated / unprovable), 2 usage/IO error.
"""
import re
import shutil
import subprocess
import sys
from pathlib import Path

DEFAULT_DTS = (
    Path(__file__).resolve().parent
    / ".."
    / "arch" / "arm64" / "boot" / "dts" / "mediatek" / "mt6899-rodin.dts"
)

# (group, label-or-None, node-name) -- matched by label or by name.
REQUIRED = [
    ("display", "dsi0", "dsi@1420a000"),
    ("display", "rodin_42_02_0a_dsc_vdo", "panel1@0"),
    ("display", "rodin_36_02_0b_dsc_vdo", "panel2@1"),
    ("display", "dispsys_config_clk", "syscon@14000000"),
    ("display", "dispsys1_config_clk", "syscon@14200000"),
    ("display", "ovlsys_config_clk", "syscon@14400000"),
    # DSC wrap + SMI/IOMMU de display: sem REQUIRED, apagar o no
    # passava (scoped so dispara com o no presente). HW=0.
    ("display", "disp_dsc_wrap0", "disp1-dsc-wrap0@14206000"),
    ("display", "smi_disp_common", "smi-disp-comm@1e801000"),
    ("display", "disp_iommu", "iommu@1e816000"),
    ("mipi", "mipi_tx_config0", "mipi-tx-config0@11e90000"),
    ("mipi", "mipi_tx_config1", "mipi-tx-config0@11ea0000"),
    ("touch", "goodix_touch", "touch@0"),
    ("touch", "spi1", "spi@11011800"),
]
UART0_LABEL, UART0_NAME = "uart0", "serial@11001000"

SCOPE_RE = re.compile(r"(?i)dsi|panel|mipi|touch|focaltech|disp|"
                      r"ovlsys|mmsys|mutex|ovl|dsc|"
                      r"atmel|maxtouch|ili\d|elan|himax|edt|goodix|"
                      r"synaptics|novatek|backlight|framebuffer|lcd|"
                      r"videolfb|fbdev|brightness|drm|crtc|hdmi|lvds|"
                      r"screen|oled|digitizer|chipone|raydium|"
                      r"sitronix|hid-over-i2c|cyttsp|eeti|egalax|"
                      r"wacom|melfas|parade")
# LK framebuffer: sem reg vendor, proibido em qualquer status.
FB_FORBIDDEN_RE = re.compile(r"(?i)framebuffer|videolfb|fbdev")
# No de dispositivo display/touch: sem status = "okay" implicito
# no DT, escaparia da contagem okay==1 (ex.: mutex/ovl/dsc novo
# sem status). Endpoint/pinctrl sem compatible nao sao
# dispositivo e ficam fora desta regra.
FORBIDDEN = [
    ("DL0", re.compile(r"(?i)\bdl0\b")),
    ("enroll", re.compile(r"(?i)enroll")),
    # raw as a token or compound (raw-data, cam-raw, raw_mode, ...),
    # but not inside a longer alphanumeric word (e.g. "draw").
    ("raw", re.compile(r"(?i)(?<![a-z0-9])raw(?![a-z0-9])|(?<![a-z0-9])raw[-_]|[-_]raw(?![a-z0-9])")),
]
# Exact (basename, normalised code line) exceptions for rule 4.
RAW_EXCEPTIONS = {
    ("mt6899-camera.dtsi", "cam_raw_a: cam-raw-a@1a800000 {"),
    ("mt6899-camera.dtsi", 'compatible = "mediatek,cam-raw";'),
}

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
    """Prove a <dt-bindings/...> header hides no node/status: it must
    resolve under an ancestor include/ dir and contain only
    preprocessor lines, none carrying status/okay/forbidden tokens
    or braces/semicolons a macro could expand into a node."""
    for anc in [from_dir, *from_dir.parents]:
        cand = anc / "include" / inc
        if cand.is_file():
            break
    else:
        raise Fail(f"{where}: angle include <{inc}> not found under any ancestor include/")
    text = strip_comments(cand.read_text(encoding="utf-8", errors="strict"), cand.name)
    for lineno, line in enumerate(text.splitlines(), 1):
        s = line.strip()
        if not s:
            continue
        if not s.startswith("#") or re.search(r"[;{}]", s):
            raise Fail(f"{cand.name}:{lineno}: non-preprocessor code in header, fail closed: {s}")
        if re.search(r"(?i)status|okay|disabled|\bdl0\b|enroll", s):
            raise Fail(f"{cand.name}:{lineno}: status/forbidden token in header: {s}")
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
    for lineno, line in enumerate(strip_comments(raw, path.name).splitlines(), 1):
        where = f"{path.name}:{lineno}"
        m = INCLUDE_RE.match(line)
        if m:
            if cond_depth:
                raise Fail(f"{where}: #include inside conditional, fail closed")
            inc = m.group(1)
            if inc.endswith((".dtb", ".dtbo", ".h")) or "incbin" in line:
                raise Fail(f"{where}: raw blob/header include forbidden: {line.strip()}")
            lines.extend(expand(path.parent / inc, stack + [path], files))
        elif ANGLE_INCLUDE_RE.match(line):
            if cond_depth:
                raise Fail(f"{where}: #include inside conditional, fail closed")
            hdr = check_angle_header(ANGLE_INCLUDE_RE.match(line).group(1), path.parent, where)
            files.append(hdr)
        elif re.match(r"\s*#ifndef\s+[A-Za-z0-9_]+\s*$", line):
            cond_depth += 1
        elif re.match(r"\s*#endif\s*$", line):
            cond_depth -= 1
            if cond_depth < 0:
                raise Fail(f"{where}: #endif without #ifndef")
        elif re.match(r"\s*#define\b", line):
            dm = DEFINE_RE.match(line)
            if not dm or re.search(r"(?i)status|okay|disabled|\bdl0\b|enroll", line):
                raise Fail(f"{where}: unmodelled #define, fail closed: {line.strip()}")
        elif re.match(r"\s*#\s*(include|ifdef|else|elif|undef|error)\b", line):
            raise Fail(f"{where}: unmodelled preprocessor line: {line.strip()}")
        else:
            if cond_depth and line.strip():
                raise Fail(f"{where}: code inside #ifndef conditional, fail closed")
            lines.append((path, lineno, line))
    if cond_depth:
        raise Fail(f"{path.name}: unterminated #ifndef")
    return lines


class Node:
    __slots__ = ("labels", "name", "ref_label", "where", "statuses", "compatibles")

    def __init__(self, labels, name, ref_label, where):
        self.labels, self.name, self.ref_label, self.where = labels, name, ref_label, where
        self.statuses = []       # [(value, where)]
        self.compatibles = []

    def key(self):
        return self.ref_label or (self.labels[0] if self.labels else self.name)


def parse(lines):
    """Brace-structure parse. Returns list of Node in opening order."""
    nodes, stack, buf, buf_where = [], [], [], None
    # Flatten to a char stream tagged with (file, lineno), string-aware.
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
            if stmt in ("/dts-v1/", "/plugin/") or stmt.startswith("/memreserve/"):
                if stmt.startswith("/memreserve/"):
                    raise Fail(f"{where}: /memreserve/ not modelled, fail closed")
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
                if not name or not all(re.fullmatch(r"[A-Za-z0-9_]+", lb) for lb in labels):
                    raise Fail(f"{where}: unparsable node header {header!r}")
            node = Node(labels, name, ref, buf_where or where)
            nodes.append(node)
            stack.append(node)
            buf_where = None
        elif ch == ";":
            flush_stmt(buf_where or where)
            buf_where = None
        elif ch == "}":
            if "".join(buf).strip():
                raise Fail(f"{where}: junk before '}}': {''.join(buf).strip()!r}")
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


def check(lines, board_final=True):
    errors, notes = [], []

    # Rule 4: forbidden tokens in code (comments already stripped).
    exceptions_used = 0
    for path, lineno, line in lines:
        for token, rx in FORBIDDEN:
            if rx.search(line):
                if token == "raw" and (path.name, " ".join(line.split())) in RAW_EXCEPTIONS:
                    exceptions_used += 1
                    continue
                errors.append(f"{path.name}:{lineno}: forbidden {token} token: {line.strip()}")
    if exceptions_used:
        notes.append(f"raw exception used x{exceptions_used} (disabled cam_raw_a, camera lane)")

    nodes = parse(lines)
    # Identity map: label (definition or &ref) and node name both resolve.
    by_label, by_name = {}, {}
    for node in nodes:
        for lb in node.labels:
            by_label.setdefault(lb, []).append(node)
        if node.ref_label:
            by_label.setdefault(node.ref_label, []).append(node)
        if node.name:
            by_name.setdefault(node.name, []).append(node)

    def assignments(label, name):
        seen, out = set(), []
        for node in by_label.get(label, []) + by_name.get(name, []):
            if id(node) in seen:
                continue
            seen.add(id(node))
            out.extend(node.statuses)
        return out

    def last_assignment(label, name):
        last = None
        for node in nodes:  # include-expansion order
            if label in node.labels or node.ref_label == label \
                    or node.name == name:
                for value, where in node.statuses:
                    last = (value, where)
        return last

    def defined(label, name):
        return any(lb == label for n in nodes for lb in n.labels) or name in by_name

    # Rule 1: required display/touch/MIPI nodes, all assignments disabled.
    for group, label, name in REQUIRED:
        if not defined(label, name):
            errors.append(f"{group}: required node {label} ({name}) not defined")
            continue
        sts = assignments(label, name)
        if not sts:
            errors.append(f"{group}: {label} ({name}) has no status (fail closed)")
        for value, where in sts:
            if value != "disabled":
                errors.append(f"{group}: {label} ({name}) status={value!r} at {where}, want 'disabled'")
        if sts and all(v == "disabled" for v, _ in sts):
            notes.append(f"{group}: {label} ({name}) disabled x{len(sts)}")
        if board_final and sts:
            last = last_assignment(label, name)
            if last and not last[1].startswith("mt6899-rodin.dts:"):
                errors.append(
                    f"{group}: {label} ({name}) last status at "
                    f"{last[1]}, board file must have final word "
                    "(re-disable after last include)")

    # The cam-raw exception is only valid while cam_raw_a is disabled.
    if exceptions_used:
        sts = assignments("cam_raw_a", "cam-raw-a@1a800000")
        if not sts or any(v != "disabled" for v, _ in sts):
            errors.append("cam_raw_a exception void: node not proven disabled")

    # Rules 2+3: global okay accounting and scope guard.
    okay = []
    for node in nodes:
        ident = node.key()
        if FB_FORBIDDEN_RE.search(" ".join(
                node.labels + ([node.name] if node.name else [])
                + ([node.ref_label] if node.ref_label else [])
                + node.compatibles)):
            errors.append(f"{node.where}: framebuffer/videolfb node "
                          f"{ident} forbidden (LK fb nao descrito, "
                          "sem reg vendor, scanout inventado)")
        if node.compatibles and SCOPE_RE.search(" ".join(
                node.labels + ([node.name] if node.name else [])
                + ([node.ref_label] if node.ref_label else [])
                + node.compatibles)):
            seen, agg = set(), []
            for lb in node.labels + ([node.ref_label]
                                     if node.ref_label else []):
                for other in by_label.get(lb, []):
                    if id(other) not in seen:
                        seen.add(id(other))
                        agg.extend(other.statuses)
            if node.name:
                for other in by_name.get(node.name, []):
                    if id(other) not in seen:
                        seen.add(id(other))
                        agg.extend(other.statuses)
            if not agg:
                errors.append(
                    f"{node.where}: display/touch {ident} sem status "
                    f"(okay implicito, fail closed)")
        scoped = bool(SCOPE_RE.search(" ".join(
            node.labels + ([node.name] if node.name else [])
            + ([node.ref_label] if node.ref_label else []) + node.compatibles)))
        for value, where in node.statuses:
            if value not in ("okay", "disabled"):
                errors.append(f"{where}: {ident} status={value!r} not in (okay, disabled), fail closed")
            if value == "okay":
                okay.append((ident, node.name, where))
            if scoped and value != "disabled":
                errors.append(f"{where}: display/touch/mipi-scoped {ident} status={value!r}")
    if len(okay) != 1:
        errors.append(f"exactly 1 status=\"okay\" required (uart0), found {len(okay)}: {okay}")
    elif okay[0][0] != UART0_LABEL and okay[0][1] != UART0_NAME:
        errors.append(f"the single okay must be uart0, found {okay[0]}")
    else:
        notes.append(f"uart0: sole status=\"okay\" at {okay[0][2]}")
    if not defined(UART0_LABEL, UART0_NAME):
        errors.append("uart0 (serial@11001000) not defined")
    return errors, notes, len(nodes)


def main(argv):
    if len(argv) > 2 or (len(argv) == 2 and argv[1] in ("-h", "--help")):
        print(__doc__.strip().splitlines()[-3], file=sys.stderr)
        return 2
    target = Path(argv[1]) if len(argv) == 2 else DEFAULT_DTS
    try:
        if target.suffix in (".dtb", ".dtbo"):
            fdtdump = shutil.which("fdtdump")
            if not fdtdump:
                raise Fail(f"{target}: fdtdump unavailable, cannot prove DTB contents (fail closed)")
            text = subprocess.run([fdtdump, str(target)], capture_output=True,
                                  text=True, timeout=30, check=True).stdout
            lines = [(target, n, ln) for n, ln in
                     enumerate(strip_comments(text, target.name).splitlines(), 1)]
            files = [target]
        else:
            files = []
            lines = expand(target, [], files)
        errors, notes, nnodes = check(
            lines, board_final=target.suffix not in (".dtb", ".dtbo"))
    except Fail as exc:
        print(f"FAIL: {exc}")
        return 1
    except (OSError, UnicodeDecodeError, subprocess.SubprocessError) as exc:
        print(f"FAIL: cannot read/parse {target}: {exc}")
        return 1
    for note in notes:
        print(f"  ok: {note}")
    print(f"  expanded {len(files)} file(s), {nnodes} node block(s), "
          f"zero DL0/enroll/raw outside documented exception")
    if errors:
        for err in errors:
            print(f"FAIL: {err}")
        return 1
    print("PASS: display/touch/mipi disabled, sole okay = uart0, zero DL0/raw/enroll")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
