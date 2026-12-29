#!/usr/bin/env python3
"""CCCI diag gate/parser/-EPERM audit (rodin MT6899, 7.3).

Usage: check-rodin-modem-ccci-diag-gate.py [tree-root]
NAO-FLASHABLE, HW=0, disabled fail-closed: source-level only;
authorises no modem boot/reset/write, flash, reboot or UFS.

Pins, all fail-closed:
 - probe() calls the identity/resource/provider gate first
   and the driver return sequence stays exactly
   [-ENODEV x3, ret, -ENODEV] (no bind path, caca-1253);
 - the gate fills a descriptor-only snapshot (compatible,
   available, clocks, power-domains, reg, IRQ cells, sram)
   and mtk_ccci_diag_gate() compares it to the pinned
   inventory; dpmaif (size unknown) always refuses;
 - CCIF IRQ identity is the full <GIC_SPI spi
   IRQ_TYPE_LEVEL_HIGH> triplet (878/879), in driver
   snapshot, header gate and dtsi -- SPI number alone
   (PPI/edge rewrite) refuses;
 - boot/reset/CCCI write are -EPERM by construction in the
   header and the only ops table points at them;
 - the md_state parser is bounded (64 B, capped fields,
   exact grammar) and read-only classification;
 - binding keeps exactly the existing compatibles (none
   invented), status const disabled, no clocks/power-domains
   property; dtsi + rodin.dts nodes stay disabled;
 - config pin lives only in the skeleton fragment (off),
   defconfig/seed carry no assignment, Kconfig stays bool
   with no default/select, WWAN/RMNET fragment stays off;
 - no MMIO/IRQ/clock/regulator/firmware/mailbox token in
   driver or header.
"""
import pathlib
import re
import sys

DRIVER = "drivers/misc/mediatek/ccci/mtk-ccci-mt6899.c"
HEADER = "drivers/misc/mediatek/ccci/mtk-ccci-mt6899.h"
KCONFIG = "drivers/misc/mediatek/ccci/Kconfig.mt6899-ccci"
MAKEFILE = "drivers/misc/mediatek/ccci/Makefile.mt6899-ccci"
FRAGMENT = "arch/arm64/configs/rodin-73-modem-ccci-skeleton.config"
FAILCLOSED = "arch/arm64/configs/rodin-73-modem-failclosed.config"
DEFCONFIG = "arch/arm64/configs/rodin_defconfig"
SEED = "arch/arm64/configs/seed-off.config"
DTSI = "arch/arm64/boot/dts/mediatek/mt6899-modem.dtsi"
RODIN = "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts"
BINDING = ("Documentation/devicetree/bindings/soc/"
           "mediatek,mt6899-ccci.yaml")
PATHS = (DRIVER, HEADER, KCONFIG, MAKEFILE, FRAGMENT,
         FAILCLOSED, DEFCONFIG, SEED, DTSI, RODIN, BINDING)

COMPATS = ("mediatek,ccci_ccif", "mediatek,mddriver",
           "mediatek,dpmaif")
BINDING_COMPATS = ("mediatek,mddriver", "mediatek,ccci_ccif",
                   "mediatek,dpmaif",
                   "mediatek,dpmaif-resv-cache-mem",
                   "mediatek,dpmaif-resv-nocache-mem")
FORBIDDEN = (
    "ioremap", "request_irq", "devm_request", "clk_prepare",
    "clk_enable", "regulator_enable", "request_firmware",
    "mbox_", "rpmsg", "writel", "readl", "writeb", "readb",
    "dma_alloc", "dma_map", "of_reserved_mem",
    "MODULE_DEVICE_TABLE", "MODULE_ALIAS", "MODULE_FIRMWARE",
)
DRIVER_RETURNS = ["-ENODEV", "-ENODEV", "-ENODEV", "ret",
                  "-ENODEV"]
SYMBOL_ASSIGN = re.compile(
    r"^\s*#?\s*CONFIG_MTK_CCCI_MT6899\s*(?:=|is not set\b)",
    flags=re.M)


def strip_comments(text):
    def blank(m):
        return "".join("\n" if c == "\n" else " "
                       for c in m.group(0))
    text = re.sub(r"/\*.*?\*/", blank, text, flags=re.S)
    return re.sub(r"//[^\n]*", blank, text)


def audit_texts(txt):
    """txt: {rel: conteudo} -> erros (vazia = PASS)."""
    err = [f"missing file {rel}" for rel in PATHS
           if rel not in txt]
    if err:
        return err
    drv = strip_comments(txt[DRIVER])
    hdr = strip_comments(txt[HEADER])

    # Driver: returns/ret exact form, no bind path.
    returns = [re.sub(r"\s+", "", e)
               for e in re.findall(r"\breturn\b([^;]*);", drv)]
    if returns != DRIVER_RETURNS:
        err.append(f"driver: returns {returns} != "
                   f"{DRIVER_RETURNS} (bind possivel)")
    if len(re.findall(r"\bret\b", drv)) != 3:
        err.append("driver: ret fora da forma exata (3 usos)")
    got = re.findall(r'\.compatible\s*=\s*"([^"]+)"', drv)
    if tuple(got) != COMPATS:
        err.append(f"driver: of_match {got} != {list(COMPATS)} "
                   "(compatible inventado/ordem quebrada)")
    for compat in COMPATS:
        if drv.count(f'"{compat}"') != 2:
            err.append(f"driver: {compat} esperado 2x "
                       "(of_match + tabela de identidade)")

    # Gate chamado no probe, antes do dev_warn final.
    probe = drv[drv.find("mtk_ccci_mt6899_probe"):]
    call = probe.find("mtk_ccci_gate_providers(&pdev->dev)")
    if call < 0 or "dev_warn" not in probe or \
            call > probe.find("dev_warn"):
        err.append("probe: gate de identidade/recursos nao "
                   "chamado antes de qualquer outra acao")
    for needle in ("mtk_ccci_diag_gate(&snap)",
                   "MTK_CCCI_DIAG_ONLY_OK",
                   "of_device_is_available",
                   "of_device_is_compatible",
                   '"clocks"', '"power-domains"',
                   "snap.num_res", "IORESOURCE_MEM",
                   "snap.num_irqs", '"interrupts"',
                   "snap.irq_type", "snap.irq_trigger",
                   '"mediatek,sram-size"'):
        if needle not in drv:
            err.append(f"driver: gate sem {needle}")
    for op in ("boot", "reset", "write"):
        if f".{op} = mtk_ccci_diag_{op}," not in drv:
            err.append(f"driver: ops.{op} nao aponta p/ "
                       f"mtk_ccci_diag_{op} (-EPERM)")

    # Header: -EPERM x3 exato, parser/gate pinados.
    for fn in ("mtk_ccci_diag_boot", "mtk_ccci_diag_reset",
               "mtk_ccci_diag_write"):
        m = re.search(rf"\b{fn}\s*\([^)]*\)\s*\{{(.*?)\}}",
                      hdr, re.S)
        if not m or "return -EPERM;" not in m.group(1) or \
                re.search(r"return\s+(?!-EPERM;)", m.group(1)):
            err.append(f"header: {fn} nao e -EPERM exato")
    for needle in ("#define MTK_CCCI_DIAG_MAX_INPUT\t\t64U",
                   "#define MTK_CCCI_DIAG_SRAM_SIZE\t\t512U",
                   "#define MTK_CCCI_DIAG_STORM_MILLI\t5000U",
                   "#define MTK_CCCI_DIAG_IRQ_GIC_SPI\t0U",
                   "#define MTK_CCCI_DIAG_IRQ_LEVEL_HIGH\t4U",
                   "s->irq_type[0]", "s->irq_trigger[1]",
                   "MTK_CCCI_DIAG_REFUSE_IDENTITY",
                   "MTK_CCCI_DIAG_REFUSE_DISABLED",
                   "MTK_CCCI_DIAG_REFUSE_RESOURCES",
                   "MTK_CCCI_DIAG_REFUSE_PROVIDERS",
                   "MTK_CCCI_DIAG_ONLY_OK",
                   "md_state=", "ccci_read_fail_milli=",
                   "-E2BIG", "MTK_CCCI_MD_OFF_READ_FAIL"):
        if needle not in hdr:
            err.append(f"header: diag sem {needle!r}")
    if re.search(r"case MTK_CCCI_STAGE_DPMAIF:.*?ONLY_OK",
                 hdr, re.S):
        err.append("header: dpmaif alcanca ONLY_OK com "
                   "tamanho desconhecido (inventado)")

    for rel, code in ((DRIVER, drv), (HEADER, hdr)):
        for tok in FORBIDDEN:
            if re.search(rf"\b{re.escape(tok)}", code):
                err.append(f"{rel}: token de hardware {tok!r} "
                           "no skeleton diag (fail-closed)")

    # Binding: compatibles existentes, disabled-only.
    bind = txt[BINDING]
    seg = bind.split("compatible:", 1)[-1].split("\n  reg:", 1)[0]
    enum = re.findall(r"^\s+- (mediatek,[a-z0-9_-]+)\s*$",
                      seg, re.M)
    if tuple(enum) != BINDING_COMPATS:
        err.append(f"binding: enum {enum} != "
                   f"{list(BINDING_COMPATS)}")
    if not re.search(r"status:\s*\n\s+const: disabled", bind):
        err.append("binding: status nao e const disabled")
    for prop in ("clocks", "power-domains", "memory-region",
                 "firmware-name"):
        if re.search(rf"^  {re.escape(prop)}:", bind, re.M):
            err.append(f"binding: propriedade {prop} arma o "
                       "modem (disabled-only quebrado)")

    # DTS: nos disabled, nenhum okay, dpmaif size 0.
    dtsi = strip_comments(txt[DTSI])
    rodin = strip_comments(txt[RODIN])
    for label in ("mddriver", "ccifdriver", "dpmaif"):
        m = re.search(rf"{label}:\s*{label}@[0-9a-f]+\s*"
                      rf"\{{(.*?)\n\}};", dtsi, re.S)
        if not m or 'status = "disabled";' not in m.group(1) \
                or 'status = "okay"' in m.group(1):
            err.append(f"dtsi: {label} nao disabled exato")
        m = re.search(rf"&{label}\s*\{{([^}}]*)\}}", rodin)
        if not m or 'status = "disabled";' not in m.group(1) \
                or 'status = "okay"' in m.group(1):
            err.append(f"rodin.dts: &{label} nao disabled")
    for spi in (878, 879):
        if f"<GIC_SPI {spi} IRQ_TYPE_LEVEL_HIGH>" \
                not in dtsi:
            err.append(f"dtsi: ccif irq {spi} fora do "
                       "tripleto GIC_SPI/LEVEL_HIGH")
    if "reg = <0 0x10014000 0 0>;" not in dtsi:
        err.append("dtsi: dpmaif reg size != 0 (inventado)")

    # Config: pin off so no fragmento; defconfig/seed limpos.
    if "# CONFIG_MTK_CCCI_MT6899 is not set" not in \
            txt[FRAGMENT] or \
            re.search(r"^CONFIG_MTK_CCCI_MT6899=[ym]",
                      txt[FRAGMENT], re.M):
        err.append("fragmento: pin off MTK_CCCI_MT6899 ausente")
    for rel in (DEFCONFIG, SEED):
        for ln in txt[rel].splitlines():
            if SYMBOL_ASSIGN.match(ln):
                err.append(f"{rel}: MTK_CCCI_MT6899 fora do "
                           f"fragmento: {ln.strip()!r}")
    for sym in ("RMNET", "WWAN", "WWAN_DEBUGFS"):
        if f"# CONFIG_{sym} is not set" not in txt[FAILCLOSED]:
            err.append(f"failclosed: pin off {sym} ausente")
    kcfg = txt[KCONFIG]
    if not re.search(r"config MTK_CCCI_MT6899\s*\n\s*bool\b",
                     kcfg) or re.search(
            r"^\s*(tristate|default|select|imply|def_bool)\b",
            kcfg, re.M):
        err.append("kconfig: MTK_CCCI_MT6899 nao e bool "
                   "sem default/select")
    if "obj-$(CONFIG_MTK_CCCI_MT6899) += mtk-ccci-mt6899.o" \
            not in txt[MAKEFILE]:
        err.append("makefile: objeto fora do simbolo off")
    return err


def collect(root):
    root = pathlib.Path(root)
    return {rel: (root / rel).read_text() for rel in PATHS
            if (root / rel).is_file()}


def main(argv):
    root = pathlib.Path(argv[1]) if len(argv) > 1 else \
        pathlib.Path(__file__).resolve().parents[1]
    errs = audit_texts(collect(root))
    for e in errs:
        print(f"FAIL modem-ccci-diag: {e}")
    if errs:
        return 1
    print("PASS modem-ccci-diag gate identidade/recursos no "
          "probe, boot/reset/write -EPERM, parser md_state "
          "limitado, binding disabled-only sem compatible "
          "novo, pin off no fragmento HW=0 NAO-FLASHABLE")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
