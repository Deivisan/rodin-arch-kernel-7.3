#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Fail-closed guard: SPI touch cross-source geometry/GPIO semantics.

NAO-FLASHABLE, HW=0/190. New angle vs check_rodin_i2c_spi_disabled.py
(bus/child topology, pad/reset-bit/tickdly, spi-max-frequency),
check-rodin-touch-dual.py (status/compat/15MHz tokens, arming props)
and check_touch_node.py (exact focaltech,* value pins): none of them
checks that the two second-source property sets on the ONE shared
xiaomi,touch-spi child agree *semantically*:

  - goodix,panel-max-{x,y} == focaltech,display-coords max corner;
  - goodix,super-resolution-factor == focaltech,super-resolution-
    factors, and (panel-max+1) is an exact multiple of it, giving
    the logical panel size (121999+1)/100 x (271199+1)/100
    = 1220x2712 (not the generic 1224x2720);
  - the focaltech FOD rectangle (fod-lx/ly + fod-*-size) fits inside
    that LOGICAL size. FOD coords are logical pixels while
    panel-max/display-coords are super-resolution units: scaling
    one set by the factor (or copying the generic MediaTek
    1224x2720 reference) silently moves the fingerprint window
    off-panel, and exact-value pins alone do not catch a coherent
    rescale of both files;
  - expert/range/def arrays keep their vendor arity and the
    touch-range array stays strictly increasing;
  - the comment-only provider records agree across both files:
    IRQ GPIO9 0x2008, reset GPIO134, avdd GPIO73 (the generic
    cust_mt6899_touch reference uses reset GPIO60 -- importing it
    in only one file must fail), and the SPI1 pads GPIO50..53
    (CLK/CSB/MI/MO) are disjoint from IRQ/reset/avdd;
  - no real *-gpio/*-supply/pinctrl/interrupts property is armed
    in either touch fragment (providers do not exist yet, GPIO9
    IRQ-storms on proven 6.6 hardware).

Usage: check-rodin-spi-touch-geometry.py [repo-root | dtsi-dir]
Exit 0 PASS, 1 FAIL, 2 usage/IO.
"""
import re
import sys
from pathlib import Path

FILES = ("mt6899-i2c-spi.dtsi", "mt6899-touch-goodix.dtsi",
         "mt6899-touch-focaltech.dtsi")


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/",
                  lambda m: "\n" * m.group(0).count("\n"),
                  text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def cells(code, prop):
    m = re.search(re.escape(prop) + r"\s*=\s*<([^>]*)>\s*;", code, re.S)
    if not m:
        return None
    return [int(t, 0) for t in m.group(1).split()]


def check(texts):
    """texts: {filename: text} -> list of failures (empty = PASS)."""
    fails = []
    spi = strip_comments(texts["mt6899-i2c-spi.dtsi"])
    goodix_raw = texts["mt6899-touch-goodix.dtsi"]
    focal_raw = texts["mt6899-touch-focaltech.dtsi"]
    g = strip_comments(goodix_raw)
    f = strip_comments(focal_raw)

    # Bus + child identity (pinned, fail-closed).
    for needle, where in [
            ('compatible = "mediatek,mt6899-spi";', spi),
            ("spi1: spi@11011800", spi),
            ("mediatek,pad-select = <0>;", spi),
            ("mediatek,reset-bit = <17>;", spi),
            ("mediatek,tickdly = <20>, <0>;", spi),
            ("interrupts = <0 753 4>;", spi),
            ('compatible = "xiaomi,touch-spi";', g),
            ("reg = <0x0>;", g),
            ("spi-max-frequency = <15000000>;", g)]:
        if needle not in where:
            fails.append(f"identity drift/missing: {needle!r}")
    if re.findall(r'status\s*=\s*"([^"]*)"', g + f) != ["disabled"] * 2:
        fails.append("touch status != [disabled, disabled]")

    # No armed provider property in either touch fragment.
    for name, code in (("goodix", g), ("focaltech", f)):
        for prop in re.findall(r"(?m)^\s*([A-Za-z0-9_,-]+)\s*(?:=|;)",
                               code):
            base = prop.split(",")[-1]
            if (base.startswith("pinctrl-") or base in
                    ("interrupts", "interrupt-parent", "clocks",
                     "wakeup-source")
                    or base.endswith(("-gpio", "-gpios", "-supply"))):
                fails.append(f"{name}: armed provider prop {prop!r}")

    # Cross-source geometry semantics.
    px, py = cells(g, "goodix,panel-max-x"), cells(g, "goodix,panel-max-y")
    coords = cells(f, "focaltech,display-coords")
    gf = cells(g, "goodix,super-resolution-factor")
    ff = cells(f, "focaltech,super-resolution-factors")
    if not px or not py or not coords or len(coords) != 4:
        fails.append("panel-max/display-coords missing or malformed")
        px = py = [0]
        coords = [0, 0, 0, 0]
    if coords[:2] != [0, 0] or coords[2:] != [px[0], py[0]]:
        fails.append(f"display-coords {coords} != [0 0 {px[0]} {py[0]}] "
                     "(goodix/focaltech geometry diverged)")
    if not gf or not ff or gf != ff or gf[0] <= 0:
        fails.append(f"super-resolution factor goodix={gf} focal={ff}")
        factor = 1
    else:
        factor = gf[0]
    logical = []
    for axis, mx in (("x", px[0]), ("y", py[0])):
        if (mx + 1) % factor:
            fails.append(f"panel-max-{axis}+1={mx + 1} not multiple of "
                         f"factor {factor}")
        logical.append((mx + 1) // factor)
    if logical != [1220, 2712]:
        fails.append(f"logical panel {logical} != [1220, 2712] "
                     "(generic 1224-wide reference imported?)")

    # FOD rectangle must fit the LOGICAL panel (unit-mismatch guard).
    fod = {k: cells(f, f"focaltech,fod-{k}")
           for k in ("lx", "ly", "x-size", "y-size")}
    if cells(f, "focaltech,support-fod") != [1] or \
            any(not v or v[0] <= 0 for v in fod.values()):
        fails.append(f"support-fod/fod rect malformed: {fod}")
    else:
        if fod["lx"][0] + fod["x-size"][0] > logical[0] or \
                fod["ly"][0] + fod["y-size"][0] > logical[1]:
            fails.append(
                f"FOD rect lx={fod['lx'][0]} ly={fod['ly'][0]} "
                f"{fod['x-size'][0]}x{fod['y-size'][0]} escapes logical "
                f"panel {logical} (super-res units used for FOD?)")

    # Array arity / monotonicity.
    for code, prop, want in (
            (g, "goodix,touch-expert-array", 12),
            (f, "focaltech,touch-expert-array", 12),
            (f, "focaltech,touch-range-array", 5),
            (f, "focaltech,touch-def-array", 4)):
        got = cells(code, prop)
        if got is None or len(got) != want:
            fails.append(f"{prop} arity {None if got is None else len(got)}"
                         f" != {want}")
    rng = cells(f, "focaltech,touch-range-array") or []
    if rng != sorted(set(rng)):
        fails.append(f"touch-range-array not strictly increasing: {rng}")
    if cells(f, "focaltech,max-touch-number") != [10]:
        fails.append("focaltech,max-touch-number != <10>")

    # Comment-only provider records must agree across both files.
    for label, raw in (("goodix", goodix_raw), ("focaltech", focal_raw)):
        for needle in ("irq-gpio", "reset-gpio", "avdd-gpio"):
            if not re.search(label + r"," + needle +
                             r"\s*=\s*<&pio (9 0x2008|134 0x00|73 0x00)>",
                             raw):
                fails.append(f"{label}: comment record {needle} drifted "
                             "(IRQ9/reset134/avdd73 expected)")
    pins = [int(n) for n in re.findall(
        r"GPIO(50|51|52|53)\b", goodix_raw)]
    if sorted(set(pins)) != [50, 51, 52, 53]:
        fails.append(f"SPI1 pads in goodix comment {sorted(set(pins))} "
                     "!= [50, 51, 52, 53] CLK/CSB/MI/MO")
    if set(pins) & {9, 134, 73}:
        fails.append("SPI1 pads collide with IRQ/reset/avdd GPIO")
    return fails


def load(root):
    base = Path(root)
    dts = base / "arch/arm64/boot/dts/mediatek"
    if dts.is_dir():
        base = dts
    return {name: (base / name).read_text() for name in FILES}


def main(argv):
    root = argv[1] if len(argv) > 1 else "."
    try:
        texts = load(root)
    except OSError as e:
        print(f"FAIL ilegivel (fail-closed): {e}")
        return 2
    fails = check(texts)
    for msg in fails:
        print(f"FAIL {msg}")
    if fails:
        print(f"RESULT FAIL {len(fails)}")
        return 1
    print("PASS: spi-touch geometry/GPIO cross-source guard "
          "(1220x2712 logical, FOD inside, IRQ9/reset134/avdd73, "
          "SPI pads 50-53, 15MHz CS0 disabled) "
          "NAO-FLASHABLE HW=0/190")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
