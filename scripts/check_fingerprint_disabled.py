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
       spi2:               spi@11012800       ("mediatek,mt6899-spi")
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
  4. No enroll/DL0/TEE wiring in code: enrol*, dl0, mitee, optee,
     tee, ffa, trustzone, secure-monitor, biometric tokens, and no
     probe-enabling properties on the three nodes, until a
     driver+TEE lane lands with explicit authorisation.  Generic
     CONFIG_TEE/CONFIG_OPTEE/CONFIG_ARM_FFA_TRANSPORT =y|m in any
     arch/arm64/configs file is also rejected (rule 6): a built-in
     TEE stack is one DT node away from the biometric path, so it
     stays unarmed until that lane lands with explicit OK.
     driver+TEE lane lands with explicit authorisation.  TEE/
     OPTEE and foreign TEE clients (AMDTEE/QCOMTEE/ARM_TSTEE/
     FF-A/fTPM/TRUSTED_KEYS_TEE, incl. default-y/m symbols that
     never appear in defconfig) must stay pinned off exactly in
     rodin_defconfig, seed-off.config and the power-failclosed
     fragment; any other mention in arch/arm64/configs fails.
     Exact-symbol match only: NETFILTER_XT_TARGET_TEE is an
     iptables target, not a TEE, and stays allowed.
  6. Exact vendor facts, no drift: each definition carries only
     its allowlisted properties with exact values (spi2 reg/IRQ
     754/pad/reset/tickdly, xiaomi 8 MHz/netlink 29/power-type 1,
     goodix compatible only), sits under its vendor parent
     (odm / root / soc), has no children, and every &label board
     override carries status only -- no compatible fallback, reg
     move or extra child smuggled through an override.  Labels
     are exact singletons (an extra alias label would let an
     &alias override smuggle wiring/children past the &label
     checks), each node has exactly one board override carrying
     exactly status = "disabled", and odm itself is exact
     (sole label, root parent, simple-bus props, no &odm
     override) with exactly the one sensor child.  No fingerprint driver source
     (xiaomi-fp/goodix-fp compatible, enrol*/mitee token under
     drivers/ or include/) except the exact fail-closed skeleton
     allowlisted in SKELETON_FILES, which must be present, carry
     its refusal markers and contain no enrol/TEE/IRQ/bus/input
     token or success return; and no CONFIG_*FINGERPRINT* /
     *BIOMETRIC* =y|m in arch/arm64/configs, the skeleton symbol
     included; missing drivers/ or configs/ next to the DTS
     fails closed (unprovable).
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
    ("spi2", "spi@11012800", "mediatek,mt6899-spi"),
]
UART0_LABEL, UART0_NAME = "uart0", "serial@11001000"

# A fingerprint-looking node that is not one of REQUIRED is a duplicate.
SCOPE_RE = re.compile(
    r"(?i)fingerprint|goodix-fp|xiaomi-fp|spi2@|spi@11012800"
    # Vendor/model aliases of the same sensor class: a second node
    # named innocuously (sensor@0) with a Goodix GF / Egis / Silead
    # or short ",fp" compatible is still a duplicate sensor, even
    # disabled.  Touch compatibles (goodix,gt*/berlin) do not match.
    r"|(?:egis|egistec|silead),|goodix,gf\d"
    r"|,[a-z0-9_-]*[-_]fp(?:[-_][a-z0-9_-]*)?(?:\s|$)"
    r"|,fp(?:[-_][a-z0-9_-]*)?(?:\s|$)"
    # Vendor spi_tee: underscore derrota \btee\b do FORBIDDEN.
    r"|spi[_-]tee")
FORBIDDEN = [
    ("enroll", re.compile(r"(?i)enrol")),
    ("DL0", re.compile(r"(?i)\bdl0\b")),
    ("TEE", re.compile(
        r"(?i)\b(mitee|optee|tee|ffa|trustzone|biometric|"
        r"secure[-_]monitor|secure[-_]world)\b")),
]

# Exact definition properties (normalised statement text), vendor
# facts from mt6899-fingerprint.dtsi header.  Anything else on the
# node -- wiring, boolean flag, drifted reg/IRQ/frequency -- fails.
EXPECTED = {
    "xiaomi_fingerprint": ("odm", {
        "compatible": 'compatible = "xiaomi,xiaomi-fp"',
        "reg": "reg = <0>",
        "spi-max-frequency": "spi-max-frequency = <8000000>",
        "netlink-event": "netlink-event = <29>",
        "power-type": "power-type = <1>",
        "status": 'status = "disabled"',
    }),
    "goodix_fp": ("/", {
        "compatible": 'compatible = "mediatek,goodix-fp"',
        "status": 'status = "disabled"',
    }),
    "spi2": ("soc", {
        "compatible": 'compatible = "mediatek,mt6899-spi"',
        "mediatek,pad-select": "mediatek,pad-select = <0>",
        "mediatek,reset-bit": "mediatek,reset-bit = <16>",
        "mediatek,tickdly": "mediatek,tickdly = <12>, <0>",
        "reg": "reg = <0 0x11012800 0 0x100>, <0 0x11036000 0 0x10>",
        "interrupts": "interrupts = <GIC_SPI 754 IRQ_TYPE_LEVEL_HIGH>",
        "#address-cells": "#address-cells = <1>",
        "#size-cells": "#size-cells = <0>",
        "status": 'status = "disabled"',
    }),
}
# odm bus itself: exact form, no &odm override at all.
ODM_EXPECTED = [("compatible", 'compatible = "simple-bus"'),
                ("#address-cells", "#address-cells = <1>"),
                ("#size-cells", "#size-cells = <0>")]
DRIVER_RE = re.compile(
    r"(?i)xiaomi-fp|goodix-fp|enrol|\bmitee\b|egistec|silead"
    r"|xiaomi[_-]spi[_-]tee|fp_(?:driver|netlink|platform)\b|xiaomi_fp\b"
    r"|\begis,|goodix,gf\d"
    r"|,[a-z0-9_-]*[-_]fp(?:[-_][a-z0-9_-]*)?[\"\s]"
    r"|,fp(?:[-_][a-z0-9_-]*)?[\"\s]")
# The one allowed fingerprint driver: a fail-closed skeleton that
# claims the two vendor compatibles only to refuse probe.  Exact
# paths, exact refusal markers, and a stricter token ban than
# DRIVER_RE (which its compatible strings would otherwise trip).
# Anything else fingerprint-shaped under drivers/ still fails.
SKELETON_FILES = {
    "drivers/input/rodin-fingerprint.c": [
        "return rodin_fingerprint_identity_gate(&data);",
        "{ .compatible = RODIN_FP_COMPAT_XIAOMI,",
        "{ .compatible = RODIN_FP_COMPAT_PLACEHOLDER,",
        # Present-but-malformed vendor u32 must refuse -EINVAL,
        # never normalise to match data (probe parsing guard).
        "of_find_property(dev->of_node, prop, NULL)",
        "p->length != sizeof(u32)",
    ],
    "drivers/input/rodin-fingerprint-gate.h": [
        '#define RODIN_FP_COMPAT_XIAOMI "xiaomi,xiaomi-fp"',
        '#define RODIN_FP_COMPAT_PLACEHOLDER "mediatek,goodix-fp"',
        "return -ENODEV;",
    ],
    "drivers/input/Kconfig.rodin-fingerprint": [
        "config INPUT_RODIN_FINGERPRINT",
    ],
    "drivers/input/Makefile.rodin-fingerprint": [
        "obj-$(CONFIG_INPUT_RODIN_FINGERPRINT)",
    ],
}
# Filename sozinho e evidencia: xiaomi_spi_tee.c vazio hoje e o
# driver vendor amanha, sem token p/ DRIVER_RE ver.
DRIVER_FILENAME_RE = re.compile(
    r"(?i)spi[_-]tee|xiaomi[-_]fp|goodix[-_]fp|mitee|egistec|silead")
SKELETON_FORBIDDEN_RE = re.compile(
    r"(?i)enrol|mitee|optee|biometric|spi[_-]tee|request_irq"
    r"|devm_request"
    # Barramento do sensor (spi2, 8 MHz) + ABI vendor netlink-event
    # 29: qualquer API SPI/netlink no skeleton arma a transferencia
    # mesmo recusando probe depois; nao so sync/write/read.
    r"|spi_(?:sync|write|read|async|transfer|message|setup)\b"
    r"|spi_(?:register_driver|new_device|alloc_device|busnum_to_master)\b"
    r"|module_spi_driver"
    r"|struct\s+spi_(?:driver|device|controller|message|transfer)\b"
    r"|linux/spi/spi\.h|netlink_kernel_create|netlink_unicast"
    r"|net/netlink\.h|i2c_transfer|input_register"
    r"|input_allocate|misc_register|regulator_get|clk_get"
    r"|gpio_request|gpiod_get|request_firmware|\btee_")
# Literal-zero success in any spelling/position: "return 0;",
# "return (0);", "return 0x0;", "if (x) return -0;" all claim the
# sensor.  Anchoring to line start / bare 0 let "(0)" slip through.
# Legit ternaries ("return p ? -EINVAL : 0;") do not match: the
# zero must be the whole returned expression.
SKELETON_SUCCESS_RE = re.compile(
    r"\breturn\s*(?:\(\s*(?:unsigned\s+)?(?:int|long|short|char)"
    r"\s*\)\s*)?\(*\s*[-+]?\s*(?:0[xX]0+|0[bB]0+|0+"
    r"|!\s*[1-9]\d*)\s*[uUlL]*\s*\)*\s*;")
CONFIG_RE = re.compile(
    r"^CONFIG_([A-Z0-9_]*(FINGERPRINT|BIOMETRIC)[A-Z0-9_]*|"
    # Short/foreign names arm the same path: *_FP, MITEE, TEE_*,
    # OPTEE_* and the fp vendors.  Exact-segment only, so
    # NETFILTER_XT_TARGET_TEE (iptables) and OF_FPGA_REGION stay
    # legal, as does TOUCHSCREEN_GOODIX_BERLIN_SPI (touch).
    r"TEE(_[A-Z0-9]+)*|OPTEE(_[A-Z0-9]+)*|ARM_FFA_TRANSPORT|"
    r"MITEE(_[A-Z0-9]+)*|[A-Z0-9]+_FP(_[A-Z0-9]+)*|"
    # CONFIG_XIAOMI_SPI_TEE: TEE nao e o 1o segmento. So o
    # segmento SPI_TEE: NETFILTER_XT_TARGET_TEE segue legal.
    r"([A-Z0-9]+_)?SPI_TEE(_[A-Z0-9]+)*|"
    r"FP_(?!GA)[A-Z0-9_]+|GOODIX_GF[A-Z0-9_]*|"
    r"EGIS[A-Z0-9_]*|SILEAD[A-Z0-9_]*)=[ym]$")
# Exact symbols only (substring traps stay legal, see docstring).
# Default-y/m upstream (pinado 5e357b17): TEE_DMABUF_HEAPS=y,
# OPTEE_STATIC_PROTMEM_POOL=y, TRUSTED_KEYS_TEE=y, AMDTEE=m,
# QCOM_PAS_TEE=m -- absent from defconfig is not off.
TEE_OFF = ("AMDTEE", "ARM_FFA_SMCCC", "ARM_FFA_TRANSPORT",
           "ARM_TSTEE", "OPTEE", "OPTEE_INSECURE_LOAD_IMAGE",
           "OPTEE_STATIC_PROTMEM_POOL", "QCOMTEE", "QCOM_PAS_TEE",
           "TCG_FTPM_TEE", "TEE", "TEE_DMABUF_HEAPS",
           "TRUSTED_KEYS_TEE")
TEE_PIN_FILES = ("rodin_defconfig", "seed-off.config",
                 "rodin-73-power-failclosed.config")


def check_tee_config_texts(texts):
    """texts: {config filename: text}. Exact pin or FAIL."""
    errors = []
    for name in TEE_PIN_FILES:
        if name not in texts:
            errors.append(f"arch/arm64/configs/{name}: missing, "
                          "TEE pins unprovable, fail closed")
    for name, text in sorted(texts.items()):
        lines = text.splitlines()
        for sym in TEE_OFF:
            pin = f"# CONFIG_{sym} is not set"
            exact = [ln for ln in lines if ln == pin]
            bad = [ln for ln in lines
                   if re.search(rf"\bCONFIG_{sym}\b", ln)
                   and ln != pin]
            for ln in bad:
                errors.append(f"arch/arm64/configs/{name}: TEE/"
                              f"fingerprint symbol not pinned off: "
                              f"{ln.strip()}")
            want = 1 if name in TEE_PIN_FILES else None
            if want is not None and len(exact) != want:
                errors.append(f"arch/arm64/configs/{name}: pin "
                              f"{pin!r} x{len(exact)}, want x1")
            elif want is None and len(exact) > 1:
                errors.append(f"arch/arm64/configs/{name}: pin "
                              f"{pin!r} duplicated x{len(exact)}")
        for lineno, line in enumerate(lines, 1):
            if CONFIG_RE.match(line.strip()):
                errors.append(f"arch/arm64/configs/{name}:{lineno}: "
                              "fingerprint config enabled: "
                              f"{line.strip()}")
    return errors


# Probe-enabling wiring must not appear on the three nodes yet.
WIRING_RE = re.compile(
    r"^(pinctrl-\d+|pinctrl-names|clocks|clock-names|interrupts|"
    r"interrupt-parent|[\w,-]+-supply|[\w,-]*gpio[\w,-]*|"
    r"power-domains|dmas|dma-names|iommus|resets|reset-names|"
    r"assigned-[\w,-]+|memory-region|wakeup-source|"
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
        pm = re.match(r"^([#\w,-]+)\s*=", stmt)
        if pm:
            node.props.append((pm.group(1), stmt, where))
        elif re.fullmatch(r"[#\w,-]+", stmt):
            node.props.append((stmt, stmt, where))  # boolean flag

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
        if node.labels != [label]:
            errors.append(f"{label}: labels {node.labels} != "
                          f"[{label!r}] exact singleton (alias "
                          "label smuggles &alias wiring/children, "
                          "fail closed)")
        if node.compatibles != [compat]:
            errors.append(f"{label}: compatible {node.compatibles} != "
                          f"[{compat!r}] at {node.where}")
        blocks = [node] + [n for n in nodes if n.ref_label == label]
        if len(blocks) != 2:
            errors.append(f"{label} ({name}): {len(blocks) - 1} "
                          "board override(s), want exactly 1 "
                          "(fail closed)")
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
        parent_name, expected = EXPECTED[label]
        if node.parent is None or node.parent.name != parent_name:
            errors.append(f"{label}: parent "
                          f"{node.parent.name if node.parent else None!r} "
                          f"!= vendor parent {parent_name!r}")
        got = {}
        for prop, stmt, where in node.props:
            if prop in got:
                errors.append(f"{where}: {label} duplicate prop {prop!r}")
            got[prop] = stmt
        if got != expected:
            errors.append(f"{label}: props {got} != exact vendor "
                          f"allowlist {expected} (drift/wiring, "
                          "fail closed)")
        for b in blocks[1:]:  # &label override: exact status only
            got_ov = [(prop, stmt) for prop, stmt, _ in b.props]
            if got_ov != [("status", 'status = "disabled"')]:
                errors.append(f"{b.where}: &{label} override props "
                              f"{got_ov} != exact "
                              "[('status', 'status = \"disabled\"')] "
                              "(no compatible/reg/duplicate "
                              "smuggling, fail closed)")
        for b in blocks:
            for child in defs:
                if child.parent is b:
                    errors.append(f"{child.where}: child {child.name} "
                                  f"under {label}, fail closed")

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

    odm_defs = [n for n in defs if "odm" in n.labels]
    if len(odm_defs) != 1:
        errors.append(f"odm: want exactly 1 definition, "
                      f"found {len(odm_defs)}")
    else:
        odm = odm_defs[0]
        if odm.labels != ["odm"] or odm.name != "odm" or \
                odm.parent is None or odm.parent.name != "/":
            errors.append(f"odm: labels/name/parent "
                          f"{odm.labels}/{odm.name}/"
                          f"{odm.parent.name if odm.parent else None} "
                          "!= exact ['odm']/odm/root (fail closed)")
        got_odm = [(prop, stmt) for prop, stmt, _ in odm.props]
        if got_odm != ODM_EXPECTED:
            errors.append(f"odm: props {got_odm} != exact "
                          f"{ODM_EXPECTED} (bus drift/ranges, "
                          "fail closed)")
        odm_children = [n.name for n in defs
                        if n.parent is odm_defs[0]]
        if odm_children != ["xiaomi-fingerprint@0"]:
            errors.append(f"odm children {odm_children} != "
                          "['xiaomi-fingerprint@0'] (second sensor "
                          "under &odm, fail closed)")
        for n in nodes:
            if n.ref_label == "odm":
                errors.append(f"{n.where}: &odm override not "
                              "allowed at all (exact odm form, "
                              "fail closed)")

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


def check_driver_config(dts_path):
    """Only the fail-closed skeleton driver; no config (TEE blocker).

    Root is derived from .../arch/arm64/boot/dts/mediatek/<dts>.
    Missing drivers/ or configs/ is unprovable, hence FAIL.
    """
    errors = []
    root = dts_path.resolve().parents[5]
    drivers, include = root / "drivers", root / "include"
    configs = root / "arch" / "arm64" / "configs"
    if not drivers.is_dir() or not configs.is_dir():
        return [f"drivers/ or arch/arm64/configs/ missing under "
                f"{root}: cannot prove no fingerprint driver/config, "
                "fail closed"]
    seen_skeleton = set()
    for base in (drivers, include):
        if not base.is_dir():
            continue
        for f in sorted(base.rglob("*")):
            if f.suffix not in (".c", ".h", ".rs") and not (
                    f.name.startswith(("Kconfig", "Makefile"))):
                continue
            try:
                text = f.read_text(encoding="utf-8", errors="strict")
            except (OSError, UnicodeDecodeError) as exc:
                errors.append(f"{f}: unreadable, fail closed: {exc}")
                continue
            rel = f.relative_to(root).as_posix()
            if rel not in SKELETON_FILES and \
                    DRIVER_FILENAME_RE.search(rel):
                errors.append(
                    f"{rel}: fingerprint/TEE driver filename "
                    "before TEE lane, fail closed")
            if rel in SKELETON_FILES:
                seen_skeleton.add(rel)
                for marker in SKELETON_FILES[rel]:
                    if marker not in text:
                        errors.append(
                            f"{rel}: skeleton refusal marker "
                            f"missing: {marker!r}, fail closed")
                if SKELETON_SUCCESS_RE.search(text):
                    errors.append(
                        f"{rel}: skeleton success return, "
                        "fail closed")
                for lineno, line in enumerate(text.splitlines(), 1):
                    if SKELETON_FORBIDDEN_RE.search(line):
                        errors.append(
                            f"{rel}:{lineno}: skeleton forbidden "
                            f"token: {line.strip()}")
                continue
            for lineno, line in enumerate(text.splitlines(), 1):
                if DRIVER_RE.search(line):
                    errors.append(
                        f"{f.relative_to(root)}:{lineno}: fingerprint "
                        f"driver token before TEE lane: {line.strip()}")
    for rel in sorted(set(SKELETON_FILES) - seen_skeleton):
        errors.append(f"{rel}: fail-closed skeleton missing, "
                      "compatible unclaimed, fail closed")
    texts = {}
    for f in sorted(configs.iterdir()):
        if not f.is_file():
            continue
        for lineno, line in enumerate(
                f.read_text(encoding="utf-8", errors="strict")
                .splitlines(), 1):
            if CONFIG_RE.match(line.strip()):
                errors.append(f"arch/arm64/configs/{f.name}:{lineno}: "
                              f"fingerprint/TEE config enabled: "
                              f"{line.strip()}")
        if f.is_file():
            texts[f.name] = f.read_text(encoding="utf-8",
                                        errors="strict")
    errors += check_tee_config_texts(texts)
    return errors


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
        errors += check_driver_config(target)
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
    print("PASS: fingerprint xiaomi/goodix/spi2 disabled, exact vendor "
          "props, no duplicate/child/driver/config, sole okay = "
          "uart0, zero enroll/DL0/TEE")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
