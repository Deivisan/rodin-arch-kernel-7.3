#!/usr/bin/env python3
"""Fail-closed aliases/chosen coherence checker for rodin (MT6899), 7.3.

NAO-FLASHABLE, HW=0: offline source validation only; authorises no
flash, reboot, slot switch or UFS write.

Why this exists (lane08 noite-0556): scripts/check-rodin-dtb-status.py
R6 checks the *compiled* /chosen and /aliases, but source-level
incoherence is invisible after dtc merges nodes:

  - mt6899.dtsi (SoC layer) defined chosen/stdout-path=serial0 while
    mt6899-rodin.dts (board layer) defined the identical property.
    Any future board including the SoC dtsi would silently inherit a
    console on uart0 even with uart0 disabled there.  The board copy
    is the only one that may exist; the SoC copy was removed (the
    sole includer is mt6899-rodin.dts, so the DTB is unchanged).
  - R6 only requires bootargs to *contain* the uart0 earlycon
    address, so appending androidboot.selinux=permissive,
    enforcing=0 or a second console=ttyS1 would still pass.

Rules (all fail-closed; missing/unparseable input is a failure):
  A1  aliases exists exactly once, in mt6899.dtsi, and is exactly
      serial0..serial3 -> &uart0..&uart3 (the numbering reservation
      R6 requires; no extra alias, no alias to an undefined label,
      no duplicate alias name).
  A2  alias targets exist as labels in mt6899.dtsi; final status
      (SoC node overridden by the board) is uart0="okay" and
      uart1..uart3="disabled" -- serial1..3 deliberately reserve
      numbering for disabled ports, serial0 must be the live one.
      node_status() only read the SoC node + board &uartN blocks,
      so an &uart0{status="disabled"} / &uart1{status="okay"} in
      any other included .dtsi (e.g. mt6899-pinmux.dtsi, included
      after the board overrides, dtc last-wins), a path-reference
      &{/soc/serial@11001000}, a path-merge serial@11001000 block
      outside the SoC file, /delete-node/ &uartN, or a duplicated
      status= (prop_string reads first, dtc keeps last) all passed
      unseen.  Now: &uartN blocks exist only in the board, exactly
      once each with body exactly status="<want>";, the serial@
      node exists exactly once and only in mt6899.dtsi with a
      single top-level status, and path/delete forms are banned.
  A3  label uartN is bound to serial@1100(N+1)000, defined exactly
      once across the scanned set: swapping the uart0/uart1 labels
      in the SoC file kept every count/status check green while
      serial0 (stdout-path, console=ttyS0) silently moved to the
      physical uart at 0x11002000, the board enabled that node and
      disabled 0x11001000, and earlycon still pointed at the
      disabled 0x11001000 -- label-to-address was never audited.
  C1  chosen exists exactly once across every mediatek DTS/DTSI and
      only in mt6899-rodin.dts; no other file may define aliases or
      chosen.  Path-reference overrides (&{/chosen} { ... };,
      &{/aliases} { ... };) are forbidden everywhere: find_blocks()
      needs `name {`, so `&{/chosen}` slipped past while dtc merges
      the override into /chosen, last property winning -- an
      appended permissive bootargs replaced the audited one unseen.
  C2  chosen/stdout-path is exactly "serial0:921600n8".
  C3  chosen/bootargs is exactly, in order:
        earlycon=mtk8250,mmio32,0x11001000 console=ttyS0,921600n8
      Insecure tokens (permissive, enforcing=0, selinux=0,
      androidboot.selinux=permissive, init=/bin/sh, rdinit=/bin/sh),
      duplicate keys and any extra/missing token fail.
  C5  chosen body is exactly bootargs + stdout-path, once each,
      no child node and no extra property: prop_string() reads the
      first match, so a duplicated stdout-path (dtc last-wins ->
      console silently moves to a disabled uart), a fixed
      kaslr-seed/rng-seed (predictable KASLR/entropy), or
      linux,initrd-start/end (unmeasured initrd window the kernel
      would trust) all passed unseen.  Same exact-statement rule
      for aliases: only the four serialN = &uartN; assignments.
  C4  rodin_defconfig CONFIG_CMDLINE (dead while chosen/bootargs
      exists and no CONFIG_CMDLINE_FORCE/EXTEND is set, but audited
      so it cannot become a second, divergent command line) carries
      no insecure token and no duplicate key.
  C6  every include in the scanned set resolves to a file this
      checker actually scanned: a quoted #include / /include/ must
      name a mediatek .dts/.dtsi in the scanned set (plain basename,
      present), and an angle include must be <dt-bindings/.../*.h>.
      Before this, `#include "evil.inc"` (or "sub/evil.dtsi",
      "../evil.dtsi", an unscanned "evil.dtsi" resolved from the
      cpp search path, /include/, #include_next, <evil.h>) in the
      board/SoC/other DTS inlined a file main() never read -- its
      &{/chosen} permissive bootargs or second aliases merged over
      the audited nodes while this checker printed PASS.
  C7  the audited nodes cannot be removed or reached by another
      name: /delete-node/ chosen|aliases anywhere (e.g. a root
      merge at the end of the board deletes the exact bootargs/
      stdout-path and the serial numbering after they were
      audited; find_blocks() needs `chosen {`, so the deletion
      passed unseen -- the uart delete ban in A2b did not cover
      these nodes), a label on aliases/chosen (a later &label
      override merges over it last-wins, e.g. permissive bootargs,
      and &label is neither a path reference nor a second block),
      and /omit-if-no-ref/ on aliases/chosen (dtc drops the node
      when nothing references it) all fail.
  C8  comment stripping is string-aware: a // or /* inside a
      quoted string is data for cpp/dtc, so model = "//"; followed
      on the same line by a second chosen { ...permissive... }
      merged over the audited node while the old regex stripper
      deleted the override as a "comment" and printed PASS (the
      compiled DTB carried the permissive bootargs).  Markers are
      honoured only outside strings, exactly as cpp honours them.

Usage: check-rodin-aliases-chosen.py [--root DIR]   (default: repo root
two levels above this script).  Exit 0 pass, 1 violations, 2 IO error.
"""

import argparse
import re
import sys
from pathlib import Path

DTS_DIR = "arch/arm64/boot/dts/mediatek"
SOC = "mt6899.dtsi"
BOARD = "mt6899-rodin.dts"
DEFCONFIG = "arch/arm64/configs/rodin_defconfig"

EXPECTED_ALIASES = {"serial%d" % i: "uart%d" % i for i in range(4)}
EXPECTED_STDOUT = "serial0:921600n8"
EXPECTED_BOOTARGS = [
    "earlycon=mtk8250,mmio32,0x11001000",
    "console=ttyS0,921600n8",
]
# C6: cpp #include/#include_next/#import (line-anchored, as cpp
# requires) and dtc /include/ (anywhere).  The target is captured as
# quoted / angle / bare (macro) so audit() can fail closed on any
# form it cannot prove was scanned.
INCLUDE_RE = re.compile(
    r'(?:^[ \t]*#\s*(?:include_next|include|import)\b|/include/)'
    r'\s*(?:"([^"]*)"|<([^>]*)>|([^\s;]+))', flags=re.M)
INSECURE = {
    "permissive",
    "enforcing=0",
    "selinux=0",
    "androidboot.selinux=permissive",
    "init=/bin/sh",
    "rdinit=/bin/sh",
}


def strip_comments(text):
    """Remove /* */ and // comments, string-aware (C8).

    A comment marker inside a double-quoted DTS string is data, not
    a comment, for cpp/dtc: model = "//"; chosen { bootargs =
    "...permissive"; }; on one line merges a second /chosen over
    the audited one (dtc last-wins), but the old regex stripper
    deleted from the // inside the string to end-of-line, so the
    override was invisible and this checker printed PASS (same
    for "/*" ... "*/" spanning the override).  Scan once, tracking
    string state (with backslash escapes) vs comment state, so
    markers are only honoured where cpp honours them.  An
    unterminated block comment is kept verbatim: cpp rejects it,
    and keeping it means anything inside stays visible here too.
    """
    out, i, n = [], 0, len(text)
    while i < n:
        if text.startswith("/*", i):
            end = text.find("*/", i + 2)
            if end < 0:
                out.append(text[i:])
                break
            i = end + 2
        elif text.startswith("//", i):
            end = text.find("\n", i)
            i = n if end < 0 else end
        elif text[i] == '"':
            j = i + 1
            while j < n:
                if text[j] == "\\":
                    j += 2
                    continue
                if text[j] == '"':
                    j += 1
                    break
                j += 1
            out.append(text[i:j])
            i = j
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def find_blocks(text, name):
    """Return bodies of every `name { ... };` block (brace-matched)."""
    bodies = []
    for m in re.finditer(r"(?<![\w-])%s\s*\{" % re.escape(name), text):
        depth, i = 1, m.end()
        while i < len(text) and depth:
            depth += {"{": 1, "}": -1}.get(text[i], 0)
            i += 1
        if depth:
            raise ValueError("unbalanced braces in %s block" % name)
        bodies.append(text[m.end():i - 1])
    return bodies


def prop_string(body, prop):
    m = re.search(r"(?<![\w-])%s\s*=\s*\"([^\"]*)\"\s*;" % re.escape(prop), body)
    return m.group(1) if m else None


def audit_cmdline(tokens, where, bad):
    seen = {}
    for tok in tokens:
        if tok in INSECURE:
            bad.append("%s: insecure boot token %r" % (where, tok))
        key = tok.split("=", 1)[0]
        if key in seen:
            bad.append("%s: duplicate boot key %r (%r, %r)"
                       % (where, key, seen[key], tok))
        seen[key] = tok


def body_statements(body):
    """Top-level `;`-terminated statements; a child node is one
    statement containing `{`, so allowlists below reject it."""
    out, depth, cur = [], 0, ""
    for ch in body:
        cur += ch
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
        elif ch == ";" and depth == 0:
            if cur.strip(" \t\r\n;"):
                out.append(cur.strip())
            cur = ""
    if cur.strip():
        out.append(cur.strip())  # unterminated tail: never matches
    return out


def label_body(text, label):
    """Body of `label: node { ... };`, or None if absent."""
    m = re.search(r"(?<![\w-])%s\s*:\s*[\w@.,-]+\s*\{" % label, text)
    if not m:
        return None
    depth, i = 1, m.end()
    while i < len(text) and depth:
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        i += 1
    if depth:
        raise ValueError("unbalanced braces in %s node" % label)
    return text[m.end():i - 1]


def node_status(soc, board, label):
    """Final status: board &label override wins over the SoC node."""
    final = None
    body = label_body(soc, label)
    if body is not None:
        final = prop_string(body, "status")
    for body in find_blocks(board, "&" + label):
        status = prop_string(body, "status")
        if status is not None:
            final = status
    return final


def audit(soc_raw, board_raw, others, defconfig_raw):
    """others: {filename: text} for every other mediatek DTS/DTSI."""
    bad = []
    soc, board = strip_comments(soc_raw), strip_comments(board_raw)

    # C1b: no path-reference override of /chosen or /aliases anywhere.
    all_texts = {SOC: soc, BOARD: board}
    for fname, raw in sorted(others.items()):
        all_texts[fname] = strip_comments(raw)
    for fname, text in sorted(all_texts.items()):
        for m in re.finditer(r"&\{[^{}]*?/(chosen|aliases)\s*\}", text):
            bad.append("%s: path-reference override of /%s; dtc merges "
                       "it over the audited node (last property wins), "
                       "so it is a second, unaudited definition"
                       % (fname, m.group(1)))
        # C7: deletion / label / omit forms remove or override the
        # audited node without a second `chosen {` block (see above).
        for m in re.finditer(r"/delete-node/\s*([^;]+);", text):
            if re.search(r"(?<![\w-])(chosen|aliases)(?![\w-])",
                         m.group(1)):
                bad.append("%s: /delete-node/ %s; the audited node "
                           "may not be deleted unseen"
                           % (fname, m.group(1).strip()))
        for m in re.finditer(
                r"(?<![\w-])[\w-]+\s*:\s*(?:/omit-if-no-ref/\s*)?"
                r"(chosen|aliases)\s*\{"
                r"|/omit-if-no-ref/\s*(?:[\w-]+\s*:\s*)?"
                r"(chosen|aliases)\s*\{", text):
            bad.append("%s: label or /omit-if-no-ref/ on %s; a "
                       "&label override merges over it last-wins and "
                       "omit drops it when unreferenced, both unseen"
                       % (fname, m.group(1) or m.group(2)))

    # C6: no unscanned include anywhere in the scanned set; an
    # included file main() never read could redefine /chosen or
    # /aliases over the audited nodes (see docstring).
    for fname, text in sorted(all_texts.items()):
        for m in INCLUDE_RE.finditer(text):
            quoted, angle, bare = m.groups()
            if quoted is not None:
                target, ok = quoted, quoted in all_texts
            elif angle is not None:
                target = angle
                ok = (angle.startswith("dt-bindings/")
                      and angle.endswith(".h")
                      and all(part not in ("", ".", "..")
                              for part in angle.split("/")))
            else:
                target, ok = bare, False
            if not ok:
                bad.append("%s: unscanned include %r; only a scanned "
                           "mediatek .dts/.dtsi basename or "
                           "<dt-bindings/.../*.h> may be included, "
                           "anything else can redefine /chosen or "
                           "/aliases unseen" % (fname, target))

    # A2b: uart status is set only by the SoC node + the single
    # board &uartN override; every other spelling dtc would merge
    # over them (other included .dtsi, path reference, path-merge
    # serial@ block, /delete-node/, duplicate status) fails.
    for fname, text in sorted(all_texts.items()):
        for m in re.finditer(r"&\{[^{}]*serial@1100[1-4]000\s*\}", text):
            bad.append("%s: path-reference override of a uart node; "
                       "status is audited only via the board "
                       "&uartN block" % fname)
        for m in re.finditer(r"/delete-node/\s*([^;]+);", text):
            if re.search(r"uart[0-3]|serial@1100[1-4]000", m.group(1)):
                bad.append("%s: /delete-node/ %s; uart nodes may "
                           "not be deleted unseen"
                           % (fname, m.group(1).strip()))
        for i in range(4):
            want = "okay" if i == 0 else "disabled"
            n_serial = len(re.findall(
                r"(?<![\w-])serial@1100%d000\s*\{" % (i + 1), text))
            if n_serial != (1 if fname == SOC else 0):
                bad.append("%s: %d serial@1100%d000 blocks, want %s "
                           "(path-merge redefinition merges over the "
                           "audited uart%d node)"
                           % (fname, n_serial, i + 1,
                              "exactly 1 in the SoC file"
                              if fname == SOC else "none outside "
                              + SOC, i))
            blocks = find_blocks(text, "&uart%d" % i)
            if fname != BOARD:
                if blocks:
                    bad.append("%s: &uart%d override outside %s; an "
                               "included .dtsi merges after the "
                               "board (dtc last-wins) and could flip "
                               "uart%d status unseen"
                               % (fname, i, BOARD, i))
            elif len(blocks) != 1:
                bad.append("%s: %d &uart%d blocks, want exactly 1"
                           % (BOARD, len(blocks), i))
            else:
                stmts = body_statements(blocks[0])
                if len(stmts) != 1 or not re.fullmatch(
                        r'status\s*=\s*"%s"\s*;' % want, stmts[0]):
                    bad.append("%s: &uart%d body %r, want exactly "
                               'status = "%s"; (duplicate status is '
                               "dtc last-wins, /delete-property/ "
                               "drops it to the implicit okay)"
                               % (BOARD, i, stmts, want))
    for i in range(4):
        body = label_body(soc, "uart%d" % i)
        if body is not None:
            n_status = sum(1 for s in body_statements(body)
                           if re.match(r"status\s*=", s))
            if n_status != 1:
                bad.append("%s: uart%d node has %d top-level status "
                           "properties, want exactly 1 (duplicate "
                           "is dtc last-wins)" % (SOC, i, n_status))
    # A3: uartN label bound to its serial@ address, defined once
    # (label swap moves serial0/console to the wrong physical uart
    # while counts and final statuses stay green; see docstring).
    for i in range(4):
        bound = len(re.findall(
            r"(?<![\w-])uart%d\s*:\s*serial@1100%d000\s*\{" % (i, i + 1),
            soc))
        total = sum(len(re.findall(r"(?<![\w-])uart%d\s*:" % i, text))
                    for text in all_texts.values())
        if bound != 1 or total != 1:
            bad.append("uart%d label: %d definition(s), %d bound to "
                       "serial@1100%d000 in %s, want exactly 1 of "
                       "each (serial%d must be the uart at "
                       "0x1100%d000)" % (i, total, bound, i + 1, SOC,
                                          i, i + 1))

    # C1: aliases/chosen placement across the whole mediatek DTS set.
    for fname, raw in sorted(others.items()):
        text = strip_comments(raw)
        for node in ("aliases", "chosen"):
            if find_blocks(text, node):
                bad.append("%s: defines %s; only %s (aliases) / %s "
                           "(chosen) may" % (fname, node, SOC, BOARD))
    if find_blocks(soc, "chosen"):
        bad.append("%s: SoC layer defines chosen; console choice is "
                   "board policy (%s already defines it)" % (SOC, BOARD))
    if find_blocks(board, "aliases"):
        bad.append("%s: board redefines aliases; %s owns them"
                   % (BOARD, SOC))

    # A1/A2: aliases exact, targets defined, final status coherent.
    alias_blocks = find_blocks(soc, "aliases")
    if len(alias_blocks) != 1:
        bad.append("%s: %d aliases blocks, want exactly 1"
                   % (SOC, len(alias_blocks)))
    else:
        pairs = re.findall(r"([\w-]+)\s*=\s*&([\w-]+)\s*;", alias_blocks[0])
        if len(pairs) != len(dict(pairs)):
            bad.append("%s: duplicate alias name in %r" % (SOC, pairs))
        if dict(pairs) != EXPECTED_ALIASES:
            bad.append("%s: aliases %r, want exactly %r"
                       % (SOC, dict(pairs), EXPECTED_ALIASES))
        stmts = body_statements(alias_blocks[0])
        if len(stmts) != len(EXPECTED_ALIASES) or any(
                not re.fullmatch(r"serial[0-3]\s*=\s*&uart[0-3]\s*;",
                                 s) for s in stmts):
            bad.append("%s: aliases body %r, want exactly the four "
                       "serialN = &uartN; assignments, nothing else"
                       % (SOC, stmts))
        for alias, target in pairs:
            if not re.search(r"(?<![\w-])%s\s*:" % re.escape(target), soc):
                bad.append("%s: alias %s -> &%s, label not defined"
                           % (SOC, alias, target))
    for i in range(4):
        want = "okay" if i == 0 else "disabled"
        got = node_status(soc, board, "uart%d" % i)
        if got != want:
            bad.append("uart%d final status %r, want %r "
                       "(serial%d alias coherence)" % (i, got, want, i))

    # C1-C3: the single board chosen.
    chosen_blocks = find_blocks(board, "chosen")
    if len(chosen_blocks) != 1:
        bad.append("%s: %d chosen blocks, want exactly 1"
                   % (BOARD, len(chosen_blocks)))
    else:
        body = chosen_blocks[0]
        stmts = body_statements(body)
        names = [s.split("=", 1)[0].strip() if "=" in s else s
                 for s in stmts]
        if sorted(names) != ["bootargs", "stdout-path"] or any(
                "{" in s or not re.fullmatch(
                    r'(?:bootargs|stdout-path)\s*=\s*"[^"]*"\s*;', s)
                for s in stmts):
            bad.append("%s: chosen body %r, want exactly bootargs + "
                       "stdout-path once each (duplicate is dtc "
                       "last-wins; kaslr-seed/rng-seed/initrd props "
                       "are unmeasured boot claims)" % (BOARD, stmts))
        stdout = prop_string(body, "stdout-path")
        if stdout != EXPECTED_STDOUT:
            bad.append("%s: stdout-path %r, want %r"
                       % (BOARD, stdout, EXPECTED_STDOUT))
        bootargs = prop_string(body, "bootargs")
        if bootargs is None:
            bad.append("%s: chosen has no bootargs" % BOARD)
        else:
            tokens = bootargs.split()
            audit_cmdline(tokens, BOARD + " bootargs", bad)
            if tokens != EXPECTED_BOOTARGS:
                bad.append("%s: bootargs %r, want exactly %r"
                           % (BOARD, tokens, EXPECTED_BOOTARGS))

    # C4: defconfig command line cannot diverge insecurely.
    m = re.search(r'^CONFIG_CMDLINE="([^"]*)"', defconfig_raw, flags=re.M)
    if m:
        audit_cmdline(m.group(1).split(), DEFCONFIG + " CONFIG_CMDLINE", bad)
    if re.search(r"^CONFIG_CMDLINE_(FORCE|EXTEND)=y", defconfig_raw, flags=re.M):
        bad.append("%s: CONFIG_CMDLINE_FORCE/EXTEND set; chosen/bootargs "
                   "is no longer the single command line" % DEFCONFIG)
    return bad


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    args = ap.parse_args(argv)
    root = Path(args.root)
    try:
        dts = root / DTS_DIR
        soc = (dts / SOC).read_text()
        board = (dts / BOARD).read_text()
        others = {p.name: p.read_text() for p in sorted(dts.iterdir())
                  if p.suffix in (".dts", ".dtsi")
                  and p.name not in (SOC, BOARD)}
        defconfig = (root / DEFCONFIG).read_text()
        if not soc.strip() or not board.strip() or not defconfig.strip():
            raise ValueError("empty input file (truncated tree?)")
    except (OSError, ValueError) as exc:
        print("FAIL aliases/chosen: cannot read inputs: %s" % exc)
        return 2
    bad = audit(soc, board, others, defconfig)
    for line in bad:
        print("FAIL aliases/chosen: " + line)
    if bad:
        return 1
    print("PASS aliases/chosen: serial0..3->uart0..3 (uart0 okay, "
          "uart1..3 disabled), single board chosen, bootargs exact")
    return 0


if __name__ == "__main__":
    sys.exit(main())
