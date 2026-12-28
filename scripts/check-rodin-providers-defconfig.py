#!/usr/bin/env python3
"""Providers clk/pinctrl/iommu/phy/pmdomain/reset fail-closed (F7+L8).

NAO-FLASHABLE, HW=0. Furo na base 895d88a: o .config resolvido
(allowlist) ligava 108 COMMON_CLK_* e 24 PINCTRL_* de outro SoC
(MTK MT2712..MT8516 + RP1, default ARCH_MEDIATEK) e COMMON_CLK_PWM=y
(pwm-clock sem no no DTS; doc/mini-build diziam off, BANNED nao
cobria, checker PWM exigia =y) sem pin nenhum -- so MT6899 tem no.
IOMMU ja tinha censo (lane1878); aqui os tres viram censo fechado:

- defconfig + seed-off: COMMON_CLK_MT6899=y e PINCTRL_MT6899=y 1x,
  todo pin clk/pinctrl/iommu "# CONFIG_X is not set" exatamente 1x;
- fragmentos clk-ext/pinctrl-gpio/iommu-ext espelham os pins da
  familia (clk-ext e novo: clk era o unico sem terceiro espelho);
- qualquer config/fragmento: simbolo COMMON_CLK_*/PINCTRL_*/*IOMMU*/
  *SMMU*/DART/IPMMU ligado fora de {MT6899=y} ou pin fora do censo
  = FAIL (simbolo novo nao entra calado); duplicado = FAIL;
  MT6899 clk/pinctrl =m/=n em fragmento/allowlist tambem
  = FAIL (built-in nao rebaixa por merge last-wins);
- allowlist do resolvido: ligado da familia so MT6899 + infra
  promptless (COMMON_CLK_MEDIATEK[_FHCTL], PINCTRL_MTK*) + core
  IOMMU selecionado sem driver (excecao ja registrada no mini-build:
  IOMMU_SUPPORT/DMA/... promptless; driver estrangeiro segue off);
- wiring proprio 1x no mini-build (orfo = FAIL).
- L8 (#23): phy/pmdomain/reset/eint fora do censo F7 -- estado exato
  nos espelhos (PHY_MTK_XSPHY/TPHY=y upstream, PCIE/MIPI_DSI=m,
  esqueletos MT6899 PHY/IOMMU/SCPSYS_PM_DOMAINS off, RESET_GPIO=m,
  EINT_MTK_MT6899=y), allowlist exata (MTK_SCPSYS/MTK_MFG_PM_DOMAIN=y
  resolvidos sem pin no defconfig: default upstream, no disabled --
  flip some/aparece = FAIL) e fragmento nao liga esqueleto MT6899
  nem SCPSYS_PM_DOMAINS (compile-only e via .o explicito no CI).
Arquivo ausente/vazio = FAIL, nunca skip.
Uso: check-rodin-providers-defconfig.py [--root <repo-root>]
"""
import argparse
import re
import sys
from pathlib import Path

CLK_PINS = (
    "COMMON_CLK_SCMI", "COMMON_CLK_SCPI", "COMMON_CLK_CS2000_CP",
    "COMMON_CLK_RS9_PCIE", "COMMON_CLK_VC3", "COMMON_CLK_VC5",
    "COMMON_CLK_XLNX_CLKWZRD", "COMMON_CLK_MT2712", "COMMON_CLK_MT6765",
    "COMMON_CLK_MT6779", "COMMON_CLK_MT6795", "COMMON_CLK_MT6795_MFGCFG",
    "COMMON_CLK_MT6795_MMSYS", "COMMON_CLK_MT6795_VDECSYS",
    "COMMON_CLK_MT6795_VENCSYS", "COMMON_CLK_MT6797", "COMMON_CLK_MT7622",
    "COMMON_CLK_MT7981", "COMMON_CLK_MT7981_ETHSYS", "COMMON_CLK_MT7986",
    "COMMON_CLK_MT7986_ETHSYS", "COMMON_CLK_MT7988", "COMMON_CLK_MT8167",
    "COMMON_CLK_MT8167_AUDSYS", "COMMON_CLK_MT8167_IMGSYS",
    "COMMON_CLK_MT8167_MFGCFG", "COMMON_CLK_MT8167_MMSYS",
    "COMMON_CLK_MT8167_VDECSYS", "COMMON_CLK_MT8173",
    "COMMON_CLK_MT8173_IMGSYS", "COMMON_CLK_MT8173_MMSYS",
    "COMMON_CLK_MT8173_VDECSYS", "COMMON_CLK_MT8173_VENCSYS",
    "COMMON_CLK_MT8183", "COMMON_CLK_MT8183_AUDIOSYS",
    "COMMON_CLK_MT8183_CAMSYS", "COMMON_CLK_MT8183_IMGSYS",
    "COMMON_CLK_MT8183_IPU_ADL", "COMMON_CLK_MT8183_IPU_CONN",
    "COMMON_CLK_MT8183_IPU_CORE0", "COMMON_CLK_MT8183_IPU_CORE1",
    "COMMON_CLK_MT8183_MFGCFG", "COMMON_CLK_MT8183_MMSYS",
    "COMMON_CLK_MT8183_VDECSYS", "COMMON_CLK_MT8183_VENCSYS",
    "COMMON_CLK_MT8186", "COMMON_CLK_MT8186_CAMSYS",
    "COMMON_CLK_MT8186_IMGSYS", "COMMON_CLK_MT8186_IMP_IIC_WRAP",
    "COMMON_CLK_MT8186_IPESYS", "COMMON_CLK_MT8186_MCUSYS",
    "COMMON_CLK_MT8186_MDPSYS", "COMMON_CLK_MT8186_MFGCFG",
    "COMMON_CLK_MT8186_MMSYS", "COMMON_CLK_MT8186_VDECSYS",
    "COMMON_CLK_MT8186_VENCSYS", "COMMON_CLK_MT8186_WPESYS",
    "COMMON_CLK_MT8188", "COMMON_CLK_MT8188_ADSP_AUDIO26M",
    "COMMON_CLK_MT8188_CAMSYS", "COMMON_CLK_MT8188_IMGSYS",
    "COMMON_CLK_MT8188_IMP_IIC_WRAP", "COMMON_CLK_MT8188_IPESYS",
    "COMMON_CLK_MT8188_MFGCFG", "COMMON_CLK_MT8188_VDECSYS",
    "COMMON_CLK_MT8188_VDOSYS", "COMMON_CLK_MT8188_VENCSYS",
    "COMMON_CLK_MT8188_VPPSYS", "COMMON_CLK_MT8188_WPESYS",
    "COMMON_CLK_MT8192", "COMMON_CLK_MT8192_AUDSYS",
    "COMMON_CLK_MT8192_CAMSYS", "COMMON_CLK_MT8192_IMGSYS",
    "COMMON_CLK_MT8192_IMP_IIC_WRAP", "COMMON_CLK_MT8192_IPESYS",
    "COMMON_CLK_MT8192_MDPSYS", "COMMON_CLK_MT8192_MFGCFG",
    "COMMON_CLK_MT8192_MMSYS", "COMMON_CLK_MT8192_MSDC",
    "COMMON_CLK_MT8192_SCP_ADSP", "COMMON_CLK_MT8192_VDECSYS",
    "COMMON_CLK_MT8192_VENCSYS", "COMMON_CLK_MT8195",
    "COMMON_CLK_MT8195_APUSYS", "COMMON_CLK_MT8195_CAMSYS",
    "COMMON_CLK_MT8195_IMGSYS", "COMMON_CLK_MT8195_IMP_IIC_WRAP",
    "COMMON_CLK_MT8195_IPESYS", "COMMON_CLK_MT8195_MFGCFG",
    "COMMON_CLK_MT8195_SCP_ADSP", "COMMON_CLK_MT8195_VDECSYS",
    "COMMON_CLK_MT8195_VDOSYS", "COMMON_CLK_MT8195_VENCSYS",
    "COMMON_CLK_MT8195_VPPSYS", "COMMON_CLK_MT8195_WPESYS",
    "COMMON_CLK_MT8196", "COMMON_CLK_MT8196_IMP_IIC_WRAP",
    "COMMON_CLK_MT8196_MCUSYS", "COMMON_CLK_MT8196_MDPSYS",
    "COMMON_CLK_MT8196_MFGCFG", "COMMON_CLK_MT8196_MMSYS",
    "COMMON_CLK_MT8196_PEXTPSYS", "COMMON_CLK_MT8196_UFSSYS",
    "COMMON_CLK_MT8196_VDECSYS", "COMMON_CLK_MT8196_VENCSYS",
    "COMMON_CLK_MT8365", "COMMON_CLK_MT8365_APU", "COMMON_CLK_MT8365_CAM",
    "COMMON_CLK_MT8365_MFG", "COMMON_CLK_MT8365_MMSYS",
    "COMMON_CLK_MT8365_VDEC", "COMMON_CLK_MT8365_VENC", "COMMON_CLK_MT8516",
    "COMMON_CLK_PWM", "COMMON_CLK_RP1",
)
PIN_PINS = (
    "PINCTRL_MCP23S08", "PINCTRL_SINGLE", "PINCTRL_SX150X",
    "PINCTRL_MT2712", "PINCTRL_MT6765", "PINCTRL_MT6779", "PINCTRL_MT6795",
    "PINCTRL_MT6797", "PINCTRL_MT6858", "PINCTRL_MT6878", "PINCTRL_MT6893",
    "PINCTRL_MT7622", "PINCTRL_MT7981", "PINCTRL_MT7986", "PINCTRL_MT7988",
    "PINCTRL_MT8167", "PINCTRL_MT8173", "PINCTRL_MT8183", "PINCTRL_MT8186",
    "PINCTRL_MT8188", "PINCTRL_MT8189", "PINCTRL_MT8192", "PINCTRL_MT8195",
    "PINCTRL_MT8196", "PINCTRL_MT8365", "PINCTRL_MT8516", "PINCTRL_RP1",
)
IOMMU_PINS = (
    "ARM_SMMU", "ARM_SMMU_V3", "ARM_SMMU_V3_PMU", "ARM_SMMU_V3_SVA",
    "ARM_SMMU_QCOM", "ARM_SMMU_DISABLE_BYPASS_BY_DEFAULT", "QCOM_IOMMU",
    "MSM_IOMMU", "EXYNOS_IOMMU", "ROCKCHIP_IOMMU", "SUN50I_IOMMU",
    "OMAP_IOMMU", "TEGRA_IOMMU_SMMU", "SPRD_IOMMU", "IPMMU_VMSA",
    "APPLE_DART", "MTK_IOMMU", "MTK_SMI",
    "MTK_MT6899_IOMMU_SMI", "IOMMU_SUPPORT", "IOMMU_DMA",
    "IOMMU_DEFAULT_DMA_STRICT", "IOMMU_DEFAULT_DMA_LAZY",
    "IOMMU_DEFAULT_PASSTHROUGH", "IOMMU_DEBUGFS", "IOMMU_IO_PGTABLE_LPAE",
    "IOMMU_SVA", "IOMMUFD",
)

ALL_PINS = CLK_PINS + PIN_PINS + IOMMU_PINS
ALLOW_ON = {"COMMON_CLK_MT6899": "y", "PINCTRL_MT6899": "y"}
RESOLVED_ALLOW = frozenset(ALLOW_ON) | {
    "COMMON_CLK_MEDIATEK", "COMMON_CLK_MEDIATEK_FHCTL",
    "PINCTRL_MTK", "PINCTRL_MTK_MOORE", "PINCTRL_MTK_PARIS",
    "PINCTRL_MTK_V2",
    # core IOMMU promptless selecionado, sem driver (mini-build loop)
    "IOMMU_API", "IOMMU_SUPPORT", "IOMMU_DMA", "IOMMU_IOVA",
    "IOMMU_IO_PGTABLE", "IOMMU_IO_PGTABLE_LPAE",
    "IOMMU_DEFAULT_DMA_STRICT", "IRQ_MSI_IOMMU", "OF_IOMMU",
}
MIRRORS = ("arch/arm64/configs/rodin_defconfig",
           "arch/arm64/configs/seed-off.config")
FRAGMENTS = {
    "arch/arm64/configs/rodin-73-clk-ext.config": CLK_PINS,
    "arch/arm64/configs/rodin-73-pinctrl-gpio.config": PIN_PINS,
    "arch/arm64/configs/rodin-73-iommu-ext.config": IOMMU_PINS,
}
# L8: estado exato phy/pmdomain/reset/eint (espelhos identicos).
EXACT_ON = {"PHY_MTK_XSPHY": "y", "PHY_MTK_TPHY": "y",
            "PHY_MTK_PCIE": "m", "PHY_MTK_MIPI_DSI": "m",
            "RESET_GPIO": "m", "EINT_MTK_MT6899": "y"}
EXACT_OFF = ("PHY_MTK_XSPHY_MT6899", "PHY_MTK_MIPI_DPHY_MT6899",
             "PHY_MTK_UFS", "PHY_MTK_HDMI", "PHY_MTK_DP",
             "MTK_SCPSYS_PM_DOMAINS")
# Resolvido sem pin: default/select upstream liga o driver generico
# (no DTS disabled); travar exato p/ mudanca nao passar calada.
RESOLVED_EXACT = {"MTK_SCPSYS": "y", "MTK_MFG_PM_DOMAIN": "y",
                  "EINT_MTK_MT6899": "y", "RESET_GPIO": "m",
                  "PHY_MTK_XSPHY": "y", "PHY_MTK_TPHY": "y",
                  "PHY_MTK_PCIE": "m", "PHY_MTK_MIPI_DSI": "m"}
ALLOWLIST = "scripts/ci/resolved-config-allowlist.txt"
WIRING = ('python3 "$ROOT/scripts/check-rodin-providers-defconfig.py" '
          '--root "$ROOT"')
RE_ON = re.compile(r"^CONFIG_([A-Z0-9_]+)=(.+)$")
RE_PIN = re.compile(r"^# CONFIG_([A-Z0-9_]+) is not set$")
RE_FAMILY = re.compile(r"^(COMMON_CLK_|PINCTRL_)|IOMMU|SMMU|DART|IPMMU")


def parse(root, rel, erros):
    path = root / rel
    if not path.is_file() or path.stat().st_size == 0:
        erros.append(f"{rel}: ausente/vazio")
        return {}, []
    on, pins = {}, []
    for linha in path.read_text(encoding="utf-8").splitlines():
        m = RE_ON.match(linha)
        if m:
            on.setdefault(m.group(1), []).append(m.group(2))
            continue
        m = RE_PIN.match(linha)
        if m:
            pins.append(m.group(1))
    return on, pins


def census(rel, on, pins, erros):
    for sym, vals in sorted(on.items()):
        if not RE_FAMILY.search(sym):
            continue
        if len(vals) != 1:
            erros.append(f"{rel}: CONFIG_{sym} duplicado {vals}")
        if sym in ALLOW_ON:
            # MT6899 clk/pinctrl sao built-in (=y) em qualquer
            # arquivo: =m/=n num fragmento nao-espelho merged por
            # ultimo rebaixava o provider p/ modulo/off sem FAIL
            # (census so reprovava simbolo fora do ALLOW_ON).
            if vals != [ALLOW_ON[sym]]:
                erros.append(f"{rel}: CONFIG_{sym}={vals} != "
                             f"[{ALLOW_ON[sym]}] exato (provider "
                             "built-in, fragmento nao rebaixa)")
        else:
            erros.append(f"{rel}: provider ligado fora do censo: "
                         f"CONFIG_{sym}={vals}")
    for sym in sorted(set(pins)):
        if RE_FAMILY.search(sym) and sym not in ALL_PINS:
            erros.append(f"{rel}: pin fora do censo: CONFIG_{sym}")
        if RE_FAMILY.search(sym) and pins.count(sym) != 1:
            erros.append(f"{rel}: pin CONFIG_{sym} x{pins.count(sym)}")


def check_pins(rel, on, pins, expected, erros):
    for sym in expected:
        if sym in on:
            erros.append(f"{rel}: CONFIG_{sym}={on[sym]} ligado")
        if pins.count(sym) != 1:
            erros.append(f"{rel}: pin CONFIG_{sym} x{pins.count(sym)}, "
                         "esperado 1")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    root = Path(ap.parse_args().root)
    erros = []
    for rel in MIRRORS:
        on, pins = parse(root, rel, erros)
        check_pins(rel, on, pins, ALL_PINS, erros)
        for sym, val in ALLOW_ON.items():
            if on.get(sym) != [val]:
                erros.append(f"{rel}: CONFIG_{sym}={val} != 1x exato "
                             f"({on.get(sym)})")
        census(rel, on, pins, erros)
        for sym, val in EXACT_ON.items():
            if on.get(sym) != [val]:
                erros.append(f"{rel}: CONFIG_{sym}={val} exato L8 "
                             f"({on.get(sym)})")
        check_pins(rel, on, pins, EXACT_OFF, erros)
    cfgdir = root / "arch/arm64/configs"
    frags = sorted(cfgdir.glob("*.config")) if cfgdir.is_dir() else []
    if not frags:
        erros.append("arch/arm64/configs/*.config ausente/vazio")
    for frag in frags:
        rel = f"arch/arm64/configs/{frag.name}"
        on, pins = parse(root, rel, erros)
        census(rel, on, pins, erros)
        for sym in EXACT_OFF:
            if sym in on:
                erros.append(f"{rel}: esqueleto provider ligado em "
                             f"fragmento CONFIG_{sym}={on[sym]} (L8)")
        if rel in FRAGMENTS:
            check_pins(rel, on, pins, FRAGMENTS[rel], erros)
    for rel in FRAGMENTS:
        if not (root / rel).is_file():
            erros.append(f"{rel}: fragmento espelho ausente")
    on, pins = parse(root, ALLOWLIST, erros)
    for sym, vals in sorted(on.items()):
        if sym in ALLOW_ON and vals != [ALLOW_ON[sym]]:
            erros.append(f"{ALLOWLIST}: CONFIG_{sym}={vals} != "
                         f"[{ALLOW_ON[sym]}] exato (resolvido "
                         "built-in)")
        if RE_FAMILY.search(sym) and sym not in RESOLVED_ALLOW:
            erros.append(f"{ALLOWLIST}: provider estrangeiro resolvido "
                         f"CONFIG_{sym}={vals} (regenerar allowlist)")
    for sym, val in RESOLVED_EXACT.items():
        if on.get(sym) != [val]:
            erros.append(f"{ALLOWLIST}: CONFIG_{sym}={val} exato L8 "
                         f"({on.get(sym)})")
    for sym in EXACT_OFF:
        if sym in on:
            erros.append(f"{ALLOWLIST}: esqueleto resolvido ligado "
                         f"CONFIG_{sym}={on[sym]} (L8)")
    mini = root / "scripts/ci/mini-build.sh"
    if not mini.is_file() or mini.stat().st_size == 0:
        erros.append("scripts/ci/mini-build.sh ausente/vazio")
    elif mini.read_text(encoding="utf-8").splitlines().count(WIRING) != 1:
        erros.append("mini-build.sh: wiring providers-defconfig != 1x "
                     "(checker orfo/duplicado)")
    for e in erros:
        print(f"FAIL providers-defconfig: {e}", file=sys.stderr)
    if erros:
        return 1
    print(f"providers-defconfig OK: {len(ALL_PINS)} pins off "
          f"(clk {len(CLK_PINS)} + pinctrl {len(PIN_PINS)} + iommu "
          f"{len(IOMMU_PINS)}) x2 espelhos + fragmentos, censo "
          "fechado, allowlist sem estrangeiro, MT6899=y")
    return 0


if __name__ == "__main__":
    sys.exit(main())
