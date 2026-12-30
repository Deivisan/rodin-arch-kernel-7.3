#!/usr/bin/env python3
"""Fail-closed cross gate: MT6899 IOCFG x EINT sparse partition.

NAO-FLASHABLE / HW=0.  The two vendor domains do NOT share a pin
space, and each existing checker only sees its own side:

  pins   0-130  IOCFG window + EINT tuple        (131 pins)
  pins 131-234  IOCFG window only, NO EINT       (104 pins)
  pins 235-255  EINT tuple only, NO IOCFG/pinmux  ( 21 pins)

IOCFG is dense over 0..234 (235 pins, windows 1..15); EINT is
sparse over 0..255 (152 tuples, gap 131-234).  Inventing the
missing half of either domain -- an EINT tuple for a gap pin, an
IOCFG entry or pinmux group for 235-255, a bias/drive value with
no vendor record, or flipping any of &pio / eint / gpio to
"okay" -- must fail here even if each single-domain checker
would still pass its own file.  Nothing is authorised: every
node stays disabled and no pinmux group gains a consumer.

Extension noite-0312 lane03: the scalar/window fields around the
sparse tables had no cross gate at all -- an IOCFG base address,
an EINT instance base, a debounce step, a register offset or the
sysirq number could drift in one file and every checker still
passed (the C validator only checks monotonic debounce and
per-instance pin counts).  This gate now also pins, cross-file:

  * mt6899_pinctrl_bases[16] (name, addr) == mt6899.dtsi pio
    reg windows (addr, 0x1000) + reg-names, in order, with
    NPINS/NBASES/gpio-ranges agreeing and pio disabled;
  * mt6899_eint_instances[5] (name, base, pins, max_index) ==
    gpio-eint reg windows + reg-names, pins/max_index derived
    from the sparse tuples themselves;
  * no IOCFG window collides with an EINT instance window;
  * EINT #defines (total/instances/enabled/gap/debounce-pins/
    max-index/sysirq/touch-id/bitmap-words) == DTS + tuples,
    interrupts == <0 SYSIRQ 4> verbatim;
  * debounce_time[] == vendor steps exactly (not just sorted);
  * MT6899_EINT_REG_* offsets == vendor map exactly, unique,
    0x40-aligned and inside the 0x1000 instance window.

Extension noite-0442 lane02: the tables above are parsed
textually, so the compiled data could differ from the parsed
data and every checker still passed -- MT6899_EINT_PIN swapping
.instance/.index, struct mt6899_eint_instance swapping
pins/max_index, or the vendor IOCFG table parked under #if 0
with a count-preserving window swap compiled instead (all
rc=0 before).  The three headers are now also checked as the
compiler sees them, like check-mt6899-pin-fields.py already
does for the field ranges: only allowlisted preprocessor
directives (no #if/#undef can hide or redefine a table), the
EINT_PIN macro expansion and the three struct layouts pinned
exactly, and each table defined exactly once with its exact
array-size specifier.

Extension noite-0512 lane03: this gate never read the EINT C
file, and the only may_unmask check elsewhere is the substring
"return -EPERM;" anywhere in it, so may_unmask returning 0
for every pin except touch GPIO9 (keeping that token) --
unmasking 151 present pins -- passed every host gate, as did
narrowing the lookup gap faixa or shifting the bitmap rank.
The six sparse lookup/slot/unmask bodies are now pinned exact
(comment-free, whitespace-normalised): total/gap bounds,
bitmap word/bit, rank mask, slot bound and the -EPERM gate.

Extension reposicao-1512 lane02: validate() itself was not
pinned, so deleting its duplicate id/(instance,index) checks,
its faixa/gap/sorted/bitmap/debounce/per-instance checks, or
returning 0 early passed this gate, as did an init wrapper
ignoring ret or losing the late_initcall (the table gates
above cannot see a weakened runtime validator).  The
validate()+init bodies are now pinned exact too and the
initcall is required verbatim.

Extension lote-0453: the pinmux gate read only pinfunc token
NAMES, so retargeting a used token's value
(PINMUX_GPIO207__FUNC_UTXD0 -> MTK_PIN_NO(240)) muxed an
EINT-only pin while the name still claimed GPIO207; and the
disabled census never scanned mt6899.dtsi for a label/path
override (&pio { status = "okay"; }; appended there) nor any
of the three DTS files for /delete-property/ status; (no
status == enabled).  Pinfunc defines are now pinned by value
(unique, name pin == MTK_PIN_NO pin as text -- no octal --
func 0..7, no #if/#undef), delete-* is banned in the three
DTS files, and &pio/&eint/&gpio or unit-address path
overrides are banned in mt6899.dtsi.
"""
import argparse
import collections
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
IOCFG_H = "drivers/pinctrl/mediatek/pinctrl-mt6899-iocfg.h"
PINCTRL_H = "drivers/pinctrl/mediatek/pinctrl-mt6899.h"
EINT_H = "drivers/pinctrl/mediatek/mtk-eint-mt6899.h"
GPIO_EINT_DTSI = "arch/arm64/boot/dts/mediatek/mt6899-gpio-eint.dtsi"
PINMUX_DTSI = "arch/arm64/boot/dts/mediatek/mt6899-pinmux.dtsi"
EINT_C = "drivers/pinctrl/mediatek/mtk-eint-mt6899.c"
DTSI = "arch/arm64/boot/dts/mediatek/mt6899.dtsi"
PINFUNC_H = "include/dt-bindings/pinctrl/mt6899-pinfunc.h"

IOCFG_PINS = range(0, 235)                    # dense 0..234
EINT_IDS = list(range(0, 131)) + list(range(235, 256))
GAP = range(131, 235)                         # IOCFG-only
EINT_ONLY = range(235, 256)                   # EINT-only
COUNTS = [0, 8, 20, 10, 16, 10, 20, 9, 26, 18, 17, 6, 18, 11, 24, 22]
# Properties with no vendor record in this tree: describing any
# of them is inventing electrical/IRQ behaviour, not porting it.
FORBIDDEN_PINMUX = ("bias-", "drive-strength", "slew-rate",
                    "pinctrl-0", "pinctrl-names", "interrupt-parent",
                    "interrupts", "gpio-hog", "output-high",
                    "output-low")
# Wiring that would route IRQ/GPIO through the sparse domains
# before a driver proves it: forbidden in BOTH dtsi files.
# (gpio-eint keeps its vendor GIC `interrupts` record on the
# disabled eint node; that alone routes nothing.)
FORBIDDEN_WIRING = ("mediatek,eint", "gpio-controller",
                    "#gpio-cells", "interrupt-controller",
                    "#interrupt-cells", "interrupts-extended")
# Vendor EINT register offsets (mtk-eint-mt6899.h header cites
# mtk_generic_eint_regs + raw_stat); exact map, not just sorted.
EINT_REG_OFFSETS = {
    "STAT": 0x000, "ACK": 0x040, "MASK": 0x080,
    "MASK_SET": 0x0c0, "MASK_CLR": 0x100, "SENS": 0x140,
    "SENS_SET": 0x180, "SENS_CLR": 0x1c0, "SOFT": 0x200,
    "SOFT_SET": 0x240, "SOFT_CLR": 0x280, "POL": 0x300,
    "POL_SET": 0x340, "POL_CLR": 0x380, "DOM_EN": 0x400,
    "DBNC_CTRL": 0x500, "DBNC_SET": 0x600, "DBNC_CLR": 0x700,
    "RAW_STAT": 0xa00,
}
# Vendor debounce steps in us, 0-terminated (header: table
# upstream exports as debounce_time_mt6878).
EINT_DEBOUNCE_TIME = [156, 313, 625, 1250, 20000, 40000, 80000,
                      160000, 320000, 640000, 0]
WINDOW_SIZE = 0x1000


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def table(text, name):
    m = re.search(name + r"\[[^\]]*\] = \{(.*?)\};", text, re.S)
    if not m:
        raise ValueError(f"{name} table not found")
    return [int(v) for v in re.findall(r"\d+", strip_comments(m.group(1)))]


def defines(text):
    return {k: int(v, 0) for k, v in re.findall(
        r"#define\s+(MT6899_\w+)\s+(0x[0-9a-fA-F]+|\d+)\s*$",
        strip_comments(text), re.M)}


def node_slice(text, anchor, end_anchor):
    """Text from anchor to end_anchor (exclusive), or None."""
    i = text.find(anchor)
    if i < 0:
        return None
    j = text.find(end_anchor, i)
    return text[i:j] if j > i else None


def reg_windows(node):
    """[(addr, size)] from a DTS reg = <0 addr 0 size>, ...;"""
    m = re.search(r"\breg\s*=\s*(.*?);", node, re.S)
    if not m:
        return None
    cells = re.findall(r"<([^>]*)>", m.group(1))
    out = []
    for c in cells:
        v = [int(x, 0) for x in c.split()]
        if len(v) != 4 or v[0] or v[2]:
            return None
        out.append((v[1], v[3]))
    return out


def reg_names(node):
    m = re.search(r"\breg-names\s*=\s*(.*?);", node, re.S)
    return re.findall(r'"([^"]+)"', m.group(1)) if m else None


def normalize(text):
    return " ".join(text.replace("\\\n", " ").split())


# Header shape as the compiler sees it: (guard, includes,
# {struct: exact normalized body}, {table: exact size spec}).
HEADER_SHAPES = {
    IOCFG_H: ("__PINCTRL_MT6899_IOCFG_H", ('"pinctrl-mt6899.h"',), {},
              {"mt6899_pin_iocfg_base": "MT6899_NPINS",
               "mt6899_iocfg_pin_count": "MT6899_NBASES"}),
    PINCTRL_H: ("__PINCTRL_MT6899_H", (), {
        "mt6899_pinctrl_base":
            "struct mt6899_pinctrl_base { const char *name; "
            "unsigned int addr; };"},
        {"mt6899_pinctrl_bases": "MT6899_NBASES"}),
    EINT_H: ("__MTK_EINT_MT6899_H", ("<linux/types.h>",), {
        "mt6899_eint_instance":
            "struct mt6899_eint_instance { const char *name; "
            "u32 base; u16 pins; u8 max_index; };",
        "mt6899_eint_pin":
            "struct mt6899_eint_pin { u16 id; u8 instance; "
            "u8 index; bool debounce; };"},
        {"mt6899_eint_instances": "", "mt6899_eint_pins": "",
         "mt6899_eint_debounce_time": "",
         "mt6899_eint_id_bitmap": "MT6899_EINT_BITMAP_WORDS"}),
}
EINT_PIN_MACRO = (
    "#define MT6899_EINT_PIN(_id, _inst, _idx, _deb) "
    "{ .id = (_id), .instance = (_inst), .index = (_idx), "
    ".debounce = (_deb) }")


def check_header_shape(rel, text):
    """Pin directives/macro/structs/single table definitions."""
    guard, includes, structs, tables = HEADER_SHAPES[rel]
    code = strip_comments(text)
    seen = [n for n in re.findall(r"^\s*#define\s+(\w+)", code, re.M)]
    dup = [n for n, c in collections.Counter(seen).items() if c > 1]
    if dup:
        return f"{rel}: macro redefined: {sorted(dup)}"
    for line in code.splitlines():
        stripped = line.strip()
        if not stripped.startswith("#"):
            continue
        norm = normalize(stripped)
        if norm in (f"#ifndef {guard}", f"#define {guard}",
                    "#endif") or \
                any(norm == f"#include {inc}" for inc in includes) or \
                re.fullmatch(r"#define MT6899_\w+(\([^)]*\))?( .*)?",
                             norm):
            continue
        return f"{rel}: directive not allowed: {stripped}"
    if rel == EINT_H:
        m = re.search(r"#define MT6899_EINT_PIN\(.*?\}\s*$", code,
                      re.S | re.M)
        if not m or normalize(m.group(0)) != EINT_PIN_MACRO:
            return f"{rel}: MT6899_EINT_PIN macro drifted"
    for name, want in structs.items():
        m = re.search(rf"struct {name} \{{.*?\}};", code, re.S)
        if not m or normalize(m.group(0)) != want:
            return f"{rel}: struct {name} drifted"
    for name, spec in tables.items():
        found = re.findall(rf"\b{name}\s*\[([^\]]*)\]\s*=\s*\{{",
                           code)
        if found != [spec]:
            return (f"{rel}: {name} defined {len(found)}x with "
                    f"size {found}, want exactly [{spec}]")
    return None


def check_windows(label, entries, node):
    """Header (name, addr) list == DTS reg/reg-names, in order."""
    if node is None:
        return f"{label}: DTS node not found"
    wins, names = reg_windows(node), reg_names(node)
    if wins is None or names is None:
        return f"{label}: DTS reg/reg-names not parseable"
    if [n for n, _ in entries] != names:
        return f"{label}: header names {[n for n, _ in entries]} " \
               f"!= DTS reg-names {names}"
    if wins != [(addr, WINDOW_SIZE) for _, addr in entries]:
        return f"{label}: header bases != DTS reg windows {wins}"
    addrs = [a for _, a in entries]
    if len(set(addrs)) != len(addrs) or \
            any(a % WINDOW_SIZE for a in addrs):
        return f"{label}: window bases not unique/0x1000-aligned"
    return None


# Exact sparse C bodies (normalised): the faixas a table-only
# gate cannot see.  Any drift needs the same proof as a flip.
EINT_C_BODIES = {
    "mtk_eint_mt6899_lookup(u16":
        "{ unsigned int i; if (id >= MT6899_EINT_TOTAL_PINS) "
        "return NULL; if (id >= MT6899_EINT_GAP_FIRST && "
        "id <= MT6899_EINT_GAP_LAST) return NULL; "
        "for (i = 0; i < ARRAY_SIZE(mt6899_eint_pins); i++) "
        "if (mt6899_eint_pins[i].id == id) "
        "return &mt6899_eint_pins[i]; return NULL; }",
    "mtk_eint_mt6899_id_present":
        "{ if (id >= MT6899_EINT_TOTAL_PINS) return false; "
        "return !!(mt6899_eint_id_bitmap[id / 64] & "
        "(1ULL << (id % 64))); }",
    "mtk_eint_mt6899_id_to_slot":
        "{ unsigned int word, slot = 0; "
        "if (!mtk_eint_mt6899_id_present(id)) return -ENODEV; "
        "for (word = 0; word < id / 64; word++) "
        "slot += hweight64(mt6899_eint_id_bitmap[word]); "
        "slot += hweight64(mt6899_eint_id_bitmap[id / 64] & "
        "((1ULL << (id % 64)) - 1)); return slot; }",
    "mtk_eint_mt6899_slot_to_id":
        "{ if (slot >= MT6899_EINT_ENABLED_PINS) "
        "return -ENODEV; return mt6899_eint_pins[slot].id; }",
    "mtk_eint_mt6899_lookup_by_slot":
        "{ if (slot >= MT6899_EINT_ENABLED_PINS) return NULL; "
        "return &mt6899_eint_pins[slot]; }",
    "mtk_eint_mt6899_may_unmask":
        "{ if (!mtk_eint_mt6899_id_present(id)) "
        "return -ENODEV; return -EPERM; }",
    "mtk_eint_mt6899_validate(void)":
        "{ unsigned int i, j, debounce = 0; u16 "
        "per_instance[MT6899_EINT_INSTANCES] = { }; if "
        "(ARRAY_SIZE(mt6899_eint_instances) != MT6899_EINT_INSTANCES) return "
        "-EINVAL; if (ARRAY_SIZE(mt6899_eint_pins) != "
        "MT6899_EINT_ENABLED_PINS) return -EINVAL; for (i = 0; i < "
        "ARRAY_SIZE(mt6899_eint_pins); i++) { const struct mt6899_eint_pin "
        "*pin = &mt6899_eint_pins[i]; if (pin->id >= MT6899_EINT_TOTAL_PINS) "
        "return -EINVAL; if (pin->id >= MT6899_EINT_GAP_FIRST && pin->id <= "
        "MT6899_EINT_GAP_LAST) return -EINVAL; if (pin->instance >= "
        "MT6899_EINT_INSTANCES) return -EINVAL; if (pin->index > "
        "mt6899_eint_instances[pin->instance].max_index) return -EINVAL; if "
        "(pin->debounce && pin->id >= MT6899_EINT_DEBOUNCE_PINS) return "
        "-EINVAL; if (pin->debounce) debounce++; "
        "per_instance[pin->instance]++; for (j = i + 1; j < "
        "ARRAY_SIZE(mt6899_eint_pins); j++) { const struct mt6899_eint_pin "
        "*other = &mt6899_eint_pins[j]; if (other->id == pin->id) return "
        "-EINVAL; if (other->instance == pin->instance && other->index == "
        "pin->index) return -EINVAL; } } if (debounce != "
        "MT6899_EINT_DEBOUNCE_PINS) return -EINVAL; for (i = 0; i < "
        "MT6899_EINT_INSTANCES; i++) { if (per_instance[i] != "
        "mt6899_eint_instances[i].pins) return -EINVAL; if "
        "(mt6899_eint_instances[i].max_index + 1 != "
        "mt6899_eint_instances[i].pins) return -EINVAL; } for (i = 1; i < "
        "ARRAY_SIZE(mt6899_eint_pins); i++) if (mt6899_eint_pins[i].id <= "
        "mt6899_eint_pins[i - 1].id) return -EINVAL; { unsigned int bits = 0, "
        "id; for (i = 0; i < MT6899_EINT_BITMAP_WORDS; i++) bits += "
        "hweight64(mt6899_eint_id_bitmap[i]); if (bits != "
        "MT6899_EINT_ENABLED_PINS) return -EINVAL; for (id = 0; id < "
        "MT6899_EINT_TOTAL_PINS; id++) { bool present = "
        "mtk_eint_mt6899_id_present(id); int slot = "
        "mtk_eint_mt6899_id_to_slot(id); if (present != "
        "!!mtk_eint_mt6899_lookup(id)) return -EINVAL; if (!present && slot "
        "!= -ENODEV) return -EINVAL; if (present && (slot < 0 || "
        "mtk_eint_mt6899_slot_to_id(slot) != (int)id || "
        "mtk_eint_mt6899_lookup_by_slot(slot)->id != id)) return -EINVAL; if "
        "(mtk_eint_mt6899_may_unmask(id) != (present ? -EPERM : -ENODEV)) "
        "return -EINVAL; } } for (i = 1; mt6899_eint_debounce_time[i]; i++) "
        "if (mt6899_eint_debounce_time[i] <= mt6899_eint_debounce_time[i - "
        "1]) return -EINVAL; return 0; }",
    "mt6899_eint_validate_init(void)":
        "{ int ret = mtk_eint_mt6899_validate(); if (ret) "
        "pr_emerg(\"mt6899-eint: tabela invalida (%d), EINT segue disabled e "
        "sem unmask\\n\", ret); return ret; }",
}


def check_eint_c_bodies(text):
    code = strip_comments(text)
    for sig, want in EINT_C_BODIES.items():
        i = code.find(sig)
        j = code.find("{", i) if i >= 0 else -1
        if j < 0:
            return f"EINT C: {sig} not found"
        depth = 0
        for k in range(j, len(code)):
            depth += (code[k] == "{") - (code[k] == "}")
            if depth == 0:
                body = " ".join(code[j:k + 1].split())
                break
        else:
            return f"EINT C: {sig} body unterminated"
        if body != want:
            return f"EINT C: {sig} faixa/gate drift: {body}"
    if "late_initcall(mt6899_eint_validate_init);" not in code:
        return "EINT C: validator initcall orphaned/removed"
    return None


def check(root):
    try:
        iocfg = (root / IOCFG_H).read_text()
        pinctrl_h = (root / PINCTRL_H).read_text()
        eint_h = (root / EINT_H).read_text()
        gpio_eint = (root / GPIO_EINT_DTSI).read_text()
        pinmux = (root / PINMUX_DTSI).read_text()
        eint_c = (root / EINT_C).read_text()
        dtsi = (root / DTSI).read_text()
        pinfunc = (root / PINFUNC_H).read_text()
    except OSError as e:
        return f"missing input: {e}"

    # --- Header shape: parsed tables == compiled tables.
    for rel, text in ((IOCFG_H, iocfg), (PINCTRL_H, pinctrl_h),
                      (EINT_H, eint_h)):
        err = check_header_shape(rel, text)
        if err:
            return err

    # --- IOCFG side: dense 0..234, windows 1..15, vendor counts.
    try:
        windows = table(iocfg, "mt6899_pin_iocfg_base")
        counts = table(iocfg, "mt6899_iocfg_pin_count")
    except ValueError as e:
        return str(e)
    if len(windows) != len(IOCFG_PINS):
        return (f"IOCFG table has {len(windows)} pins, want 235 "
                f"(235-255 are EINT-only; do not invent IOCFG)")
    if any(not 1 <= w <= 15 for w in windows):
        return "IOCFG pin maps outside windows 1..15"
    real = [collections.Counter(windows).get(i, 0) for i in range(16)]
    if counts != COUNTS or real != COUNTS:
        return f"IOCFG per-window counts drift: {real}"

    # --- IOCFG windows: header bases == DTS pio reg/reg-names.
    pdefs = defines(pinctrl_h)
    for k, want in (("MT6899_NPINS", 235), ("MT6899_NBASES", 16),
                    ("MT6899_EINT_NPINS", 152),
                    ("MT6899_EINT_GAP_FIRST", 131),
                    ("MT6899_EINT_GAP_LAST", 234)):
        if pdefs.get(k) != want:
            return f"pinctrl-mt6899.h {k}={pdefs.get(k)}, want {want}"
    bases = [(n, int(a, 16)) for n, a in re.findall(
        r'\{\s*"(\w+)",\s*(0x[0-9a-fA-F]+)\s*\}',
        strip_comments(pinctrl_h))]
    if len(bases) != 16 or bases[0][0] != "gpio":
        return f"mt6899_pinctrl_bases has {len(bases)} entries, want 16"
    pio = node_slice(strip_comments(dtsi), "pio: pinctrl@10005000",
                     "\n\t\t};")
    err = check_windows("IOCFG/pio", bases, pio)
    if err:
        return err
    if bases[0][1] != 0x10005000:
        return "IOCFG/pio: gpio window is not the pio unit address"
    if "gpio-ranges = <&pio 0 0 235>;" not in pio:
        return "IOCFG/pio: gpio-ranges is not <&pio 0 0 235>"
    if not re.search(r'status\s*=\s*"disabled"\s*;', pio) or \
            re.search(r'status\s*=\s*"okay"', pio):
        return "IOCFG/pio: pio node not disabled (fail-closed)"

    # --- EINT side: header table must mirror the DTS tuples.
    hdr = [(int(a), int(b), int(c), int(d)) for a, b, c, d in re.findall(
        r"MT6899_EINT_PIN\((\d+),\s*(\d+),\s*(\d+),\s*(\d+)\)", eint_h)]
    m = re.search(r"mediatek,pins = (.*?);", gpio_eint, re.S)
    if not m:
        return "mediatek,pins not found in gpio-eint dtsi"
    dts = [(int(a), int(b), int(c), int(d)) for a, b, c, d in re.findall(
        r"<(\d+) (\d+) (\d+) (\d+)>", m.group(1))]
    if hdr != dts:
        return "EINT header table != DTS mediatek,pins tuples"
    ids = [t[0] for t in hdr]
    if ids != EINT_IDS:
        bad = [i for i in ids if i in GAP]
        return (f"EINT ids are not the sparse 0-130+235-255 set "
                f"(gap ids present: {bad[:8]}, n={len(ids)})")
    if any(t[3] not in (0, 1) or (t[3] and t[0] > 34) for t in hdr):
        return "EINT debounce flag outside ids 0-34"
    per_inst = collections.Counter(t[1] for t in hdr)
    if [per_inst[i] for i in range(5)] != [12, 46, 40, 33, 21]:
        return f"EINT per-instance counts drift: {dict(per_inst)}"
    for inst in range(5):
        idx = sorted(t[2] for t in hdr if t[1] == inst)
        if idx != list(range(len(idx))):
            return f"EINT instance {inst} indices not contiguous"
    # Bitmap must encode exactly the same sparse set.
    bm = re.search(r"mt6899_eint_id_bitmap\[[^\]]+\] = \{(.*?)\};",
                   eint_h, re.S)
    if not bm:
        return "EINT id bitmap not found"
    words = [int(v, 16) for v in re.findall(r"0x[0-9a-fA-F]+", bm.group(1))]
    if len(words) != 4:
        return f"EINT bitmap has {len(words)} words, want 4"
    bits = [i for i in range(256) if words[i // 64] >> (i % 64) & 1]
    if bits != EINT_IDS:
        return "EINT bitmap != sparse id set"

    # --- EINT windows/scalars: instances, defines, debounce, regs.
    insts = [(n, int(b, 16), int(p), int(x)) for n, b, p, x in
             re.findall(r'\{\s*"(eint-\w)",\s*(0x[0-9a-fA-F]+),'
                        r'\s*(\d+),\s*(\d+)\s*\}',
                        strip_comments(eint_h))]
    if len(insts) != 5:
        return f"mt6899_eint_instances has {len(insts)} entries, want 5"
    eint_node = node_slice(strip_comments(gpio_eint),
                           "eint: apirq@11ce0000", "mediatek,pins")
    err = check_windows("EINT", [(n, b) for n, b, _, _ in insts],
                        eint_node)
    if err:
        return err
    if insts[0][1] != 0x11ce0000:
        return "EINT: eint-e base is not the apirq unit address"
    for i, (name, _base, pins, max_index) in enumerate(insts):
        if pins != per_inst[i] or max_index != pins - 1:
            return (f"EINT {name}: pins/max_index {pins}/{max_index} "
                    f"!= tuple-derived {per_inst[i]}/{per_inst[i] - 1}")
    collide = {a for _, a in bases} & {b for _, b, _, _ in insts}
    if collide:
        return f"IOCFG/EINT window collision: {[hex(c) for c in collide]}"
    edefs = defines(eint_h)
    for k, want in (("MT6899_EINT_TOTAL_PINS", 256),
                    ("MT6899_EINT_INSTANCES", 5),
                    ("MT6899_EINT_ENABLED_PINS", 152),
                    ("MT6899_EINT_GAP_FIRST", 131),
                    ("MT6899_EINT_GAP_LAST", 234),
                    ("MT6899_EINT_DEBOUNCE_PINS", 35),
                    ("MT6899_EINT_MAX_INDEX", 45),
                    ("MT6899_EINT_SYSIRQ_SPI", 910),
                    ("MT6899_EINT_TOUCH_ID", 9),
                    ("MT6899_EINT_BITMAP_WORDS", 4)):
        if edefs.get(k) != want:
            return f"mtk-eint-mt6899.h {k}={edefs.get(k)}, want {want}"
    if edefs["MT6899_EINT_MAX_INDEX"] != max(x for *_, x in insts):
        return "EINT MAX_INDEX != largest instance max_index"
    if (9, 3, 6, 1) not in hdr:
        return "EINT touch id 9 tuple is not (9, 3, 6, 1)"
    irq = re.search(r"\binterrupts\s*=\s*<([^>]*)>;", eint_node or "")
    if not irq or [int(v) for v in irq.group(1).split()] != \
            [0, edefs["MT6899_EINT_SYSIRQ_SPI"], 4]:
        return "EINT DTS interrupts != <0 SYSIRQ_SPI 4>"
    try:
        debounce = table(eint_h, "mt6899_eint_debounce_time")
    except ValueError as e:
        return str(e)
    if debounce != EINT_DEBOUNCE_TIME:
        return f"EINT debounce_time drift: {debounce}"
    regs = {k: int(v, 16) for k, v in re.findall(
        r"#define\s+MT6899_EINT_REG_(\w+)\s+(0x[0-9a-fA-F]+)",
        strip_comments(eint_h))}
    if regs != EINT_REG_OFFSETS:
        return f"EINT REG offsets drift: {regs}"
    if len(set(regs.values())) != len(regs) or any(
            v % 0x40 or v >= WINDOW_SIZE for v in regs.values()):
        return "EINT REG offsets not unique/0x40-aligned/in-window"
    err = check_eint_c_bodies(eint_c)
    if err:
        return err

    # --- DTS nodes: all disabled, none okay, no IRQ consumer.
    # /delete-property/ status; leaves a node enabled by
    # default while the disabled census still counts the
    # deleted text; a &pio/&eint/&gpio (or unit-address path)
    # override appended to mt6899.dtsi flips a node this gate
    # only ever read inside its original slice.  Ban both.
    dtsi_code = strip_comments(dtsi)
    if re.search(r"/delete-(?:node|property)/", dtsi_code) or \
            re.search(r"&(?:pio|eint|gpio)\s*\{", dtsi_code) or \
            re.search(r"&\{[^}]*?(?:pinctrl@10005000|"
                      r"apirq@11ce0000|gpio@10005000)", dtsi_code):
        return "mt6899.dtsi: delete-*/&pio/&eint/&gpio override"
    for name, text, want in (("gpio-eint", gpio_eint, 2),
                             ("pinmux", pinmux, 1)):
        code = strip_comments(text)
        if re.search(r"/delete-(?:node|property)/", code):
            return f"{name}: /delete-*/ (status deletion enables)"
        # Any spacing: status="okay" / status\n= "okay" must not
        # slip past an exact-string check (fail-open mutant).
        if re.search(r'status\s*=\s*"okay"', code):
            return f"{name}: a node was enabled without proof"
        n = len(re.findall(r'status\s*=\s*"disabled"\s*;', code))
        if n != want:
            return (f"{name}: {n} disabled nodes, want {want} "
                    f"(fail-closed)")
        for bad in FORBIDDEN_WIRING:
            if bad in code:
                return f"{name}: forbidden unproven wiring {bad!r}"
    if "mediatek,total-pin-number = <256>;" not in gpio_eint:
        return "gpio-eint: total-pin-number is not 256"
    if "mediatek,instance-num = <5>;" not in gpio_eint:
        return "gpio-eint: instance-num is not 5"

    # --- Pinmux: only IOCFG-domain pins, claimed once, no
    # invented electricals and no consumer/IRQ wiring.  Gap pins
    # (131-234) may be muxed in a group but have no EINT, so any
    # interrupt property here would route a non-existent IRQ;
    # EINT-only pins (235-255) must not gain a mux at all.
    code = strip_comments(pinmux)
    for bad in FORBIDDEN_PINMUX:
        if bad in code:
            return f"pinmux: forbidden unproven property {bad!r}"
    # Every pinmux cell must be a vendor PINMUX token verbatim:
    # an invented __FUNC_ name or a raw numeric cell (0xcf01)
    # names a mux with no vendor record and must fail, even
    # though the pin number alone is in the IOCFG domain.
    # Token names alone prove nothing: the VALUE selects the
    # pin.  Pin every define: unique, name pin == MTK_PIN_NO
    # pin as literal text (0207 would compile octal), func
    # 0..7, and no #if/#undef can hide or retarget a token.
    pinfunc_code = strip_comments(pinfunc)
    if re.search(r"^\s*#\s*(?:if|ifdef|elif|else|undef)\b",
                 pinfunc_code, re.M):
        return "pinfunc: #if/#undef around PINMUX defines"
    defs = re.findall(
        r"^#define\s+(PINMUX_GPIO(\d+)__FUNC_\w+)\s+"
        r"\(MTK_PIN_NO\((\d+)\)\s*\|\s*(\d+)\)\s*$",
        pinfunc_code, re.M)
    names = re.findall(r"^#define\s+(PINMUX_\w+)",
                       pinfunc_code, re.M)
    if len(defs) != len(names) or len(set(names)) != len(names) or \
            any(a != b or int(f) > 7 or (len(f) > 1 and f[0] == "0")
                for _, a, b, f in defs):
        return "pinfunc: PINMUX define value != name pin/func"
    known = {d[0] for d in defs}
    tokens = re.findall(r"PINMUX_GPIO\d+__FUNC_\w+", code)
    invented_fn = [t for t in tokens if t not in known]
    if invented_fn:
        return f"pinmux: func with no vendor record: {invented_fn}"
    cells = re.findall(r"pinmux\s*=\s*(.*?);", code, re.S)
    raw = [c.strip() for stmt in cells
           for c in re.findall(r"<([^>]*)>", stmt)
           if not re.fullmatch(r"PINMUX_GPIO\d+__FUNC_\w+",
                               c.strip())]
    if raw:
        return f"pinmux: raw/non-vendor pinmux cell: {raw}"
    pins = [int(n) for n in re.findall(r"PINMUX_GPIO(\d+)__FUNC_", code)]
    if not pins:
        return "pinmux: no PINMUX groups found"
    dup = [p for p, c in collections.Counter(pins).items() if c > 1]
    if dup:
        return f"pinmux: pins claimed twice: {sorted(dup)}"
    invented = [p for p in pins if p in EINT_ONLY or p > 255]
    if invented:
        return (f"pinmux: EINT-only pins gained a mux: "
                f"{sorted(invented)} (no IOCFG/pinfunc proof)")
    # Partition sanity: the three classes tile 0..255 exactly.
    both = set(IOCFG_PINS) & set(EINT_IDS)
    if (len(both), len(set(GAP)), len(set(EINT_ONLY))) != (131, 104, 21):
        return "sparse partition no longer tiles 0..255"
    if set(IOCFG_PINS) | set(EINT_IDS) != set(range(256)):
        return "IOCFG+EINT do not cover exactly 0..255"
    print(f"PASS: IOCFG 235 dense + EINT 152 sparse "
          f"(131 both / 104 IOCFG-only / 21 EINT-only), "
          f"{len(pins)} pinmux pins claimed once, all disabled, "
          f"16 IOCFG + 5 EINT windows cross-checked, "
          f"{len(regs)} EINT regs + {len(debounce) - 1} debounce "
          f"steps pinned, header shapes pinned")
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(ROOT))
    a = ap.parse_args()
    err = check(pathlib.Path(a.root))
    if err:
        print(f"FAIL: {err}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
