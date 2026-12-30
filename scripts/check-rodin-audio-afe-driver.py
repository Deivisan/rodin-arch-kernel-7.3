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
    # Direct-MMIO primitives the API denylist missed:
    "volatile", "iowrite", "ioread", "readq", "writeq",
    "readb", "writeb", "memremap", "of_iomap", "__iomem",
)
# Gate fields must stay exactly as shipped: flipping any one is
# a new reviewed change, not an edit this checker waves through.
GATES = (".num_links = 0", ".hw_validated = false",
         ".providers_described = false", ".links_allowed = false",
         ".amp_allowed = false")
# Exact preprocessor surface: an extra #include smuggles an
# unscanned file, a #define can rename ENODEV/forbidden APIs
# or token-paste them.  Any new directive is a reviewed change.
DIRECTIVES = {
    DRV: ["#include <linux/errno.h>", "#include <linux/module.h>",
          "#include <linux/of.h>",
          "#include <linux/platform_device.h>",
          '#include "mt6899-afe.h"'],
    HDR: ["#ifndef MT6899_AFE_H", "#define MT6899_AFE_H",
          "#ifdef __KERNEL__", "#include <linux/errno.h>",
          "#include <linux/types.h>", "#else",
          "#include <errno.h>", "#include <stdbool.h>",
          "#include <stddef.h>", "#endif", "#endif"],
}
RETURNS = {DRV: ["return mt6899_afe_probe_guard(data, &dt);"],
           HDR: ["return -ENODEV;"] * 4}
# Exact call/declaration surface: the token denylist cannot
# enumerate every dangerous API (phys_to_virt + a decimal
# address + p[0] = 1 is an MMIO write with no hex, cast,
# volatile or listed token; request_threaded_irq likewise
# slips past 'request_irq').  A self-declared extern or any
# new call is therefore a reviewed change, not a pass: the
# skeleton calls exactly these, in this order, and no more.
CALLS = {
    DRV: ["mt6899_afe_probe"] + ["of_property_present"] * 4 +
         ["of_device_get_match_data", "dev_err",
          "mt6899_afe_probe_guard", "MODULE_DEVICE_TABLE",
          "module_platform_driver", "MODULE_DESCRIPTION",
          "MODULE_AUTHOR", "MODULE_LICENSE"],
    HDR: ["mt6899_afe_probe_guard"],
}


def strip_comments(text):
    # String/char-aware: a naive regex lets "/*" ... "*/" in
    # string literals mask real code between them (and "//" in
    # a string eats the rest of its line).  Line splices are
    # removed first (C phase 2) so writ\<newline>el cannot
    # split a forbidden token, and \uXXXX escapes are decoded
    # so a UCN-spelled identifier cannot hide either.  GCC also
    # splices backslash-whitespace-newline (writ\<space>\nel is
    # writel to the compiler), so whitespace may intervene.
    text = re.sub(r"\\[ \t\f\v]*\r?\n", "", text)
    out, i, n = [], 0, len(text)
    while i < n:
        c, nxt = text[i], text[i + 1] if i + 1 < n else ""
        if c == "/" and nxt == "*":
            j = text.find("*/", i + 2)
            i = n if j < 0 else j + 2
            out.append(" ")
        elif c == "/" and nxt == "/":
            j = text.find("\n", i)
            i = n if j < 0 else j
            out.append(" ")
        elif c in "\"'":
            j = i + 1
            while j < n and text[j] not in (c, "\n"):
                j += 2 if text[j] == "\\" else 1
            j = min(j + 1, n)
            out.append(text[i:j])
            i = j
        else:
            out.append(c)
            i += 1
    text = "".join(out)
    return re.sub(r"\\u([0-9a-fA-F]{4})|\\U([0-9a-fA-F]{8})",
                  lambda m: chr(int(m.group(1) or m.group(2), 16)),
                  text)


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
        # "%:" is the digraph spelling of "#": %:include and
        # %:define are directives the compiler honours, so they
        # must enter the exact list (and mismatch it) too.
        dirs = [" ".join(ln.split()) for ln in text.splitlines()
                if ln.lstrip().startswith(("#", "%:"))]
        if dirs != DIRECTIVES[name]:
            fails.append(f"{name}: preprocessor directives {dirs}, "
                         f"want exactly {DIRECTIVES[name]} (no "
                         "unscanned #include, no macro renaming)")
        # No API needed to touch hardware: a pointer cast to a
        # literal address dereferences MMIO directly, e.g.
        # *(volatile unsigned int *)0x11050000U = 1; -- the
        # skeleton has no hex literal, no cast and no *() deref,
        # so any of them is a reviewed change, not a pass.
        if re.search(r"\b0x[0-9a-fA-F]+|\*\s*\(|"
                     r"\(\s*(?:volatile\s+)?(?:unsigned\s+|"
                     r"signed\s+)?(?:char|short|int|long|void|"
                     r"u8|u16|u32|u64)\s*\*\)", text):
            fails.append(f"{name}: hex literal / pointer cast / "
                         "deref-cast (direct MMIO needs no API; "
                         "skeleton must stay a pure refusal)")
        rets = [" ".join(r.split())
                for r in re.findall(r"\breturn\b[^;]*;", text)]
        if rets != RETURNS[name]:
            fails.append(f"{name}: returns {rets}, want exactly "
                         f"{RETURNS[name]} (probe/guard only ever "
                         "refuse; 'return (0);' is a success path)")
        # String/char literals blanked first so "(clk=%d" in the
        # log line is not a call; keywords are not calls either.
        bare = re.sub(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'',
                      '""', text)
        calls = [n for n in re.findall(r"\b([A-Za-z_]\w*)\s*\(",
                                       bare)
                 if n not in ("if", "for", "while", "switch",
                              "sizeof")]
        if calls != CALLS[name]:
            fails.append(f"{name}: calls/declarations {calls}, "
                         f"want exactly {CALLS[name]} (no "
                         "self-declared extern, no unlisted API: "
                         "phys_to_virt/MMIO/IRQ need no listed "
                         "token)")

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
    # 'def_tristate y'/'def_bool y' force the symbol on without
    # the word 'default'; select/imply from a second config in
    # this fragment do the same, and source/rsource/osource/
    # orsource pull in an unscanned fragment that can carry
    # that selector.  None may appear at all.
    if re.search(r"^\s*(default|def_bool|def_tristate|select|"
                 r"imply|source|rsource|osource|orsource)\b",
                 kcfg, re.M):
        fails.append("Kconfig: default/def_*/select/imply/"
                     "source forbidden (symbol must stay "
                     "default n, no unscanned fragment)")
    if len(re.findall(r"^(?:menu)?config\s+\S+", kcfg, re.M)) != 1:
        fails.append("Kconfig: want exactly one config symbol "
                     "(no merging redefinition, no selector)")
    if "If unsure, say N." not in kcfg:
        fails.append("Kconfig: help must say 'If unsure, say N.'")
    # Substring presence is not enough: the pinned line could be
    # commented out while 'obj-y +=' builds the driver (or a
    # foreign object) unconditionally.  Exactly one active
    # line may exist in the fragment, and it is the gated one.
    mk_lines = [ln.strip() for ln in mk.splitlines()
                if ln.strip() and not ln.lstrip().startswith("#")]
    if mk_lines != [f"obj-$({SYM})\t+= mt6899/mt6899-afe.o"]:
        fails.append(f"Makefile: active lines {mk_lines}, want "
                     f"exactly obj-$({SYM}) += mt6899/mt6899-afe.o "
                     "(no obj-y, no foreign object)")

    defconfig = read(root, "arch/arm64/configs/rodin_defconfig",
                     fails)
    # Any other mention (spaced '=', duplicate '=y' after the
    # not-set line, ...) is a failure: exactly the not-set pin.
    sym_lines = [ln.strip() for ln in defconfig.splitlines()
                 if SYM in ln]
    if sym_lines != [f"# {SYM} is not set"]:
        fails.append(f"defconfig: {sym_lines}, want exactly "
                     f"'# {SYM} is not set' -- AFE driver must "
                     "stay off until HW proof + OK")

    # Zero dai-link / forbidden path in the DTS itself (outside
    # comments), independent of the node-status checker.
    dtsdir = root / "arch/arm64/boot/dts/mediatek"
    # Every DTS fragment in the dir, any name, recursively: a
    # 'rodin-evil.dtsi' included from mt6899-rodin.dts must not
    # escape the scan by not matching 'mt6899*'.  Quoted
    # includes must be plain in-dir basenames (so the scan
    # covers them); the only angle include is the pinfunc
    # dt-bindings header.  '/include/' is dtc's other spelling.
    files = sorted(dtsdir.rglob("*.dts")) + \
        sorted(dtsdir.rglob("*.dtsi"))
    if not files:
        fails.append(f"no DTS under {dtsdir}")
    for f in files:
        text = strip_comments(f.read_text(errors="strict"))
        low = text.lower()
        for tok in ("dai-link", "dailink", "dl0", "fs19",
                    "/include/"):
            if tok in low:
                fails.append(f"{f.name}: forbidden token {tok!r} "
                             "(zero dai-link/DL0/FS19xx)")
        if re.search(r"^\s*%:", text, re.M):
            fails.append(f"{f.name}: %: digraph directive "
                         "(# spelled %: still includes/defines; "
                         "unscanned surface)")
        for inc in re.findall(r'^\s*#include\s+(\S+)', text, re.M):
            if inc == "<dt-bindings/pinctrl/mt6899-pinfunc.h>":
                continue
            if not re.fullmatch(r'"[A-Za-z0-9_.-]+\.dtsi?"', inc):
                fails.append(f"{f.name}: #include {inc} -- only "
                             "plain in-dir .dts/.dtsi basenames "
                             "(scanned) or the pinfunc header")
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
