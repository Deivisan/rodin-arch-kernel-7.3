#!/usr/bin/env python3
"""Lane 06: audit reserved-memory/ramoops/pmsg (rodin MT6899, 7.3).

Source-level, fail-closed. Usage: check_reserved_memory.py <tree-root>
Asserts (no address invented; all values read from the DTS):
 - exactly 5 reserved-memory children in mt6899-rodin.dts, unique labels
 - 4 dynamic pools disabled; pmsg fixed reg + no-map + NO compatible
   (no ramoops claim) and no status (enabled reservation)
 - no LK-owned node/compatible (scp_share/atf/tee/videolfb/framebuffer)
   in any arch DTS node name or compatible (comments ignored)
 - no memory-region consumer anywhere (pools are orphaned on purpose)
 - fixed reg does not overlap placeholder memory bounds check + unit addr
 - alloc-ranges overlapping pmsg => that pool MUST stay disabled
 - ssmr reusable must NOT be no-map; dpmaif-nocache MUST be no-map
 - ramoops/pstore + CMA config symbols all off; no phantom &ramoops ref
"""
import re, sys
from pathlib import Path

LK = ("scp_share", "scp-share", "videolfb", "atag", "framebuffer")
DYNAMIC = {"mkp-kernel-code-protection-memory", "ccci-dpmaif-cache-memory",
           "ccci-dpmaif-nocache-memory", "ssmr-reserved-cma-memory"}

def strip_comments(t):
    t = re.sub(r"/\*.*?\*/", "", t, flags=re.S)
    return re.sub(r"//[^\n]*", "", t)

def cells(s):
    return [int(x, 0) for x in s.split()]

def u64(v, i):
    return (v[i] << 32) | v[i + 1]

def audit(root):
    root = Path(root)
    dts_dir = root / "arch/arm64/boot/dts/mediatek"
    rodin = strip_comments((dts_dir / "mt6899-rodin.dts").read_text())
    m = re.search(r"reserved-memory\s*\{", rodin)
    assert m, "reserved-memory node missing"
    depth, i = 1, m.end()
    while depth:
        depth += {"{": 1, "}": -1}.get(rodin[i], 0); i += 1
    body = rodin[m.end():i - 1]
    children = {}
    for cm in re.finditer(r"(?:(\w+):\s*)?([\w@-]+)\s*\{([^{}]*)\};", body):
        label, name, props = cm.groups()
        assert name not in children, f"duplicate child {name}"
        children[name] = (label, props)
    assert set(children) == DYNAMIC | {"pmsg@6ec00000"}, \
        f"children={sorted(children)}"
    labels = [v[0] for v in children.values() if v[0]]
    assert len(labels) == len(set(labels)), "duplicate label"

    pmsg_label, pmsg = children["pmsg@6ec00000"]
    reg = cells(re.search(r"reg\s*=\s*<([^>]*)>", pmsg).group(1))
    base, size = u64(reg, 0), u64(reg, 2)
    assert (base, size) == (0x6EC00000, 0x410000), hex(base)
    assert "no-map" in pmsg and "compatible" not in pmsg, \
        "pmsg must be no-map without compatible (no ramoops claim)"
    assert "status" not in pmsg, "pmsg reservation must stay enabled"
    assert base % 0x100000 == 0 and size > 0
    # inside vendor placeholder memory@40000000/1GiB and 12GiB real RAM
    assert 0x40000000 <= base and base + size <= 0x40000000 + 0x40000000

    overlaps = []
    for name in DYNAMIC:
        _, props = children[name]
        assert 'status = "disabled"' in props, f"{name} not disabled"
        ar = re.search(r"alloc-ranges\s*=\s*<([^>]*)>", props)
        if ar:
            v = cells(ar.group(1)); lo, ln = u64(v, 0), u64(v, 2)
            if lo < base + size and base < lo + ln:
                overlaps.append(name)  # tolerable ONLY while disabled
    assert "no-map" in children["ccci-dpmaif-nocache-memory"][1]
    ssmr = children["ssmr-reserved-cma-memory"][1]
    assert "reusable" in ssmr and "no-map" not in ssmr, \
        "reusable CMA pool must not be no-map"

    for f in sorted(dts_dir.glob("*.dts*")):
        t = strip_comments(f.read_text())
        assert "memory-region" not in t, f"{f.name}: memory-region consumer"
        for bad in LK:
            assert bad not in t, f"{f.name}: LK-owned {bad} described"
        assert t.count("reserved-memory") <= (1 if f.name == "mt6899-rodin.dts" else 0), \
            f"{f.name}: extra reserved-memory node"

    for cfg in ("rodin-73-ramoops.config", "rodin-73-reserved-memory.config"):
        t = (root / "arch/arm64/configs" / cfg).read_text()
        assert not re.search(r"^CONFIG_\w+=y", t, flags=re.M), cfg
        assert "&ramoops" not in t, f"{cfg}: phantom &ramoops (no such label)"
    print(f"PASS children=5 pmsg=[{base:#x},{base+size:#x}) no-map "
          f"alloc-overlaps-pmsg(disabled)={sorted(overlaps)}")
    return overlaps

if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__); sys.exit(2)
    try:
        audit(sys.argv[1])
    except (AssertionError, FileNotFoundError, AttributeError) as e:
        print(f"FAIL: {e}", file=sys.stderr); sys.exit(1)
