#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Fail-closed checker: MT6899 disp-dsc skeleton (rodin 7.3).

NAO-FLASHABLE.  Validates the real source texts, never a manifest:
DTS node disabled with the exact vendor contract, driver probe
refusing without touching hardware, Kconfig default-n, defconfig
fragment pinning the symbol off.  With --patch, the post-image is
reconstructed in memory (context lines must match the base tree
exactly) so a staging lane can prove its patch before integration;
nothing is applied to disk and no repo code is executed.
"""
import argparse
import pathlib
import re
import sys

DRV = "drivers/gpu/drm/mediatek/mtk_disp_dsc_mt6899.c"
HDR = "drivers/gpu/drm/mediatek/mtk_disp_dsc_mt6899.h"
KCFG = "drivers/gpu/drm/mediatek/Kconfig.mt6899-disp-dsc"
MK = "drivers/gpu/drm/mediatek/Makefile.mt6899-disp-dsc"
DTS = "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts"
FRAG = "arch/arm64/configs/rodin-73-display-touch.config"
DEFCONFIG = "arch/arm64/configs/rodin_defconfig"
FILES = [DRV, HDR, KCFG, MK, DTS, FRAG, DEFCONFIG]
# Lane0439: includes exatos da board, em ordem. Este checker so le
# o texto da board: um #include novo no fim (sub/flip.dtsi, raso ou
# <...>) com &disp_dsc_wrap0 { status = "okay"; } era expandido
# pelo cpp depois do override disabled e passava aqui com o DTB
# okay (provado cpp+dtc). Include legitimo novo entra nesta lista
# no mesmo commit, em aberto -- nunca passa despercebido. Os
# incluidos atuais ficam antes do override, cuja atribuicao
# disabled e a ultima e vence qualquer status deles.
DTS_INCLUDES = [
    "mt6899.dtsi", "mt6899-clocks.dtsi", "mt6899-cmdq-gce.dtsi",
    "mt6899-opp-cpufreq.dtsi", "mt6899-devfreq-dvfsrc.dtsi",
    "mt6899-storage.dtsi", "mt6899-camera.dtsi",
    "mt6899-gpio-eint.dtsi", "mt6899-i2c-spi.dtsi",
    "mt6899-usb.dtsi", "mt6899-fingerprint.dtsi",
    "mt6899-touch-goodix.dtsi", "mt6899-sensors.dtsi",
    "mt6899-charger-battery.dtsi",
    "mt6899-rodin-charger-onda5.dtsi",
    "mt6899-input-haptics.dtsi", "mt6899-audio-codec-amp.dtsi",
    "mt6899-mipi-dphy.dtsi", "mt6899-scp-sensorhub.dtsi",
    "mt6899-scp-rpmsg.dtsi", "mt6899-pinmux.dtsi",
    "mt6899-touch-focaltech.dtsi",
]

FORBIDDEN_DRIVER = [
    "clk_prepare_enable", "clk_enable", "clk_prepare(", "devm_ioremap",
    "ioremap", "of_iomap", "request_irq", "devm_request_irq",
    "request_threaded_irq", "devm_request_threaded_irq",
    "writel", "writew", "writeb", "writeq",
    "writel_relaxed", "writew_relaxed", "writeb_relaxed",
    "writeq_relaxed", "regmap_write", "regmap_update_bits",
    "phy_power_on", "pm_runtime_get", "pm_runtime_resume",
]


def strip_c_comments_and_strings(text, strings=True):
    """Blank /* */, // and "..." so substring pins see code only.

    A pin satisfied inside a comment or string literal is not a
    gate: the 3ad86e2 driver passed this checker with its only
    well-formed contract_valid() call inside a comment and a
    3-argument call in real code.
    """
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    text = re.sub(r"//[^\n]*", " ", text)
    if strings:
        text = re.sub(r'"(?:\\.|[^"\\])*"', '""', text)
    return text


def apply_patch(base, patch_text):
    """Return post-image dict; raise ValueError on context mismatch."""
    texts = dict(base)
    lines = patch_text.splitlines()
    i = 0
    while i < len(lines):
        if not lines[i].startswith("diff --git "):
            i += 1
            continue
        m = re.match(r"diff --git a/(\S+) b/(\S+)", lines[i])
        if not m or m.group(1) != m.group(2):
            raise ValueError(f"bad diff header: {lines[i]}")
        path = m.group(1)
        i += 1
        new_file = False
        while i < len(lines) and not lines[i].startswith("@@ "):
            if lines[i].startswith("new file"):
                new_file = True
            i += 1
        src = [] if new_file else texts.get(path, "").splitlines()
        out, pos = [], 0
        while i < len(lines) and lines[i].startswith("@@ "):
            hm = re.match(r"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@",
                          lines[i])
            if not hm:
                raise ValueError(f"bad hunk header: {lines[i]}")
            start = int(hm.group(1))
            old_n = int(hm.group(2) or 1)
            new_n = int(hm.group(4) or 1)
            keep = (start - 1) if old_n else start
            if keep < pos:
                raise ValueError(f"{path}: overlapping hunks")
            out.extend(src[pos:keep])
            pos = keep
            i += 1
            seen_old = seen_new = 0
            while i < len(lines) and lines[i][:1] in " +-":
                tag, body = lines[i][0], lines[i][1:]
                if tag in " -":
                    if pos >= len(src) or src[pos] != body:
                        raise ValueError(
                            f"{path}: context mismatch at base line "
                            f"{pos + 1}: {body!r}")
                    pos += 1
                    seen_old += 1
                if tag in " +":
                    out.append(body)
                    seen_new += 1
                i += 1
            if seen_old != old_n or seen_new != new_n:
                raise ValueError(
                    f"{path}: hunk counts {seen_old}/{seen_new} "
                    f"!= header {old_n}/{new_n}")
        out.extend(src[pos:])
        texts[path] = "\n".join(out) + "\n"
    return texts


def validate(texts):
    """Return list of violations (empty == pass)."""
    err = []

    def need(cond, msg):
        if not cond:
            err.append(msg)

    for f in FILES:
        need(bool(texts.get(f)), f"missing {f}")
    if err:
        return err
    drv, hdr, kcfg, mk = texts[DRV], texts[HDR], texts[KCFG], texts[MK]
    dts, frag, defc = texts[DTS], texts[FRAG], texts[DEFCONFIG]
    drv_code = strip_c_comments_and_strings(drv)
    hdr_code = strip_c_comments_and_strings(hdr)
    dts_code = strip_c_comments_and_strings(dts, strings=False)

    # DTS: exactly one DSC node, disabled, exact vendor contract.
    need(dts_code.count('compatible = "mediatek,mt6899-disp-dsc"') == 1,
         "DTS must have exactly one mt6899-disp-dsc compatible")
    node = re.search(
        r"disp_dsc_wrap0: disp1-dsc-wrap0@14206000 \{(.*?)\n\t\t\};",
        dts_code, re.S)
    need(node is not None, "DTS disp_dsc_wrap0 node not found")
    if node:
        body = node.group(1)
        for pin in ['reg = <0 0x14206000 0 0x1000>;',
                    'interrupts = <GIC_SPI 481 IRQ_TYPE_LEVEL_HIGH>;',
                    'clocks = <&dispsys1_config_clk 21>;',
                    'status = "disabled";']:
            need(pin in body, f"DTS DSC node missing {pin}")
        need('"okay"' not in body and '"ok"' not in body,
             "DTS DSC node must stay disabled")
        need(body.count("status =") == 1
             and "/delete-property/" not in body,
             "DTS DSC node must have exactly one status assignment")
    # The board file re-disables the node by label after the last
    # include (&disp_dsc_wrap0 { status = ...; }); in the expanded
    # tree that last assignment wins over the definition above, so
    # an unchecked override is a fail-open flip: status="okay" (or
    # "ok", or /delete-property/ status, which defaults to enabled)
    # there enables the DSC while the definition stays disabled.
    # Pin exactly one override, disabled, single status, and no
    # second definition of the unit address that could re-enable
    # it by path.
    need(dts_code.count("disp1-dsc-wrap0@14206000") == 1,
         "DTS must define disp1-dsc-wrap0@14206000 exactly once")
    overrides = re.findall(r"&disp_dsc_wrap0\s*\{(.*?)\};",
                           dts_code, re.S)
    need(len(overrides) == 1,
         "DTS must have exactly one &disp_dsc_wrap0 override")
    for body in overrides:
        need('status = "disabled";' in body
             and '"okay"' not in body and '"ok"' not in body
             and body.count("status =") == 1
             and "/delete-property/" not in body,
             "DTS &disp_dsc_wrap0 override must stay disabled")
    # Lane0439: censo exato de includes (ver DTS_INCLUDES) e nenhum
    # include depois do override -- include pos-override e a via de
    # flip que este checker nao le; mover um include conhecido p/
    # depois do override idem, pois o texto incluido nao e lido.
    includes = [(m.start(), m.group(1)) for m in re.finditer(
        r'(?m)^\s*(?:#\s*include|/include/)\s*(.+?)\s*$', dts_code)]
    need([alvo for _, alvo in includes]
         == [f'"{name}"' for name in DTS_INCLUDES],
         "DTS includes must be exactly DTS_INCLUDES, in order "
         "(unread include can flip disp_dsc_wrap0 after the "
         "disabled override)")
    override_at = dts_code.find("&disp_dsc_wrap0")
    need(override_at >= 0
         and all(pos < override_at for pos, _ in includes),
         "DTS must not include anything after the "
         "&disp_dsc_wrap0 disabled override")

    # Driver: refuses, never touches hardware.
    need('.compatible = "mediatek,mt6899-disp-dsc"' in drv,
         "driver compatible missing")
    need(drv_code.count("return -ENODEV;") >= 3,
         "probe must refuse with -ENODEV on every path")
    need(".measured = false" in drv_code,
         "DSC params must ship unmeasured")
    need("measured = true" not in drv_code,
         "DSC params must not be marked measured anywhere in code")
    need("mtk_disp_dsc_mt6899_params_valid(params)" in drv_code,
         "probe must gate on params_valid")
    need(re.search(r"contract_valid\(reg_start, reg_size, irq,",
                   drv_code) is not None,
         "probe must call contract_valid(reg_start, reg_size, irq, ...)")
    need("if (irq < 0)" in drv_code and "return irq;" in drv_code,
         "probe must propagate platform_get_irq() errors (defer)")
    need("if (IS_ERR(clk))" in drv_code
         and "return PTR_ERR(clk);" in drv_code,
         "probe must propagate devm_clk_get() errors (defer)")
    need("(u32)res->start" not in drv_code
         and "(u32)resource_size(res)" not in drv_code,
         "probe must not truncate the reg resource to u32 (alias)")
    for bad in FORBIDDEN_DRIVER:
        need(bad not in drv_code, f"driver must not call {bad}")
    need("NAO-FLASHABLE" in drv and "NAO-FLASHABLE" in hdr,
         "NAO-FLASHABLE marker missing")

    # Header gates: exact contract + unmeasured tuple refused.
    for pin in ["MT6899_DISP_DSC_REG_BASE\t0x14206000",
                "MT6899_DISP_DSC_REG_SIZE\t0x1000",
                "MT6899_DISP_DSC_IRQ_SPI\t\t481",
                "if (!p || !p->measured)",
                "contract_valid(u64 reg_base, u64 reg_size",
                "MT6899_DISP_DSC_PANEL_WIDTH % p->slice_width"]:
        need(pin in hdr_code, f"header missing {pin!r}")
    need("slice_width * p->slice_count" not in hdr_code
         and "slice_count * p->slice_width" not in hdr_code,
         "params_valid must use the division form, not a u32 product")

    # Kconfig/Makefile/defconfig: default-n, pinned off.
    need("config DRM_MEDIATEK_DISP_DSC_MT6899" in kcfg,
         "Kconfig symbol missing")
    need(not re.search(r"^\s*default\s+y", kcfg, re.M),
         "Kconfig must not default y")
    need("obj-$(CONFIG_DRM_MEDIATEK_DISP_DSC_MT6899) += "
         "mtk_disp_dsc_mt6899.o" in mk, "Makefile fragment wrong")
    # The pinned line above is not a gate if a second assignment
    # builds the object anyway: obj-y/obj-m (or obj-$(OTHER), or a
    # variable/composite naming the object) links the skeleton in
    # even with the symbol pinned off.  Exactly one non-comment
    # mention of the object and exactly one obj-* assignment may
    # exist in the fragment, and it must be the pinned line.
    mk_code = re.sub(r"#.*", "", mk)
    need(mk_code.count("mtk_disp_dsc_mt6899") == 1
         and len(re.findall(r"(?m)^\s*obj-", mk_code)) == 1,
         "Makefile fragment must build the DSC object exactly once, "
         "only via CONFIG_DRM_MEDIATEK_DISP_DSC_MT6899")
    need("# CONFIG_DRM_MEDIATEK_DISP_DSC_MT6899 is not set" in frag,
         "display fragment must pin symbol not set")
    need(not re.search(r"^CONFIG_DRM_MEDIATEK_DISP_DSC_MT6899=[ym]",
                       frag + defc, re.M),
         "symbol must not be enabled in fragment/defconfig")
    return err


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=".")
    ap.add_argument("--patch")
    args = ap.parse_args()
    root = pathlib.Path(args.repo)
    base = {}
    for f in FILES:
        p = root / f
        base[f] = p.read_text(encoding="utf-8", errors="strict") if p.exists() else ""
    texts = base
    if args.patch:
        try:
            texts = apply_patch(
                base, pathlib.Path(args.patch).read_text(encoding="utf-8", errors="strict"))
        except ValueError as e:
            print(f"FAIL patch: {e}")
            return 1
    errors = validate(texts)
    for e in errors:
        print(f"FAIL {e}")
    if errors:
        return 1
    print("PASS disp-dsc mt6899 fail-closed (disabled, probe refuses, "
          "params unmeasured, NAO-FLASHABLE)")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, UnicodeDecodeError) as exc:
        print(f"FAIL: entrada ilegivel/nao-UTF8 (fail-closed): {exc}")
        sys.exit(1)
