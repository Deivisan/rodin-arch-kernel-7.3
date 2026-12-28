#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Fail-closed checker: rodin (MT6899) interrupt description audit.

NAO-FLASHABLE guard for the consolidated Linux 7.3 DTS.  Text-parses
the board DTS expanding #include "..." in order (no dtc required).

Rules, all must hold or exit 1:
  1. GIC: exactly one arm,gic-v3 node, #interrupt-cells = <3>
     (upstream form; vendor 4th ppi-partition cell stays dropped).
     Root interrupt-parent = <&gic>; the only other parents in the
     tree are timer -> &gic and mt6685_rtc -> &mt6685_mfd.  Any new
     interrupt-parent fails for review.
  2. Every GIC specifier is 3-cell LEVEL_HIGH (type 4), spelled
     <GIC_SPI n IRQ_TYPE_LEVEL_HIGH> / <GIC_PPI n ...> or numeric
     <0 n 4> / <1 n 4>.  Ranges: SPI 0..987 (INTID 32..1019),
     PPI 0..15 (INTID 16..31).  Edge/other types fail for review:
     no consumer in this tree is edge-triggered via the GIC (EINT
     edge handling belongs to the not-yet-ported EINT driver).
  3. No duplicate (kind, number) across different nodes.  The only
     legitimate repeats are the same node re-described by two
     fragments that dtc merges (spi@11011800 SPI 753 in
     mt6899-i2c-spi.dtsi + mt6899-touch-goodix.dtsi, spi@11013800
     SPI 755 in mt6899-i2c-spi.dtsi + mt6899-nfc.dtsi) with an
     identical specifier; anything else is a conflict.
  4. Non-GIC interrupts: mt6685_rtc <0x9 0> (2-cell, parent
     &mt6685_mfd) and lane-11 PMICs mt6363 <4 0 4> + mt6368 <5 0 4>
     (3-cell, parent &spmi, #interrupt-cells = <3>, both together).
     A bare 1-cell specifier (old vendor <4>/<5>) is malformed.  interrupts-extended must not appear (vendor &pio
     253/255 routing is omitted until pinctrl/EINT are ported).
  5. Secondary controllers keep their cell counts: spmi <3>, pio <2>,
     mt6685_mfd <2>, mt6363 <3>, mt6368 <3> (bindings const 3),
     PCIe host + intc <1> (x4),
     and every interrupt-map entry targets its own pcie_intcN.
  6. EINT: apirq@11ce0000 (mediatek,mt6983-eint) exactly once,
     GIC_SPI 910, status disabled, NOT an interrupt-controller
     (consumers reference &pio, never &eint), no mediatek,eint
     phandle on pio yet, pio and gpio@10005000 both disabled.
     Touch GPIO9 therefore stays unrouted/masked.
  7. Orphan fragments: no mt6899*.dtsi may be unreachable from the
     board DTS (mt6899-apu-iommu-power.dtsi, whose SPI 302/307
     duplicated mt6899-iommu-smi.dtsi, was deleted in orch1/lane08).
  8. interrupt-names count matches specifier count per node.
  9. EINT matrix (mediatek,pins): exactly 152 <id instance index
     debounce> tuples, ids exactly 0-130 + 235-255 (gap 131-234
     has no EINT and must not gain one), no duplicate id or
     (instance, index), per-instance indices contiguous with
     counts 12/46/40/33/21, debounce 1 only on ids 0-34,
     instance-num = <5>, total-pin-number = <256>, 5 reg windows
     and reg-names eint-e/s/w/n/c in order.
 10. PCIe wake IRQ145: GPIO145 sits in the 131-234 EINT gap, so
     the vendor &pio IRQ145 claim cannot route on MT6899 as
     described; pcie-eint stays exactly once, disabled, with no
     interrupts/interrupt-parent until vendor fragments are
     re-read on the local build machine and the contradiction is resolved.
 11. Malformed shape: an interrupts value must be a comma list
     of <...> groups only (a string, empty value or missing
     comma is malformed, not silently zero specifiers).

Usage: check_rodin_interrupts.py [mt6899-rodin.dts]
Exit: 0 PASS, 1 FAIL, 2 usage/IO error.
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT = (HERE.parent / "arch" / "arm64" / "boot" / "dts"
           / "mediatek" / "mt6899-rodin.dts")
ORPHAN_OK = set()  # apu-iommu-power deleted (orch1/lane08)
MERGE_OK = {("SPI", 753, "spi@11011800"), ("SPI", 755, "spi@11013800")}


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/",
                  lambda m: "\n" * m.group(0).count("\n"), text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def expand(path, seen, out, reachable):
    """Append (file, lineno, line) with #include expanded in order."""
    if path in seen:
        raise ValueError(f"include cycle at {path}")
    seen = seen | {path}
    reachable.add(path.name)
    for lineno, line in enumerate(
            strip_comments(path.read_text()).splitlines(), 1):
        m = re.match(r'\s*#include\s+"([^"]+)"', line)
        if m:
            inc = path.parent / m.group(1)
            if not inc.is_file():
                raise ValueError(f"{path.name}:{lineno} missing {m.group(1)}")
            expand(inc, seen, out, reachable)
        else:
            out.append((path.name, lineno, line))


def main(argv):
    if len(argv) > 2:
        print(__doc__)
        return 2
    board = Path(argv[1]) if len(argv) == 2 else DEFAULT
    if not board.is_file():
        print(f"FAIL: no such DTS: {board}", file=sys.stderr)
        return 2
    lines, reachable = [], set()
    try:
        expand(board, set(), lines, reachable)
    except (ValueError, OSError) as exc:
        print(f"FAIL: {exc}")
        return 1
    text = "\n".join(l for _, _, l in lines)
    # Map char offset -> (file, lineno) for diagnostics.
    starts, pos = [], 0
    for name, lineno, line in lines:
        starts.append((pos, name, lineno))
        pos += len(line) + 1

    def where(off):
        cur = starts[0]
        for s in starts:
            if s[0] > off:
                break
            cur = s
        return f"{cur[1]}:{cur[2]}"

    fails = []

    def fail(msg):
        fails.append(msg)

    # Node stack tracking for enclosing node name of each property.
    # Tokenise braces / node headers / properties in order.
    specs = []          # (kind, num, node, where)
    parents = []        # (target, node, where)
    cells = []          # (value, node, where)
    stack = []          # node names
    occurrences = []    # node occurrence dicts in expansion order
    token = re.compile(
        r"(?:(?P<label>[\w-]+):\s*)?(?P<node>[\w@,./-]+)\s*\{"
        r"|(?P<close>\};)"
        r"|(?P<prop>#?[\w,-]+)\s*=\s*(?P<val>[^;{}]*);"
        r"|(?P<flag>interrupt-controller|gpio-controller)\s*;")
    cur = None
    for m in token.finditer(text):
        if m.group("node"):
            stack.append(m.group("node"))
            cur = {"node": m.group("node"),
                   "label": m.group("label"),
                   "where": where(m.start()), "props": {}}
            occurrences.append(cur)
        elif m.group("close"):
            if stack:
                stack.pop()
            cur = occurrences[-1] if occurrences else None
            # Re-find enclosing occurrence is approximate; properties
            # after a child closes belong to the parent, which the
            # audit only needs for status of eint/pio/gpio (checked
            # by direct text rules below), so this is sufficient.
            for occ in reversed(occurrences):
                if occ["node"] == (stack[-1] if stack else None):
                    cur = occ
                    break
        elif cur is not None and m.group("prop"):
            cur["props"].setdefault(m.group("prop"), []).append(
                (m.group("val").strip(), where(m.start())))
        elif cur is not None and m.group("flag"):
            cur["props"].setdefault(m.group("flag"), []).append(
                ("", where(m.start())))

    # --- GIC + parents + cells -------------------------------------
    gic = [o for o in occurrences
           if any("arm,gic-v3" in v for v, _ in
                  o["props"].get("compatible", []))]
    if len(gic) != 1:
        fail(f"arm,gic-v3 nodes: {len(gic)}, want 1")
    elif gic[0]["props"].get("#interrupt-cells", [("", "")])[0][0] != "<3>":
        fail(f"GIC #interrupt-cells != <3> at {gic[0]['where']}")

    for occ in occurrences:
        for val, w in occ["props"].get("interrupt-parent", []):
            parents.append((val, occ["node"], w))
        for val, w in occ["props"].get("#interrupt-cells", []):
            cells.append((val, occ["node"], w))
    want_parents = sorted(["<&gic>", "<&gic>", "<&mt6685_mfd>",
                           "<&spmi>", "<&spmi>"])
    got_parents = sorted(p[0] for p in parents)
    if got_parents != want_parents:
        fail(f"interrupt-parents {parents}, want root+timer &gic, "
             f"mt6685_rtc &mt6685_mfd, mt6363+mt6368 &spmi")
    want_cells = sorted(["<3>"] * 4 + ["<2>"] * 2 + ["<1>"] * 4)
    if sorted(c[0] for c in cells) != want_cells:
        fail(f"#interrupt-cells {cells}, want GIC+spmi+mt6363+mt6368<3> "
             f"pio/mt6685<2> pcie<1>x4")

    if "interrupts-extended" in text:
        fail("interrupts-extended present (vendor &pio routing "
             "must stay omitted until pinctrl/EINT port)")

    # --- Specifiers -------------------------------------------------
    for occ in occurrences:
        for val, w in occ["props"].get("interrupts", []):
            if not re.fullmatch(r"<[^>]*>(\s*,\s*<[^>]*>)*", val):
                fail(f"{w} {occ['node']}: malformed interrupts "
                     f"value {val!r} (want comma list of <...> groups)")
                continue
            groups = re.findall(r"<([^>]*)>", val)
            names = occ["props"].get("interrupt-names", [])
            if names:
                n_names = len(re.findall(r'"[^"]+"', names[0][0]))
                if n_names != len(groups):
                    fail(f"{w} {occ['node']}: {len(groups)} specifiers "
                         f"vs {n_names} interrupt-names")
            for g in groups:
                toks = g.split()
                if len(toks) == 3 and toks[0] in ("GIC_SPI", "GIC_PPI"):
                    kind, num, typ = toks[0][4:], toks[1], toks[2]
                    if typ != "IRQ_TYPE_LEVEL_HIGH":
                        fail(f"{w} {occ['node']}: type {typ} != LEVEL_HIGH")
                elif len(toks) == 3 and toks[0] in ("0", "1"):
                    kind = "SPI" if toks[0] == "0" else "PPI"
                    num = toks[1]
                    if toks[2] != "4":
                        fail(f"{w} {occ['node']}: numeric type {toks[2]} != 4")
                elif occ["node"] == "rtc" and toks == ["0x9", "0"]:  # label mt6685_rtc
                    continue  # 2-cell via &mt6685_mfd, rule 4
                elif (occ["node"], toks) in (("main-pmic@4", ["4", "0", "4"]),
                                             ("second-pmic@5", ["5", "0", "4"])):
                    continue  # 3-cell via &spmi, lane 11 rule 4
                else:
                    fail(f"{w} {occ['node']}: malformed/non-GIC "
                         f"specifier <{g}> under 3-cell GIC")
                    continue
                if not num.isdigit():
                    fail(f"{w} {occ['node']}: non-numeric IRQ {num}")
                    continue
                num = int(num)
                limit = 987 if kind == "SPI" else 15
                if num > limit:
                    fail(f"{w} {occ['node']}: {kind} {num} > {limit}")
                specs.append((kind, num, occ["node"], w))

    seen = {}
    for kind, num, node, w in specs:
        key = (kind, num)
        if key in seen:
            prev_node, prev_w = seen[key]
            if not (prev_node == node
                    and (kind, num, node) in MERGE_OK):
                fail(f"duplicate {kind} {num}: {prev_node} {prev_w} "
                     f"vs {node} {w}")
        else:
            seen[key] = (node, w)

    # --- EINT --------------------------------------------------------
    eint = [o for o in occurrences
            if any("mediatek,mt6983-eint" in v for v, _ in
                   o["props"].get("compatible", []))]
    if len(eint) != 1:
        fail(f"mt6983-eint nodes: {len(eint)}, want 1")
    else:
        e = eint[0]
        if ("SPI", 910, e["node"]) not in [(k, n, nd) for k, n, nd, _ in specs]:
            fail(f"EINT {e['where']}: want GIC_SPI 910")
        if "interrupt-controller" in e["props"]:
            fail("EINT must not be interrupt-controller (consumers use &pio)")
        if "#interrupt-cells" in e["props"]:
            fail("EINT must not carry #interrupt-cells")
        if e["props"].get("status", [("", "")])[0][0] != '"disabled"':
            fail(f"EINT {e['where']}: status != disabled")
        # Rule 9: sparse pin matrix, gap 131-234 must stay empty.
        def one(prop):
            vals = e["props"].get(prop, [])
            return vals[0][0] if len(vals) == 1 else None
        if one("mediatek,instance-num") != "<5>":
            fail(f"EINT {e['where']}: instance-num != <5>")
        if one("mediatek,total-pin-number") != "<256>":
            fail(f"EINT {e['where']}: total-pin-number != <256>")
        reg = one("reg") or ""
        if len(re.findall(r"<[^>]*>", reg)) != 5:
            fail(f"EINT {e['where']}: reg windows != 5")
        if re.findall(r'"([^"]+)"', one("reg-names") or "") != [
                "eint-e", "eint-s", "eint-w", "eint-n", "eint-c"]:
            fail(f"EINT {e['where']}: reg-names != eint-e/s/w/n/c")
        pins_val = one("mediatek,pins") or ""
        tuples = []
        for g in re.findall(r"<([^>]*)>", pins_val):
            toks = g.split()
            if len(toks) != 4 or not all(t.isdigit() for t in toks):
                fail(f"EINT {e['where']}: malformed mediatek,pins "
                     f"tuple <{g}> (want 4 numeric cells)")
            else:
                tuples.append(tuple(int(t) for t in toks))
        if not re.fullmatch(r"<[^>]*>(\s*,\s*<[^>]*>)*", pins_val):
            fail(f"EINT {e['where']}: malformed mediatek,pins value")
        ids = [t[0] for t in tuples]
        want_ids = list(range(0, 131)) + list(range(235, 256))
        if ids != want_ids:
            gap = [i for i in ids if 131 <= i <= 234]
            fail(f"EINT {e['where']}: mediatek,pins ids != "
                 f"0-130+235-255 (152 tuples, gap 131-234 empty); "
                 f"got {len(ids)} tuples, gap ids {gap}")
        if len({(t[1], t[2]) for t in tuples}) != len(tuples):
            fail(f"EINT {e['where']}: duplicate (instance, index) "
                 f"in mediatek,pins")
        for inst, count in enumerate((12, 46, 40, 33, 21)):
            idx = sorted(t[2] for t in tuples if t[1] == inst)
            if idx != list(range(count)):
                fail(f"EINT {e['where']}: instance {inst} indices "
                     f"!= contiguous 0..{count - 1}")
        for pin_id, inst, _idx, deb in tuples:
            if inst > 4 or deb not in (0, 1) or (deb == 1) != (pin_id <= 34):
                fail(f"EINT {e['where']}: pin {pin_id} instance/"
                     f"debounce {inst}/{deb} invalid (debounce "
                     f"only on ids 0-34)")
                break
    # Rule 10: vendor IRQ145 is in the EINT gap; keep it unrouted.
    wake = [o for o in occurrences if o["node"] == "pcie-eint"]
    if len(wake) != 1:
        fail(f"pcie-eint nodes: {len(wake)}, want 1 (IRQ145 gap guard)")
    else:
        wnode = wake[0]
        if wnode["props"].get("status", [("", "")])[0][0] != '"disabled"':
            fail(f"pcie-eint {wnode['where']}: IRQ145 in EINT gap "
                 f"131-234, status must stay disabled")
        for prop in ("interrupts", "interrupt-parent",
                     "interrupts-extended"):
            if prop in wnode["props"]:
                fail(f"pcie-eint {wnode['where']}: {prop} present "
                     f"but IRQ145 is in EINT gap 131-234 (no EINT "
                     f"entry); re-read vendor fragments first")
    if "&eint" in text:
        fail("&eint referenced: no consumer may route via EINT yet")
    if re.search(r"mediatek,eint\s*=", text):
        fail("mediatek,eint phandle present before EINT driver port")
    for node in ("pinctrl@10005000", "gpio@10005000"):
        occ = [o for o in occurrences if o["node"] == node]
        if len(occ) != 1 or occ[0]["props"].get(
                "status", [("", "")])[0][0] != '"disabled"':
            fail(f"{node}: want exactly one disabled node")

    # --- PCIe interrupt-map -----------------------------------------
    maps = list(re.finditer(r"interrupt-map\s*=\s*(.*?);", text, flags=re.S))
    if len(maps) != 2:
        fail(f"interrupt-map properties: {len(maps)}, want 2 (pcie0/1)")
    for idx, m in enumerate(maps):
        entries = re.findall(r"<0 0 0 (\d) &(pcie_intc\d) (\d)>", m.group(1))
        want = [(str(n), f"pcie_intc{idx}", str(n - 1)) for n in range(1, 5)]
        if entries != want:
            fail(f"{where(m.start())}: interrupt-map {entries} != {want}")

    # --- Orphans ------------------------------------------------------
    mediatek = board.parent
    orphans = {p.name for p in mediatek.glob("mt6899*.dtsi")} - reachable
    extra = orphans - ORPHAN_OK
    if extra:
        fail(f"orphan fragments not reachable from board DTS: {sorted(extra)}")
    if ORPHAN_OK & reachable:
        fail("mt6899-apu-iommu-power.dtsi included alongside "
             "mt6899-iommu-smi.dtsi: apu_iommu0/1 + SPI 302/307 "
             "would be defined twice; keep exactly one copy")

    spi = [s for s in specs if s[0] == "SPI"]
    ppi = [s for s in specs if s[0] == "PPI"]
    if fails:
        for f in fails:
            print(f"FAIL: {f}")
        return 1
    print(f"PASS interrupts: {len(specs)} GIC specifiers "
          f"(SPI {len(spi)} range {min(s[1] for s in spi)}.."
          f"{max(s[1] for s in spi)}, PPI {len(ppi)} range "
          f"{min(s[1] for s in ppi)}..{max(s[1] for s in ppi)}), "
          f"merge-duplicates 753/755 only, EINT SPI910 disabled, "
          f"pins 152 gap131-234 empty, IRQ145 unrouted, "
          f"parents/cells exact, no orphans")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
