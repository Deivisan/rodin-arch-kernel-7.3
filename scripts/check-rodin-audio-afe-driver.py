#!/usr/bin/env python3
# Fail closed: MT6899 AFE driver skeleton must stay a refusal.
# NAO-FLASHABLE, HW=0 -- ZERO dai-link, ZERO DL0/FS19xx: that
# path dropped the unit on 6.6 and stays forbidden until
# Deivison re-authorises it by name.  Passing authorises no
# playback, capture, mixer write, flash, reboot or UFS access.
#
# Companion to check-rodin-audio-afe-disabled.py (DTS nodes):
# that check cannot see a driver quietly growing MMIO, clock,
# IRQ or ASoC registration behind a disabled node, one status
# flip away from the forbidden path.  This one pins the driver
# source, its Kconfig/Makefile fragments and the defconfig.
#
# Usage: check-rodin-audio-afe-driver.py [--root <repo-root>]
# Missing/empty files and any forbidden surface are failures.
import argparse
import re
import sys
from pathlib import Path

DRV = "sound/soc/mediatek/mt6899/mt6899-afe.c"
HDR = "sound/soc/mediatek/mt6899/mt6899-afe.h"
KCFG = "sound/soc/mediatek/Kconfig.mt6899-afe"
MK = "sound/soc/mediatek/Makefile.mt6899-afe"
SYM = "CONFIG_SND_SOC_MT6899_AFE"
# No hardware touch, no provider acquisition, no ASoC surface,
# no forbidden path -- outside comments, in driver or header.
FORBIDDEN = (
    "dai-link", "dailink", "dl0", "fs19", "ipic", "playback",
    "downlink", "audio-routing", "simple-audio-card",
    "ioremap", "readl", "writel", "readw", "writew", "regmap",
    "clk_get", "clk_prepare", "clk_enable", "reset_control",
    "regulator_get", "dma_request", "request_irq", "devm_",
    "snd_soc_register", "snd_soc_dai", "snd_pcm", "snd_card",
    "of_platform_populate", "platform_get_resource",
    "gpio_request", "gpiod_get",
)
# Gate fields must stay exactly as shipped: flipping any one is
# a new reviewed change, not an edit this checker waves through.
GATES = (".num_links = 0", ".hw_validated = false",
         ".providers_described = false", ".links_allowed = false",
         ".amp_allowed = false")


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    return re.sub(r"//[^\n]*", " ", text)


def read(root, rel, fails):
    f = root / rel
    if not f.is_file() or not f.read_text(errors="strict").strip():
        fails.append(f"{rel}: missing or empty")
        return ""
    return f.read_text(errors="strict")


def check(root):
    fails = []
    drv = strip_comments(read(root, DRV, fails))
    hdr = strip_comments(read(root, HDR, fails))
    kcfg = read(root, KCFG, fails)
    mk = read(root, MK, fails)

    for name, text in ((DRV, drv), (HDR, hdr)):
        low = text.lower()
        for tok in FORBIDDEN:
            if tok in low:
                fails.append(f"{name}: forbidden surface {tok!r} "
                             "(zero dai-link/DL0/FS19xx/MMIO/ASoC)")
        if "return 0" in text:
            fails.append(f"{name}: 'return 0' -- probe/guard must "
                         "only ever refuse with -ENODEV")

    if drv.count('"mediatek,mt6899-sound"') != 1:
        fails.append("driver: want exactly 1 of_match compatible")
    for want in ("module_platform_driver(mt6899_afe_driver)",
                 "MODULE_DEVICE_TABLE(of, mt6899_afe_of_match)",
                 'MODULE_LICENSE("GPL")',
                 "return mt6899_afe_probe_guard(data, &dt);"):
        if want not in drv:
            fails.append(f"driver: missing {want!r}")
    # Presence inspection only: exactly the 4 provider props.
    props = re.findall(r'of_property_present\(dev->of_node, '
                       r'"([^"]+)"\)', drv)
    if props != ["clocks", "power-domains", "dmas", "pinctrl-0"]:
        fails.append(f"driver: presence props {props}, want "
                     "clocks/power-domains/dmas/pinctrl-0 only")

    for gate in GATES:
        if hdr.count(gate) != 1:
            fails.append(f"header: gate {gate!r} x{hdr.count(gate)}, "
                         "want exactly 1 (fail-closed data)")
    if hdr.count("return -ENODEV;") < 3:
        fails.append("header: guard must refuse on NULL, on gates "
                     "and unconditionally at the end")
    if not re.search(r"still refuse\.\s*\*/\s*return -ENODEV;",
                     read(root, HDR, [])):
        fails.append("header: final unconditional -ENODEV missing")

    if not re.search(r"^config SND_SOC_MT6899_AFE$", kcfg, re.M):
        fails.append("Kconfig: SND_SOC_MT6899_AFE symbol missing")
    if not re.search(r"^\tdepends on SND_SOC && OF$", kcfg, re.M):
        fails.append("Kconfig: want 'depends on SND_SOC && OF'")
    if re.search(r"^\s*default\s+[ym]\b", kcfg, re.M):
        fails.append("Kconfig: default y/m forbidden (default n)")
    if "If unsure, say N." not in kcfg:
        fails.append("Kconfig: help must say 'If unsure, say N.'")
    if f"obj-$({SYM})" not in mk or "mt6899/mt6899-afe.o" not in mk:
        fails.append(f"Makefile: want obj-$({SYM}) += "
                     "mt6899/mt6899-afe.o")

    defconfig = read(root, "arch/arm64/configs/rodin_defconfig",
                     fails)
    for line in defconfig.splitlines():
        if re.match(rf"^{SYM}=[ym]$", line.strip()):
            fails.append(f"defconfig: {line.strip()} -- AFE driver "
                         "must stay off until HW proof + OK")

    # Zero dai-link / forbidden path in the DTS itself (outside
    # comments), independent of the node-status checker.
    dtsdir = root / "arch/arm64/boot/dts/mediatek"
    files = sorted(dtsdir.glob("mt6899*.dts")) + \
        sorted(dtsdir.glob("mt6899*.dtsi"))
    if not files:
        fails.append(f"no mt6899 DTS under {dtsdir}")
    for f in files:
        low = strip_comments(f.read_text(errors="strict")).lower()
        for tok in ("dai-link", "dailink", "dl0", "fs19"):
            if tok in low:
                fails.append(f"{f.name}: forbidden token {tok!r} "
                             "(zero dai-link/DL0/FS19xx)")
    return fails


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(Path(__file__).resolve()
                                          .parents[1]))
    args = ap.parse_args()
    try:
        fails = check(Path(args.root))
    except Exception as exc:  # unreadable input is a failure
        print(f"FAIL: audio-afe driver check error: {exc}",
              file=sys.stderr)
        return 1
    for f in fails:
        print(f"FAIL: {f}", file=sys.stderr)
    if fails:
        return 1
    print("verify OK: mt6899-afe skeleton probe=-ENODEV only, "
          "zero dai-link/DL0/FS19xx/MMIO/clock/IRQ/ASoC, "
          "Kconfig default n, defconfig off")
    return 0


if __name__ == "__main__":
    sys.exit(main())
