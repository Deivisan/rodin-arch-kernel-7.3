#!/usr/bin/env python3
"""Fail-closed guard: MT6899 DSI skeleton (rodin 7.3, Onda2/3).

Verifica, sem compilar kernel nem tocar HW:
 1. driver_data validado (mtk_dsi_mt6899_data_valid) ANTES de
    qualquer devm_clk_get/devm_phy_get/platform_get_resource;
 2. probe termina recusando (-ENODEV) e nao escreve registrador,
    nao habilita clock/PHY, nao pede IRQ/regulator/gpio;
 3. offsets vendor exatos, alinhados, dentro do bloco 0x1000,
    static_asserts de stride presentes;
 4. se DTS/defconfig existirem na raiz: dsi@1420a000 disabled e
    CONFIG_DRM_MEDIATEK_DSI_MT6899 not set (nunca =y/=m).

Exit 0 PASS, 1 violacao, 2 entrada ilegivel (fail-closed).
Uso: check-rodin-dsi-mt6899-failclosed.py [--root DIR]
NAO-FLASHABLE, HW=0: este checker nao autoriza nada.
"""
import re
import sys
from pathlib import Path

DRV = "drivers/gpu/drm/mediatek"
EXPECTED_OFFSETS = {
    "MT6899_DSI_REG_CMDQ0": 0xD00, "MT6899_DSI_REG_CMDQ1": 0xD04,
    "MT6899_DSI_REG_VM_CMD_CON": 0x200,
    "MT6899_DSI_REG_VM_CMD_DATA0": 0x208,
    "MT6899_DSI_REG_VM_CMD_DATA10": 0x218,
    "MT6899_DSI_REG_VM_CMD_DATA20": 0x228,
    "MT6899_DSI_REG_VM_CMD_DATA30": 0x238,
    "MT6899_DSI_REG_BASE": 0x1420A000, "MT6899_DSI_REG_SIZE": 0x1000,
}
FORBIDDEN = ("writel", "writeb", "writew", "ioremap", "clk_prepare",
             "clk_enable", "clk_set_rate", "phy_init", "phy_power_on",
             "phy_configure", "regulator_", "request_irq",
             "devm_request_irq", "pm_runtime", "reset_control_",
             "mipi_dsi_", "EXPORT_SYMBOL", "devm_clk_get_optional",
             "devm_phy_optional_get", "gpio_")


def check(root: Path):
    try:
        c = (root / DRV / "mtk_dsi_mt6899.c").read_text()
        h = (root / DRV / "mtk_dsi_mt6899.h").read_text()
    except OSError as e:
        return [f"ilegivel: {e}"]
    dts = root / "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts"
    cfgs = {}
    for cfg in ("arch/arm64/configs/rodin_defconfig",
                "arch/arm64/configs/rodin-73-display-touch.config"):
        p = root / cfg
        if p.exists():
            cfgs[cfg] = p.read_text()
    return check_texts(c, h, dts.read_text() if dts.exists() else None, cfgs)


def check_texts(c, h, dts_text=None, cfg_texts=None):
    """Pure core (mutation-testable in memory, no filesystem)."""
    errs = []

    offs = {m.group(1): int(m.group(2), 16) for m in re.finditer(
        r"#define (MT6899_DSI_REG_\w+)\s+(0x[0-9a-fA-F]+)", h)}
    if offs != EXPECTED_OFFSETS:
        errs.append(f"offsets != vendor exato: {offs}")
    for name, val in EXPECTED_OFFSETS.items():
        if name.endswith(("_BASE", "_SIZE")):
            continue
        if val % 4 or val + 4 > EXPECTED_OFFSETS["MT6899_DSI_REG_SIZE"]:
            errs.append(f"{name} desalinhado/fora do bloco")

    # Validador puro presente e completo no header.
    for needle in ("mtk_dsi_mt6899_data_valid", "mtk_dsi_mt6899_offset_valid",
                   "d->buffer_unit != 32", "d->sram_unit != 32",
                   "d->urgent_lo_fifo_us >= d->urgent_hi_fifo_us",
                   "d->max_vfp != 0x7ffe", "d->bubble_rate != 115",
                   "!d->require_phy_reset", "i * 0x10"):
        if needle not in h:
            errs.append(f"header sem {needle!r}")

    # Validacao antes de adquirir recurso/clock/PHY; recusa final.
    pos_valid = c.find("mtk_dsi_mt6899_data_valid(dsi->data)")
    if pos_valid < 0:
        errs.append("probe nao chama mtk_dsi_mt6899_data_valid")
    else:
        for later in ("platform_get_resource", "platform_get_irq",
                      "devm_clk_get", "devm_phy_get"):
            p = c.find(later)
            if 0 <= p < pos_valid:
                errs.append(f"{later} antes da validacao do driver_data")
    if "return -ENODEV;" not in c:
        errs.append("probe sem recusa final -ENODEV")
    if c.count("static_assert(") < 8:
        errs.append(f"static_asserts insuficientes: {c.count('static_assert(')} < 8")
    for bad in FORBIDDEN:
        if bad in c:
            errs.append(f"driver contem proibido {bad!r}")
    for name in ("engine", "digital", "hs"):
        if f'devm_clk_get(dev, "{name}")' not in c:
            errs.append(f"clock {name} nao-obrigatorio/ausente")
    if 'devm_phy_get(dev, "dphy")' not in c:
        errs.append("phy dphy nao-obrigatorio/ausente")
    if '"mediatek,mt6899-dsi"' not in c:
        errs.append("compatible ausente")

    # DTS/defconfig quando presentes (arvore real ou mutacao).
    if dts_text is not None:
        t = re.sub(r"/\*.*?\*/", "", dts_text, flags=re.S)
        m = re.search(r"dsi@1420a000\s*\{(.*?)\n\t\t\};", t, re.S)
        if not m:
            errs.append("DTS sem bloco dsi@1420a000")
        elif 'status = "disabled";' not in m.group(1):
            errs.append('DTS dsi@1420a000 sem status = "disabled"')
        if m and 'status = "okay"' in m.group(1):
            errs.append('DTS dsi@1420a000 com status = "okay"')
    for cfg, t in (cfg_texts or {}).items():
        if re.search(r"^CONFIG_DRM_MEDIATEK_DSI_MT6899=[ym]", t, re.M):
            errs.append(f"{cfg}: DSI_MT6899 ligado (=y/=m)")
        if "# CONFIG_DRM_MEDIATEK_DSI_MT6899 is not set" not in t:
            errs.append(f"{cfg}: sem pin explicito not-set do DSI")
    return errs


def main(argv):
    root = Path(".")
    if "--root" in argv:
        root = Path(argv[argv.index("--root") + 1])
    errs = check(root)
    if errs:
        print("FAIL check-rodin-dsi-mt6899-failclosed")
        for e in errs:
            print(" -", e)
        return 2 if any(e.startswith("ilegivel") for e in errs) else 1
    print("PASS check-rodin-dsi-mt6899-failclosed (disabled, HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
