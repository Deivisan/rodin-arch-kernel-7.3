#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Fail-closed cross-mapping gate: pinmux x IOCFG x EINT (MT6899).

NAO-FLASHABLE / HW=0, base 6b5e294.  The single-domain checkers
leave count-preserving swaps open without a vendor copy:
check-mt6899-iocfg.py only re-derives pin->window with --vendor
(otherwise per-window counts), check-mt6899-pinfunc.py accepts a
renamed function at the same (pin, mux), and the sparse gate
accepts an (instance, index) swap mirrored in header + DTS.
This gate pins the canonical mapping itself (sha256 of the
parsed tables at the base) on top of structural rules, so any
drift -- invalid/renamed function, IOCFG window swap, EINT
duplicate or out-of-range id/instance/index, pinmux token with
no mask bit -- fails until a human re-pins the hash with vendor
proof.  It authorises nothing: nodes stay disabled elsewhere.
"""
import argparse
import collections
import hashlib
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
FILES = {
    "iocfg": "drivers/pinctrl/mediatek/pinctrl-mt6899-iocfg.h",
    "eint_h": "drivers/pinctrl/mediatek/mtk-eint-mt6899.h",
    "gpio_eint": "arch/arm64/boot/dts/mediatek/mt6899-gpio-eint.dtsi",
    "pinfunc": "include/dt-bindings/pinctrl/mt6899-pinfunc.h",
    "mask": "drivers/pinctrl/mediatek/pinctrl-mt6899-pinfunc.h",
    "pinmux": "arch/arm64/boot/dts/mediatek/mt6899-pinmux.dtsi",
}
# Canonical sha256 at base 6b5e294 (parsed values, not raw text,
# so comment/format churn does not churn the pin).
PINNED = {
    "iocfg": ("6d02c3c679a18023a9772f9f4f660a48"
              "79bc9bb2f54abe0432c44d3907db63a9"),
    "eint": ("e9d3b0d54f4b2f6fe864d27e3862c225"
              "d6f3bce95b449eb556408d7531ba4eb7"),
    "pinfunc": ("dc2ca66b2c10a4076d3e184ff9c9a721"
              "4278a8fbfb0a4a993503a8af05b3ac99"),
    "pinmux": ("0e3598edd51f45ba369b8260b97005b2"
              "59e1c94aee17f046897914fb19f85b36"),
}
EINT_IDS = list(range(0, 131)) + list(range(235, 256))
INST_PINS = [12, 46, 40, 33, 21]


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def strip_comments(text):
    return re.sub(r"//[^\n]*", "",
                  re.sub(r"/\*.*?\*/", "", text, flags=re.S))


def table(text, name, base=10):
    m = re.search(name + r"\[[^\]]+\] = \{(.*?)\};", text, re.S)
    if not m:
        raise ValueError(f"{name} table not found")
    body = strip_comments(m.group(1))
    if base == 16:
        return [int(v, 16) for v in re.findall(r"0x[0-9a-fA-F]+", body)]
    return [int(v) for v in re.findall(r"\d+", body)]


def check_texts(t):
    """Return error string, or None. Pure: texts in, verdict out."""
    try:
        windows = table(t["iocfg"], "mt6899_pin_iocfg_base")
        mask = table(t["mask"], "mt6899_pin_func_mask", base=16)
    except ValueError as e:
        return str(e)

    # IOCFG: dense 0..234, windows 1..15, exact pinned mapping
    # (a count-preserving window swap must fail, not just counts).
    if len(windows) != 235:
        return f"IOCFG has {len(windows)} pins, want 235"
    if any(not 1 <= w <= 15 for w in windows):
        return "IOCFG pin maps outside windows 1..15"
    if sha(",".join(map(str, windows))) != PINNED["iocfg"]:
        return "IOCFG pin->window mapping drift vs pinned 6b5e294"

    # Pinfunc: name pin == MTK_PIN_NO, mux 0..7, unique name and
    # (pin, mux), mask re-derived, exact pinned (name, pin, mux).
    defs = re.findall(
        r"^#define (PINMUX_GPIO(\d+)__FUNC_\w+) "
        r"\(MTK_PIN_NO\((\d+)\) \| (\d+)\)$", t["pinfunc"], re.M)
    if len(defs) != 1035:
        return f"pinfunc has {len(defs)} defines, want 1035"
    names = [d[0] for d in defs]
    if len(set(names)) != len(names):
        return "pinfunc duplicate function name"
    pairs = [(int(d[2]), int(d[3])) for d in defs]
    if len(set(pairs)) != len(pairs):
        return "pinfunc duplicate (pin, mux)"
    for name, name_pin, pin_no, mux in defs:
        if int(name_pin) != int(pin_no) or not 0 <= int(pin_no) <= 234:
            return f"{name}: pin mismatch/out of 0..234"
        if not 0 <= int(mux) <= 7:
            return f"{name}: mux {mux} outside 0..7 (funcao invalida)"
    canon = ";".join(f"{a},{c},{d}" for a, _b, c, d in defs)
    if sha(canon) != PINNED["pinfunc"]:
        return "pinfunc (name,pin,mux) drift vs pinned 6b5e294"
    want_mask = [0] * 235
    for pin_no, mux in pairs:
        want_mask[pin_no] |= 1 << mux
    if mask != want_mask:
        return "func mask != re-derived pinfunc mask"

    # Pinmux groups: known token, mask bit set, IOCFG-domain pin,
    # claimed once, exact pinned token sequence.
    code = strip_comments(t["pinmux"])
    toks = re.findall(r"PINMUX_GPIO\d+__FUNC_\w+", code)
    known = {d[0]: (int(d[2]), int(d[3])) for d in defs}
    for tok in toks:
        if tok not in known:
            return f"pinmux funcao invalida/sem vendor: {tok}"
        pin_no, mux = known[tok]
        if not mask[pin_no] >> mux & 1:
            return f"pinmux {tok}: mux bit absent in func mask"
    pins = [known[tok][0] for tok in toks]
    dup = [p for p, c in collections.Counter(pins).items() if c > 1]
    if dup:
        return f"pinmux pins claimed twice: {sorted(dup)}"
    if sha(",".join(toks)) != PINNED["pinmux"]:
        return "pinmux token sequence drift vs pinned 6b5e294"

    # EINT: header == DTS, sparse ids, no duplicate id or
    # (instance, index), instance/index/debounce in range, exact
    # pinned tuples (mirrored swap in both files must fail).
    hdr = [tuple(map(int, x)) for x in re.findall(
        r"MT6899_EINT_PIN\((\d+),\s*(\d+),\s*(\d+),\s*(\d+)\)",
        t["eint_h"])]
    m = re.search(r"mediatek,pins = (.*?);", t["gpio_eint"], re.S)
    if not m:
        return "mediatek,pins not found in gpio-eint dtsi"
    dts = [tuple(map(int, x)) for x in re.findall(
        r"<(\d+) (\d+) (\d+) (\d+)>", m.group(1))]
    if hdr != dts:
        return "EINT header table != DTS mediatek,pins tuples"
    ids = [x[0] for x in hdr]
    if len(set(ids)) != len(ids):
        return "EINT id duplicado"
    if ids != EINT_IDS:
        return f"EINT ids fora da faixa esparsa 0-130+235-255: n={len(ids)}"
    slots = [(x[1], x[2]) for x in hdr]
    if len(set(slots)) != len(slots):
        return "EINT (instance,index) duplicado"
    for id_, inst, idx, deb in hdr:
        if not 0 <= inst < 5 or not 0 <= idx < INST_PINS[inst]:
            return f"EINT id {id_}: instance/index fora de faixa"
        if deb not in (0, 1) or (deb and id_ > 34):
            return f"EINT id {id_}: debounce fora de faixa"
    canon = ";".join(",".join(map(str, x)) for x in hdr)
    if sha(canon) != PINNED["eint"]:
        return "EINT tuple mapping drift vs pinned 6b5e294"
    print(f"PASS: pinmux {len(toks)} tokens/1035 funcs, IOCFG 235 "
          f"pins->15 windows, EINT 152 sparse, mapping pinned "
          f"6b5e294 (NAO-FLASHABLE)")
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(ROOT))
    a = ap.parse_args()
    root = pathlib.Path(a.root)
    try:
        texts = {k: (root / v).read_text() for k, v in FILES.items()}
    except OSError as e:
        print(f"FAIL: missing input: {e}", file=sys.stderr)
        return 1
    err = check_texts(texts)
    if err:
        print(f"FAIL: {err}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
