#!/usr/bin/env python3
"""Lane 06: audit reserved-memory/ramoops/pmsg (rodin MT6899, 7.3).

Source-level, fail-closed. Usage: check-rodin-reserved-memory.py <tree-root>
NAO-FLASHABLE, HW=0: offline only, authorises no flash/reboot/UFS write.
Asserts (vendor values pinned; everything else read from the DTS):
 - exactly 5 reserved-memory children, 5 unique labels
   (4 pools + pmsg_mem), vendor
   compatible/size/alignment/alloc-ranges pinned per dynamic pool
 - 4 dynamic pools: exactly one status="disabled", no reg (a reg
   would turn a disabled dynamic pool into a fixed carve-out),
   size>0, alignment power-of-two dividing size, alloc-range
   aligned, >= size, no 64-bit overflow
 - boolean props pinned exact per child (mkp/cache: none,
   nocache/pmsg: no-map only, ssmr: reusable only): no-map and
   reusable are mutually exclusive in the reserved-memory
   binding, and a valued no-map = <1> is not a DT boolean
 - pmsg fixed reg + no-map, NO compatible/status/ramoops props
   (record/console/pmsg/ftrace-size, ecc-info, max-reason): no
   ramoops layout claim; inside placeholder memory, 1 MiB aligned
 - overlap: every alloc-range/fixed-reg pair that overlaps (incl.
   pool-vs-pool and pool-vs-pmsg) is tolerable ONLY with every
   dynamic side disabled; overlaps are reported, never silent
 - flip guard: no &label reference to any pool anywhere in any
   .dts* (board override status="okay", memory-region consumer,
   /delete-node/ all start with &label), no duplicate property
   inside a child (status="disabled" + status="okay" last-wins)
 - include guard: every #include/#import//include/ in a scanned
   file must name a plain same-dir .dts/.dtsi basename (hence
   scanned above) or a <dt-bindings/...> header; a quoted .h,
   a subdir/../ path, a non-dt-bindings angle include or a macro
   include pulls unscanned text into the DTB (cpp resolves it
   relative to the .dts), so &pool { status="okay" } in an
   included rodin-flip.h passed every guard above unseen
 - LK guard: no LK-owned node name or compatible anywhere
   (scp_share/videolfb/atag/framebuffer/ramoops/pstore/mtdoops/
   bootmonitor/trusty/optee/mitee, atf/tee as a whole component);
   property names are not scanned (access-rcx-in-atf is legit)
 - exactly one chosen bootargs in every .dts* combined (a
   second chosen/bootargs, in this file or an included .dtsi,
   merges last-wins over the first), string-valued only, and
   it carries no ramoops/memmap=/reserve=/pstore/cma=
   (cma= arms a global CMA area the moment CONFIG_CMA returns)
 - exact property-name allowlist per child: a valued unknown
   prop (linux,cma-default = <1> on ssmr) escaped the boolean
   set and every pinned field; scanned per ;-statement, not per
   line, so `reusable; linux,cma-default = <1>;` on one line,
   a dotted/#-prefixed name, and /delete-node//delete-property/
   directives inside reserved-memory (removing a pinned child
   or its no-map unseen) all fail closed (lote 0310)
 - ramoops/CMA config fragments: no symbol =y or =m; rodin
   defconfig/seed-off keep PSTORE*/CMA/DMA_CMA off; no &ramoops;
   CMA family (CMA*/DMA_CMA*/DMABUF_HEAPS_CMA) carries NO
   assignment at all in fragments/full configs -- numeric
   CMA_SIZE_MBYTES/CMA_AREAS and CMA_DEBUGFS=y are not =y/=m
   on CMA itself and escaped both checkers
"""
import re, sys
from pathlib import Path

# name -> (compatible, size, alignment|None, alloc-range|None)
VENDOR = {
    "mkp-kernel-code-protection-memory":
        ("mkp-kernel-protection", 0x10000, None, (0x40000000, 0x10000)),
    "ccci-dpmaif-cache-memory":
        ("mediatek,dpmaif-resv-cache-mem", 0x190000, 0x10000,
         (0x40000000, 0xF0000000)),
    "ccci-dpmaif-nocache-memory":
        ("mediatek,dpmaif-resv-nocache-mem", 0x50000, 0x10000,
         (0x40000000, 0xF0000000)),
    "ssmr-reserved-cma-memory":
        ("shared-dma-pool", 0x10000000, 0x1000000, None),
}
# Exact boolean-property set per child (vendor shape). Substring
# checks covered only nocache/ssmr/pmsg: mkp/cache could gain
# no-map/reusable (or both, mutually exclusive) unseen, and
# nocache could gain reusable on top of its no-map.
BOOLS = {
    "mkp-kernel-code-protection-memory": set(),
    "ccci-dpmaif-cache-memory": set(),
    "ccci-dpmaif-nocache-memory": {"no-map"},
    "ssmr-reserved-cma-memory": {"reusable"},
    "pmsg@6ec00000": {"no-map"},
}
LK_SUB = ("scp_share", "scp-share", "videolfb", "atag", "framebuffer",
          "ramoops", "pstore", "mtdoops", "bootmonitor", "trusty",
          "optee", "mitee")
LK_COMP = {"atf", "tee"}  # whole component of node name / compatible
RAMOOPS_PROPS = ("record-size", "console-size", "pmsg-size",
                 "ftrace-size", "ecc-info", "max-reason")
CFG_OFF = ("PSTORE", "PSTORE_CONSOLE", "PSTORE_FTRACE",
           "PSTORE_PMSG", "PSTORE_RAM",
           "CMA", "DMA_CMA")
# Exact property names per child (vendor shape, lane vigia-1833).
PROPS = {
    "mkp-kernel-code-protection-memory":
        {"compatible", "size", "alloc-ranges", "status"},
    "ccci-dpmaif-cache-memory":
        {"compatible", "size", "alignment", "alloc-ranges", "status"},
    "ccci-dpmaif-nocache-memory":
        {"compatible", "no-map", "size", "alignment",
         "alloc-ranges", "status"},
    "ssmr-reserved-cma-memory":
        {"compatible", "reusable", "size", "alignment", "status"},
    "pmsg@6ec00000": {"reg", "no-map"},
}
CMA_ASSIGN = re.compile(
    r"^CONFIG_(?:(?:DMA_)?CMA\w*|DMABUF_HEAPS_CMA)=", re.M)


def strip_comments(t):
    t = re.sub(r"/\*.*?\*/", "", t, flags=re.S)
    return re.sub(r"//[^\n]*", "", t)


def cells(s):
    return [int(x, 0) for x in s.split()]


def u64(v, i):
    return (v[i] << 32) | v[i + 1]


def prop_cells(props, name):
    m = re.search(rf"(?<![\w-]){name}\s*=\s*<([^>]*)>", props)
    return cells(m.group(1)) if m else None


def overlap(a, b):
    return a[0] < b[0] + b[1] and b[0] < a[0] + a[1]


def audit(root):
    root = Path(root)
    dts_dir = root / "arch/arm64/boot/dts/mediatek"
    files = {f.name: strip_comments(f.read_text())
             for f in sorted(dts_dir.glob("*.dts*"))}
    # Include guard (lote 0230): o glob *.dts* nao varre .h nem
    # subdir, mas o cpp do build DTS resolve #include "x.h"
    # relativo ao .dts -- flip em header incluido passava unseen.
    # So basename .dts/.dtsi do mesmo dir (varrido) ou header
    # <dt-bindings/...> (defines); resto e fail-closed.
    for fname, t in files.items():
        for im in re.finditer(
                r"(?m)^[ \t]*(?:#[ \t]*(?:include|import)\b"
                r"|/include/)[ \t]*(\S.*?)[ \t]*$", t):
            inc = im.group(1)
            q = re.fullmatch(r'"([\w.-]+\.dtsi?)"', inc)
            a = re.fullmatch(r"<(dt-bindings/[\w./-]+\.h)>", inc)
            assert q or a, \
                f"{fname}: unscanned include {inc!r} (quoted .h, " \
                "subdir/../ path, non-dt-bindings angle or macro " \
                "include pulls text no guard here scans; " \
                "&pool status=okay in it flips unseen)"
    rodin = files["mt6899-rodin.dts"]
    m = re.search(r"reserved-memory\s*\{", rodin)
    assert m, "reserved-memory node missing"
    depth, i = 1, m.end()
    while depth:
        depth += {"{": 1, "}": -1}.get(rodin[i], 0)
        i += 1
    body = rodin[m.end():i - 1]
    assert "#address-cells = <2>" in body and "#size-cells = <2>" in body
    # No slash directive inside reserved-memory: /delete-node/
    # pmsg@6ec00000; and /delete-property/ no-map; remove a
    # pinned child/property after every pin below has read it,
    # and /omit-if-no-ref/ omits a child no consumer references
    # (none may, per the flip guard).  Strings stripped first;
    # no legitimate body text carries a slash (lote 0310).
    assert "/" not in re.sub(r'"(?:[^"\\]|\\.)*"', "", body), \
        "reserved-memory: /delete-node/, /delete-property/ or " \
        "/omit-if-no-ref/ directive removes/omits a pinned " \
        "child or property unseen"
    children = {}
    for cm in re.finditer(r"(?:(\w+):\s*)?([\w@-]+)\s*\{([^{}]*)\};", body):
        label, name, props = cm.groups()
        assert name not in children, f"duplicate child {name}"
        children[name] = (label, props)
    assert set(children) == set(VENDOR) | {"pmsg@6ec00000"}, \
        f"children={sorted(children)}"
    # 5 labels: 4 pools + pmsg_mem (lane1753). O checker esperava
    # so os 4 pools e reprovava a arvore real ("pool labels") --
    # era o FAIL que mantinha o par orfao. Flip guard abaixo cobre
    # os 5: &pmsg_mem tambem e referencia proibida hoje.
    labels = [v[0] for v in children.values() if v[0]]
    assert len(labels) == len(set(labels)) == 5, "pool labels"
    assert children["pmsg@6ec00000"][0] == "pmsg_mem", "pmsg label"
    for name, (_, props) in children.items():
        # Properties are ;-terminated statements, not lines:
        # the old line-anchored scan missed every prop after a
        # ';' on the same line (`reusable; linux,cma-default
        # = <1>;`, `status = "disabled"; no-map;`) and any
        # dotted/#-prefixed name.  Strip strings so a ';' in a
        # value cannot forge a boundary, then scan each
        # statement start (start of props or after ';'; the
        # (?<=;) lookbehind keeps the ';' closing a boolean
        # from swallowing the next statement's boundary).
        bare = re.sub(r'"(?:[^"\\]|\\.)*"', '""', props)
        stmts = re.findall(r"(?:^|(?<=;))\s*([\w,.+?#-]+)\s*(=|;)", bare)
        names = [n for n, _ in stmts]
        assert len(names) == len(set(names)), \
            f"{name}: duplicate property {names} (last-wins flip)"
        assert set(names) == PROPS[name], \
            f"{name}: properties {sorted(names)} != vendor shape " \
            f"{sorted(PROPS[name])} (unknown valued prop, e.g. " \
            f"linux,cma-default, arms an unmeasured consumer)"
        bools = {n for n, sep in stmts if sep == ";"}
        assert bools == BOOLS[name], \
            f"{name}: boolean props {sorted(bools)} != " \
            f"{sorted(BOOLS[name])} (no-map/reusable shape)"
        assert not re.search(r"(?<![\w-])(?:no-map|reusable)\s*=",
                             props), \
            f"{name}: no-map/reusable with a value is not a boolean"

    # pmsg: the one fixed vendor reservation, no ramoops claim.
    _, pmsg = children["pmsg@6ec00000"]
    reg = prop_cells(pmsg, "reg")
    assert reg and len(reg) == 4, "pmsg reg cells"
    base, size = u64(reg, 0), u64(reg, 2)
    assert (base, size) == (0x6EC00000, 0x410000), hex(base)
    for bad in ("compatible", "status", "size", "alloc-ranges",
                "reusable") + RAMOOPS_PROPS:
        assert not re.search(rf"(?<![\w-]){bad}(?![\w-])", pmsg), \
            f"pmsg carries {bad} (ramoops/flip claim unmeasured)"
    assert base % 0x100000 == 0 and size > 0
    assert base + size < 1 << 64, "pmsg reg overflow"
    assert 0x40000000 <= base and base + size <= 0x40000000 + 0x40000000, \
        "pmsg outside placeholder memory@40000000/1GiB"

    # Dynamic pools: pinned vendor shape, disabled, arithmetic sane.
    ranges = {}
    for name, (compat, want_size, want_align, want_alloc) in VENDOR.items():
        _, props = children[name]
        assert props.count('status = "disabled"') == 1 and \
            props.count("status") == 1, f"{name} not exactly disabled"
        assert not re.search(r"(?<![\w-])reg\s*=", props), \
            f"{name}: reg turns dynamic pool into fixed carve-out"
        got = re.search(r'compatible\s*=\s*"([^"]*)"', props)
        assert got and got.group(1) == compat, f"{name} compatible"
        v = prop_cells(props, "size")
        assert v and len(v) == 2 and u64(v, 0) == want_size, f"{name} size"
        v = prop_cells(props, "alignment")
        align = u64(v, 0) if v else None
        assert align == want_align, f"{name} alignment={align}"
        if align:
            assert align & (align - 1) == 0, f"{name} alignment not pow2"
            assert want_size % align == 0, f"{name} size % alignment"
        v = prop_cells(props, "alloc-ranges")
        alloc = (u64(v, 0), u64(v, 2)) if v else None
        assert alloc == want_alloc, f"{name} alloc-ranges={alloc}"
        if alloc:
            lo, ln = alloc
            assert ln >= want_size, f"{name} alloc-range smaller than size"
            assert lo + ln < 1 << 64, f"{name} alloc-range overflow"
            if align:
                assert lo % align == 0, f"{name} alloc-range unaligned"
            ranges[name] = alloc

    # Overlap: reported, and every dynamic side is disabled above.
    overlaps = sorted(n for n, r in ranges.items()
                      if overlap(r, (base, size)))
    pair = sorted(f"{a}~{b}" for i, a in enumerate(sorted(ranges))
                  for b in sorted(ranges)[i + 1:]
                  if overlap(ranges[a], ranges[b]))

    # Flip + LK guards over every DTS file, comments stripped.
    for fname, t in files.items():
        assert "memory-region" not in t, f"{fname}: memory-region consumer"
        for lab in labels:
            assert f"&{lab}" not in t, \
                f"{fname}: &{lab} reference (flip/consumer/delete)"
        assert t.count("reserved-memory") <= \
            (1 if fname == "mt6899-rodin.dts" else 0), \
            f"{fname}: extra reserved-memory node"
        idents = re.findall(r"(?:\w+:\s*)?([\w@-]+)\s*\{", t) + \
            [s for grp in re.findall(r'compatible\s*=\s*([^;]*);', t)
             for s in re.findall(r'"([^"]*)"', grp)]
        for ident in idents:
            low = ident.lower()
            for bad in LK_SUB:
                assert bad not in low, \
                    f"{fname}: LK-owned {bad} in {ident!r}"
            assert not (set(re.split(r"[^a-z0-9]+", low)) & LK_COMP), \
                f"{fname}: LK-owned atf/tee in {ident!r}"

    # Every bootargs in every .dts*, not just the first in the
    # board file: DTS merges a second chosen/bootargs (same file
    # or included .dtsi) last-wins, so re.search on rodin alone
    # let a contraband second bootargs pass unseen (vigia-1853
    # lane1).  Exactly one assignment total, in the board file,
    # string-valued only (a bare bootargs; or a cell/bytestring
    # value is not the pinned shape); adjacent/comma strings are
    # joined before scanning so a split "ram" "oops" cannot hide.
    boots = []
    for fname, t in files.items():
        for bm in re.finditer(r"(?<![\w-])bootargs\s*(=|;)([^;]*);", t):
            assert bm.group(1) == "=", \
                f"{fname}: bare bootargs; (not string-valued)"
            rhs = bm.group(2)
            parts = re.findall(r'"((?:[^"\\]|\\.)*)"', rhs)
            assert parts and not re.sub(
                r'"(?:[^"\\]|\\.)*"', "", rhs).strip(" \t\r\n,"), \
                f"{fname}: bootargs not plain strings: {rhs.strip()!r}"
            boots.append((fname, "".join(parts)))
    assert len(boots) == 1 and boots[0][0] == "mt6899-rodin.dts", \
        f"bootargs assignments={[(f, v) for f, v in boots]} " \
        "(want exactly one, in mt6899-rodin.dts; second chosen " \
        "merges last-wins)"
    bootval = boots[0][1].replace("\\", "").lower()
    for bad in ("ramoops", "memmap=", "reserve=", "pstore", "cma="):
        assert bad not in bootval, f"bootargs carries {bad}"

    for cfg in ("rodin-73-ramoops.config",
                "rodin-73-reserved-memory.config"):
        p = root / "arch/arm64/configs" / cfg
        # Fail-closed: fragmento ausente/vazio nao prova nada --
        # vazio passava (nenhum =y, nenhum &ramoops) em silencio.
        assert p.is_file(), f"{cfg} ausente (fail-closed, nao skip)"
        t = p.read_text()
        assert t.strip(), f"{cfg} vazio/truncado (fail-closed)"
        assert not re.search(r"^CONFIG_\w+=[ym]\b", t, flags=re.M), cfg
        assert not CMA_ASSIGN.search(t), \
            f"{cfg}: CMA family assignment (numeric CMA_* escapes " \
            f"the =y/=m ban; only the exact off pin is allowed)"
        assert "&ramoops" not in t, f"{cfg}: phantom &ramoops"
    for cfg in ("rodin_defconfig", "seed-off.config"):
        p = root / "arch/arm64/configs" / cfg
        # Fail-closed: defconfig/seed sao superficies pinadas;
        # ausente pulava o pin PSTORE/CMA inteiro (continue).
        assert p.is_file(), f"{cfg} ausente (fail-closed, nao skip)"
        t = p.read_text()
        assert t.strip(), f"{cfg} vazio/truncado (fail-closed)"
        assert not CMA_ASSIGN.search(t), \
            f"{cfg}: CMA family assignment (CMA_DEBUGFS=y / " \
            f"numeric CMA_AREAS escape CFG_OFF; exact off pin only)"
        for sym in CFG_OFF:
            assert not re.search(rf"^CONFIG_{sym}=[ym]\b", t, flags=re.M), \
                f"{cfg}: CONFIG_{sym} on (consumer for disabled pool)"
            # Ausente != off explicito: pai PSTORE ausente escapava
            # do family PSTORE_ e divergia do fragmento em silencio.
            if sym.startswith("PSTORE"):
                assert re.search(rf"^# CONFIG_{sym} is not set$", t,
                                 flags=re.M), \
                    f"{cfg}: CONFIG_{sym} absent, want explicit off"
    print(f"PASS children=5 pmsg=[{base:#x},{base+size:#x}) no-map "
          f"alloc-overlaps-pmsg(disabled)={overlaps} "
          f"alloc-overlaps-pool(disabled)={pair} flip/LK=none")
    return overlaps


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    try:
        audit(sys.argv[1])
    except (AssertionError, FileNotFoundError, AttributeError,
            KeyError, IndexError) as e:
        print(f"FAIL: {e}", file=sys.stderr)
        sys.exit(1)
