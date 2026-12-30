#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Fail-closed HW-CCF voter gate for MT6899/rodin (Linux 7.3, HW=0).

Sem voto provado, nao habilita clock: syscon regmap lookup ignores
``status``, so flipping a voter consumer alone can vote PLLs/gates
blind through a disabled hw_ccf. The DTB shell check only proves the
two syscons are disabled; it cannot see that hazard. This source
check therefore requires, all at once:

* hw_ccf (0x10320000/0x2000) and mm_hw_ccf (0x1163a000/0x2000) exist
  exactly once, exact compatible/reg, explicit status="disabled",
  no extra properties and no #clock-cells (not clock providers);
* the only voter votes are the proven allowlist below, each consumer
  present exactly once with explicit status="disabled" (an absent
  status means enabled in DT, so absent fails);
* no clocks/assigned-clocks reference to a voter label anywhere
  (a syscon vote is never a clock), and no voter property outside
  the allowlist (unknown consumer or wrong target fails);
* no other &voter reference anywhere either: the only legal
  mentions are the allowlisted votes plus the single board
  re-disable, so an overlay fragment (target = <&hw_ccf> with
  __overlay__ status="okay"), a generic syscon = <&mm_hw_ccf>
  vote, or an aliases{} export all fail -- none of those is a
  voter property, a clocks= reference or a &label override;
* board level (mt6899-rodin.dts, included last, so its &label
  overrides win in the final DT): each voter/consumer has exactly
  one override whose whole body is status="disabled" -- an "okay",
  a missing/duplicated override, an extra property or a
  /delete-property/ there re-enables blind voting past the dtsi
  checks above, so all of those fail. Missing board text fails;
* the consumers are pinned by path too, not just by label: DT
  merges nodes by path, so reopening ``clock-controller@10000000``
  by name (``/ { soc { clock-controller@10000000 { status =
  "okay"; }; }; };`` after the board re-disable, or inside an
  extra dtsi) flips topckgen alone -- voting blind through the
  disabled hw_ccf -- without touching any label, voter property
  or clocks reference. Each consumer's compatible, unit-address
  token and label definition therefore occur exactly once, in
  mt6899-clocks.dtsi, with exact compatible/reg; no reg tuple
  anywhere may overlap a consumer window except its own
  definition, and no overlay fragment may target a consumer
  (``target = <&topckgen_clk>``) either. A second labelled
  definition of any guarded label in the three named files
  (different node name/address) fails as well; standalone shape
  files may still stub a consumer label, as before;
* every other *.dts/*.dtsi/*.dtso in arch/arm64/boot/dts/mediatek/
  is scanned too: a voter property, a &voter/&consumer override, a
  clocks reference to a voter, a /delete-*/ touching a guarded
  label, or a second node carrying a voter compatible (labelled or
  not -- an unlabelled duplicate syscon evades label checks) in
  any of them fails;
* the voter MMIO windows themselves are pinned by address, not
  just by label/compatible: DT merges nodes by path, so reopening
  ``syscon@10320000`` by name (``&soc { syscon@10320000 { status =
  "okay"; }; };``, or /delete-property/ status there) flips the
  voter without touching any label, and a generic ``syscon`` node
  over the same (or a sub-) window is a second enabled mapping of
  the vote registers. The unit address and the hex base address
  may therefore appear only in the single definition, and no reg
  tuple in any scanned file may overlap a voter window except
  that definition's own; a 3-cell reg (2+1 or 1+2 cells on a
  sub-bus) is read both ways where the high cell allows, and a
  child node inside a voter fails, so neither hides a second
  mapping. Not scanning them fails closed as well: the
  three files above are not the whole include graph, so a flip
  hiding in e.g. mt6899-scpsys.dtsi must not pass unseen.

Any "okay"/unknown status on a voter or consumer fails: enabling
needs measured fenc/RCS vote proof plus Deivison OK, neither of
which this tree has. NAO-FLASHABLE; this credits no HW cell.
"""
import re
import sys
from pathlib import Path

VOTERS = {
    "hw_ccf": ("mediatek,mt6899-hw_ccf", 0x10320000, 0x2000),
    "mm_hw_ccf": ("mediatek,mt6899-mm_hw_ccf", 0x1163A000, 0x2000),
}
# (consumer label, property, voter label): the only proven votes.
ALLOWED_VOTES = {
    ("topckgen_clk", "mediatek,hardware-voter", "hw_ccf"),
    ("apmixedsys_clk", "mediatek,hardware-voter", "hw_ccf"),
    ("dispsys1_config_clk", "mediatek,mm-hw-ccf", "mm_hw_ccf"),
}
VOTER_PROPS = ("mediatek,hardware-voter", "mediatek,mm-hw-ccf")
# Consumer label -> (compatible, addr, size), as defined in
# mt6899-clocks.dtsi. Pinned by path as well as by label: a
# path-merge reopening (clock-controller@10000000 { status =
# "okay"; }) flips the consumer without touching its label.
CONSUMERS = {
    "topckgen_clk": ("mediatek,mt6899-topckgen", 0x10000000, 0x1000),
    "apmixedsys_clk": ("mediatek,mt6899-apmixedsys", 0x1000C000, 0x1000),
    "dispsys1_config_clk": ("mediatek,mt6899-mmsys1", 0x14200000, 0x1000),
}
# Labels whose board-level &override must stay a lone re-disable.
GUARDED = tuple(VOTERS) + tuple(sorted(CONSUMERS))


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def nodes(text):
    """Yield (label, body) for every labelled node, brace-matched."""
    for m in re.finditer(r"(\w+)\s*:\s*[\w@.,+-]+\s*\{", text):
        depth, i = 1, m.end()
        while i < len(text) and depth:
            depth += {"{": 1, "}": -1}.get(text[i], 0)
            i += 1
        if depth:
            raise ValueError(f"unbalanced braces at {m.group(1)}")
        yield m.group(1), text[m.end():i - 1]


def overrides(text):
    """Yield (label, body) for every &label { ... }; brace-matched."""
    for m in re.finditer(r"&(\w+)\s*\{", text):
        depth, i = 1, m.end()
        while i < len(text) and depth:
            depth += {"{": 1, "}": -1}.get(text[i], 0)
            i += 1
        if depth:
            raise ValueError(f"unbalanced braces at &{m.group(1)}")
        yield m.group(1), text[m.end():i - 1]


def prop(body, name):
    m = re.search(r"(?<![\w,-])" + re.escape(name) + r"\s*=\s*([^;]+);", body)
    return m.group(1).strip() if m else None


def reg_tuples(text):
    """Yield (base, length) for every reg tuple in text.

    soc uses 2 address + 2 size cells; a lone 2-cell reg is read
    as 1+1 and 3-cell entries as 2+1/1+2, so a sub-window on a
    sub-bus cannot hide from the overlap checks either.
    """
    for m in re.finditer(r"(?<![\w,-])reg\s*=\s*<([^>]*)>;", text):
        cells = [int(c, 0) for c in
                 re.findall(r"0x[0-9a-fA-F]+|\d+", m.group(1))]
        tuples = [((cells[i] << 32) | cells[i + 1],
                   (cells[i + 2] << 32) | cells[i + 3])
                  for i in range(0, len(cells) - 3, 4)] \
            if len(cells) % 4 == 0 else []
        if len(cells) == 2:
            tuples.append((cells[0], cells[1]))
        if len(cells) % 3 == 0 and len(cells) % 4:
            # 3-cell entries yield no 2+2 tuple at all, so a
            # sub-window syscon on a 2+1/1+2 sub-bus voted
            # unseen. Read both ways; skip the 1+2 reading
            # of a pure 2+1 shape (addr high cell 0, low
            # cell nonzero), whose invented >=4G size would
            # ban every legit 2+1 reg away from the window.
            for i in range(0, len(cells), 3):
                a, b, c = cells[i:i + 3]
                tuples.append(((a << 32) | b, c))
                if a or not b:
                    tuples.append((a, (b << 32) | c))
        yield from tuples


def check(voter_text, clocks_text, board_text=None, extra_texts=None):
    errors = []
    if board_text is None:
        errors.append("board mt6899-rodin.dts not checked; "
                      "&label override could re-enable voter/consumer")
        board_text = ""
    if extra_texts is None:
        errors.append("extra dts/dtsi not checked; a voter flip could "
                      "hide outside the three named files")
        extra_texts = {}
    voter_text, clocks_text = strip_comments(voter_text), strip_comments(clocks_text)
    board_text = strip_comments(board_text)
    extra = {name: strip_comments(text)
             for name, text in sorted(extra_texts.items())}
    both = voter_text + "\n" + clocks_text
    everywhere = both + "\n" + board_text
    found = {}
    for label, body in nodes(both):
        found.setdefault(label, []).append(body)
    sites = [("mt6899-hw-ccf-voter.dtsi", voter_text),
             ("mt6899-clocks.dtsi", clocks_text),
             ("mt6899-rodin.dts", board_text)] + list(extra.items())

    for label, (compat, addr, size) in VOTERS.items():
        bodies = found.get(label, [])
        if len(bodies) != 1:
            errors.append(f"{label}: defined {len(bodies)}x, want exactly 1")
            continue
        body = bodies[0]
        if prop(body, "compatible") != f'"{compat}", "syscon"':
            errors.append(f"{label}: compatible={prop(body, 'compatible')!r}")
        cells = [int(c, 0) for c in re.findall(r"0x[0-9a-fA-F]+|\d+",
                                               prop(body, "reg") or "")]
        if cells != [0, addr, 0, size]:
            errors.append(f"{label}: reg cells {cells}, want [0,{addr:#x},0,{size:#x}]")
        if prop(body, "status") != '"disabled"':
            errors.append(f"{label}: status={prop(body, 'status')!r}, want explicit disabled")
        # prop() reads the first assignment only: a duplicated
        # compatible/reg/status (disabled first, okay second)
        # passed every check above while dtc keeps the last
        # value. Each pinned property must appear exactly once,
        # same guard check-lvts-dts-exact.py applies to lvts.
        for name in ("compatible", "reg", "status"):
            n = len(re.findall(r"(?<![\w,-])" + name + r"\s*=", body))
            if n != 1:
                errors.append(f"{label}: {name} assigned {n}x, want "
                              "exactly 1; a duplicate hides behind "
                              "the first value this checker reads")
        props = set(re.findall(r"(?m)^\s*([#\w,-]+)\s*(?:=|;)", body))
        if props - {"compatible", "reg", "status"}:
            errors.append(f"{label}: extra properties {sorted(props - {'compatible','reg','status'})}")
        if "{" in body:
            errors.append(f"{label}: child node inside voter syscon; "
                          "a nested node is a second mapping surface")
        # A second node with this compatible -- unlabelled, or under
        # another label, in any scanned file -- is a second syscon
        # over the same voter window that label checks cannot see.
        hits = [(name, text.count(f'"{compat}"')) for name, text in sites]
        if hits[0][1] != 1 or any(n for _name, n in hits[1:]):
            errors.append(f"{label}: compatible {compat!r} occurrences "
                          f"{[(name, n) for name, n in hits if n]}, "
                          "want exactly 1 in mt6899-hw-ccf-voter.dtsi")
        # Path-merge / duplicate-window evasion: pin the address.
        for token in (f"@{addr:x}", f"0x{addr:x}"):
            hits = [(name, len(re.findall(re.escape(token) + r"\b",
                                           text, flags=re.I)))
                    for name, text in sites]
            if hits[0][1] != 1 or any(n for _name, n in hits[1:]):
                errors.append(
                    f"{label}: address token {token} occurrences "
                    f"{[(name, n) for name, n in hits if n]}, want "
                    "exactly 1 in mt6899-hw-ccf-voter.dtsi; reopening "
                    "or duplicating the voter window by path/address "
                    "evades label checks")
        # No other reg tuple may overlap the voter window (a
        # sub-window syscon votes through the same registers).
        for name, text in sites:
            for base, length in reg_tuples(text):
                if (base < addr + size and addr < base + length
                        and not (name == sites[0][0]
                                 and (base, length) == (addr, size))):
                    errors.append(
                        f"{label}: reg <{base:#x} +{length:#x}> in "
                        f"{name} overlaps voter window "
                        f"{addr:#x}+{size:#x}")

    # Every voter property anywhere must be an allowlisted vote.
    seen_votes = set()
    for label, body in nodes(both):
        for p in VOTER_PROPS:
            for target in re.findall(re.escape(p) + r"\s*=\s*<&(\w+)>", body):
                seen_votes.add((label, p, target))
    # Voter props outside any labelled node are unproven votes too.
    total = sum(len(re.findall(re.escape(p) + r"\s*=", everywhere))
                for p in VOTER_PROPS)
    if total != len(seen_votes):
        errors.append(f"voter properties: {total} total vs {len(seen_votes)} in labelled nodes")
    if seen_votes != ALLOWED_VOTES:
        errors.append(f"votes {sorted(seen_votes)} != allowlist {sorted(ALLOWED_VOTES)}")

    if set(CONSUMERS) != {c for c, _p, _v in ALLOWED_VOTES}:
        errors.append(f"CONSUMERS {sorted(CONSUMERS)} != allowlist "
                      f"consumers {sorted({c for c, _p, _v in ALLOWED_VOTES})}; "
                      "an unpinned consumer could flip by path-merge")
    for label, (compat, addr, size) in sorted(CONSUMERS.items()):
        bodies = found.get(label, [])
        if len(bodies) != 1:
            errors.append(f"consumer {label}: defined {len(bodies)}x, want exactly 1")
        else:
            body = bodies[0]
            if prop(body, "status") != '"disabled"':
                errors.append(
                    f"consumer {label}: status={prop(body, 'status')!r}; "
                    "sem voto provado nao habilita clock")
            # Duplicate pinned props: first read says disabled/exact,
            # dtc keeps the last -- a lone consumer flip in disguise.
            for name in ("compatible", "reg", "status"):
                n = len(re.findall(r"(?<![\w,-])" + name + r"\s*=", body))
                if n != 1:
                    errors.append(f"consumer {label}: {name} assigned {n}x, "
                                  "want exactly 1; sem voto provado nao "
                                  "habilita clock")
            compats = re.findall(r'"([^"]*)"', prop(body, "compatible") or "")
            if compats not in ([compat], [compat, "syscon"]):
                errors.append(f"consumer {label}: compatible={compats}, "
                              f"want [{compat!r}] (+ optional syscon)")
            cells = [int(c, 0) for c in re.findall(r"0x[0-9a-fA-F]+|\d+",
                                                   prop(body, "reg") or "")]
            if cells != [0, addr, 0, size]:
                errors.append(f"consumer {label}: reg cells {cells}, "
                              f"want [0,{addr:#x},0,{size:#x}]")
        # Path-merge reopening: DT merges by node path, so a second
        # clock-controller@10000000 { status = "okay"; } -- in the
        # board file after the re-disable, in clocks itself, or in
        # any extra dtsi -- flips this consumer with no label,
        # voter property or clocks reference for the checks above
        # to see. Pin compatible + unit address to the single
        # definition in mt6899-clocks.dtsi (the hex base alone is
        # not pinned: 0x10000000 is also a legit size elsewhere).
        for what, pattern in (
                (f"compatible {compat!r}", re.escape(f'"{compat}"')),
                (f"unit-address @{addr:x}", re.escape(f"@{addr:x}") + r"\b")):
            hits = [(name, len(re.findall(pattern, text, flags=re.I)))
                    for name, text in sites]
            if hits[1][1] != 1 or any(n for i, (_n, n) in enumerate(hits)
                                      if i != 1):
                errors.append(
                    f"consumer {label}: {what} occurrences "
                    f"{[(name, n) for name, n in hits if n]}, want "
                    "exactly 1 in mt6899-clocks.dtsi; reopening or "
                    "duplicating the consumer by path evades label "
                    "checks and votes blind")
        # No other reg tuple may overlap the consumer window (a
        # second mapping of the clock controller votes the same).
        for name, text in sites:
            for base, length in reg_tuples(text):
                if (base < addr + size and addr < base + length
                        and not (name == sites[1][0]
                                 and (base, length) == (addr, size))):
                    errors.append(
                        f"consumer {label}: reg <{base:#x} +{length:#x}> "
                        f"in {name} overlaps consumer window "
                        f"{addr:#x}+{size:#x}")
        # Overlay fragment aimed at the consumer: target = <&label>
        # is neither an &label override nor a clocks reference, so
        # its __overlay__ status="okay" flipped unseen. (Voters are
        # already covered by the &reference census below.)
        for name, text in sites:
            if re.search(r"(?<![\w,-])target\s*=\s*<&" + label + r"\b", text):
                errors.append(f"consumer {label}: overlay target in "
                              f"{name}; board re-disable is the only site")

    # Label-definition census for every guarded label, in the
    # three named files: a second labelled definition there
    # (board, different node name or address, status="okay") is
    # a reopening the dtsi definition count and the path census
    # above cannot see. Extra files are exempt: standalone shape
    # .dts stub consumer labels (syscon-mmsys1) by design, and a
    # duplicate label in an included dtsi is a dtc error anyway.
    for label, home in ([(label, 0) for label in VOTERS]
                        + [(label, 1) for label in CONSUMERS]):
        hits = [(name, len(re.findall(r"(?<![\w-])" + label + r"\s*:",
                                      text)))
                for name, text in sites[:3]]
        if hits[home][1] != 1 or any(n for i, (_n, n) in enumerate(hits)
                                     if i != home):
            errors.append(
                f"{label}: label definition occurrences "
                f"{[(name, n) for name, n in hits if n]}, want exactly "
                f"1 in {sites[home][0]}; a second definition reopens "
                "the node past the board re-disable")

    for label in VOTERS:
        if re.search(r"(?:^|[^\w-])(?:clocks|assigned-clocks)\s*=[^;]*<&"
                     + label + r"\b", everywhere):
            errors.append(f"{label} referenced as a clock; voter is not a provider")

    # Reference census: allowlisted votes + the one board
    # re-disable are the only legal &voter mentions. An overlay
    # fragment target, a generic syscon phandle or an aliases{}
    # export is none of voter-prop/clocks=/&label-override, so
    # each voted/enabled blind past the checks above.
    for label in VOTERS:
        want = 1 + sum(1 for _c, _p, v in ALLOWED_VOTES if v == label)
        got = sum(len(re.findall(r"&" + label + r"\b", text))
                  for text in [everywhere, *extra.values()])
        if got != want:
            errors.append(f"{label}: {got} &{label} references, want "
                          f"{want} (allowlisted votes + board "
                          "re-disable); any other reference is an "
                          "unproven vote/overlay surface")

    # Board overrides win over the dtsi: pin each guarded label to a
    # single lone re-disable, and forbid overrides in the dtsi files
    # (a second definition site is exactly how a flip hides).
    board_over = {}
    for label, body in overrides(board_text):
        if label in GUARDED:
            board_over.setdefault(label, []).append(body)
    for label in GUARDED:
        bodies = board_over.get(label, [])
        if len(bodies) != 1:
            errors.append(f"board &{label}: {len(bodies)} overrides, want exactly 1")
        elif bodies[0].strip() != 'status = "disabled";':
            errors.append(f"board &{label}: body {bodies[0].strip()!r}, "
                          'want lone status = "disabled";')
        if re.search(r"&" + label + r"\s*\{", both):
            errors.append(f"&{label} override inside dtsi; board file is the only site")
        if re.search(r"/delete-(?:property|node)/[^;]*\b" + label + r"\b",
                     everywhere):
            errors.append(f"/delete-* touching {label}; status must stay explicit")

    # Every other dts/dtsi/dtso beside the three named files: none
    # may vote, override a guarded label, clock-reference a voter,
    # or delete guarded state. Consumer labels may still be defined
    # or clock-referenced there (standalone shape files do that);
    # only voter semantics are pinned.
    for name, text in extra.items():
        for p in VOTER_PROPS:
            if re.search(re.escape(p) + r"\s*=", text):
                errors.append(f"{name}: voter property {p} outside allowlist site")
        for label in GUARDED:
            if re.search(r"&" + label + r"\s*\{", text):
                errors.append(f"{name}: &{label} override; board file is the only site")
            if re.search(r"/delete-(?:property|node)/[^;]*\b" + label + r"\b",
                         text):
                errors.append(f"{name}: /delete-* touching {label}")
        for label in VOTERS:
            if re.search(r"(?:^|[^\w-])(?:clocks|assigned-clocks)\s*=[^;]*<&"
                         + label + r"\b", text):
                errors.append(f"{name}: {label} referenced as a clock; "
                              "voter is not a provider")
    return errors


def main(argv):
    root = Path(argv[1]) if len(argv) > 1 else Path(__file__).resolve().parent.parent
    dts_dir = root / "arch/arm64/boot/dts/mediatek"
    voter = dts_dir / "mt6899-hw-ccf-voter.dtsi"
    clocks = dts_dir / "mt6899-clocks.dtsi"
    board = dts_dir / "mt6899-rodin.dts"
    try:
        extra = {}
        for pattern in ("*.dts", "*.dtsi", "*.dtso"):
            for path in sorted(dts_dir.glob(pattern)):
                if path not in (voter, clocks, board):
                    extra[path.name] = path.read_text()
        if not extra:
            print("FAIL hw_ccf voter: no extra dts/dtsi found beside "
                  "the three named files; scan would be blind")
            return 1
        errors = check(voter.read_text(), clocks.read_text(),
                       board.read_text(), extra)
    except (OSError, ValueError) as exc:
        print(f"FAIL hw_ccf voter: {exc}")
        return 1
    if errors:
        for e in errors:
            print(f"FAIL hw_ccf voter: {e}")
        return 1
    print("PASS hw_ccf voter fail-closed (2 voters, 3 votes, "
          f"5 board re-disables, {len(extra)} extra dts scanned, "
          "all disabled)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
