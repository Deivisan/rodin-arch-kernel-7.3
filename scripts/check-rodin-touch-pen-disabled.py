#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""rodin touch-pen/stylus: fail-closed guard. NAO-FLASHABLE, HW=0/190.

No pen/stylus part is described for rodin (POCO X7 Pro, MT6899):
the dual-source SPI touch (Goodix GT9916R | FocalTech FT3683G,
xiaomi,touch-spi, spi1 CS0) is finger-only in vendor DTS, both
bindings are disabled-only with unevaluatedProperties: false, and
neither driver advertises a pen tool. goodix,panel-max-p=<4096>
is the finger pressure range, not a pen channel. INPUT_TABLET
and HID_WACOM stay off. This checker bars a silent pen claim
(binding/DTS property, driver BTN_TOOL_PEN/tilt, tablet config)
until a fitted pen part is proven on hardware with Deivison's OK.
Offline only; authorises no flash/reboot/UFS/probe.
"""
import re
import sys
from pathlib import Path

BINDINGS = [
    "Documentation/devicetree/bindings/input/touchscreen/xiaomi,touch-spi.yaml",
    "Documentation/devicetree/bindings/input/touchscreen/focaltech,ft3683g.yaml",
]
DTSI = [
    "arch/arm64/boot/dts/mediatek/mt6899-touch-goodix.dtsi",
    "arch/arm64/boot/dts/mediatek/mt6899-touch-focaltech.dtsi",
]
DRIVERS = [
    "drivers/input/touchscreen/goodix-gt9916r.c",
    "drivers/input/touchscreen/focaltech-ft3683g.c",
]
# (file, symbols that must be pinned not-set)
CONFIG_OFF = {
    "arch/arm64/configs/rodin_defconfig": ["INPUT_TABLET", "HID_WACOM"],
    "arch/arm64/configs/rodin-73-input-ext.config": ["INPUT_TABLET"],
}
PEN_WORD = re.compile(r"(?i)\b(pen|stylus|pencil|rubber|eraser)\b|[-_,](pen|stylus)\b")
PEN_PROP = re.compile(r"(?im)^\s*[a-z0-9_,-]*?(pen|stylus)[a-z0-9_,-]*\s*[:=]")
DRIVER_PEN = re.compile(
    r"BTN_TOOL_(PEN|PENCIL|RUBBER|BRUSH|AIRBRUSH)|ABS_(TILT_[XY]|DISTANCE)"
    r"|input_set_abs_params\([^)]*ABS_PRESSURE|(?i:\bstylus\b)")


def check(root: Path) -> list[str]:
    errs: list[str] = []

    def read(rel: str) -> str:
        p = root / rel
        if not p.is_file():
            errs.append(f"missing {rel}")
            return ""
        return p.read_text(errors="replace")

    for rel in BINDINGS:
        t = read(rel)
        if "unevaluatedProperties: false" not in t:
            errs.append(f"{rel}: binding must stay closed (unevaluatedProperties: false)")
        if not re.search(r"status:\s*\n\s*const: disabled", t):
            errs.append(f"{rel}: status must stay const disabled")
        if PEN_PROP.search(t):
            errs.append(f"{rel}: pen/stylus property claimed without proven part")
    for rel in DTSI:
        t = read(rel)
        if 'status = "disabled";' not in t or 'status = "okay"' in t:
            errs.append(f"{rel}: touch node must stay disabled")
        # comments may discuss absence; only property assignments count
        body = re.sub(r"/\*.*?\*/", "", t, flags=re.S)
        if PEN_PROP.search(body) or PEN_WORD.search(body):
            errs.append(f"{rel}: pen/stylus described in DTS without proven part")
    for rel in DRIVERS:
        t = read(rel)
        if DRIVER_PEN.search(t):
            errs.append(f"{rel}: driver advertises pen tool/tilt/pressure")
    for rel, syms in CONFIG_OFF.items():
        t = read(rel)
        for s in syms:
            if f"# CONFIG_{s} is not set" not in t:
                errs.append(f"{rel}: CONFIG_{s} must be pinned not set")
            if re.search(rf"^CONFIG_{s}=[ym]$", t, re.M):
                errs.append(f"{rel}: CONFIG_{s} enabled (pen/tablet claim)")
    dual = read("arch/arm64/configs/rodin-73-touch-dual.config")
    for s in ("TOUCHSCREEN_GOODIX_BERLIN_SPI", "TOUCHSCREEN_FOCALTECH_FT3683G"):
        if not re.search(rf"^CONFIG_{s}=m$", dual, re.M):
            errs.append(f"touch-dual: CONFIG_{s} must stay =m (module-only)")
    return errs


def main(argv: list[str]) -> int:
    root = Path(argv[1]) if len(argv) > 1 else Path.cwd()
    errs = check(root)
    if errs:
        print("FAIL touch-pen-disabled (NAO-FLASHABLE HW=0/190)")
        for e in errs:
            print(" -", e)
        return 1
    print("PASS touch-pen-disabled: no pen part/claim, bindings closed+disabled, "
          "INPUT_TABLET/HID_WACOM off (NAO-FLASHABLE HW=0/190)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
