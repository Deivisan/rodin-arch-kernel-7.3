#!/usr/bin/env python3
# Fail closed: nenhum IOMMU estrangeiro no rodin (MT6899).
# NAO-FLASHABLE, HW=0. O MT6899 nao tem ARM SMMU/SMMUv3 nem IOMMU de
# outro SoC: os unicos nos de IOMMU do DTS sao mediatek,mt6899-*
# (disp/mdp/apu + SMI, lane1774). Mesmo assim o defconfig ligava
# CONFIG_ARM_SMMU=y + CONFIG_ARM_SMMU_V3=y built-in e
# CONFIG_ARM_SMMU_V3_PMU=m -- driver estrangeiro residente, a um
# compatible arm,smmu-v3 de distancia de probe sem clocks/power
# validados. ARM_SMMU/V3 dependem so de ARM64 (sem gate de ARCH) e
# o PMU nem depende do V3: desligar um nao desliga os outros.
# MTK_IOMMU/MTK_SMI ficam fora daqui de proposito (lane1774).
#
# Exige, em rodin_defconfig E no espelho seed-off.config:
#   - pin explicito "# CONFIG_X is not set" (1x) p/ todo IOMMU
#     estrangeiro arm64; =y/=m/duplicado/ausente = FAIL. O pin
#     tambem reprova no mini-build se algum select religar.
#   - CONFIG_ARCH_MEDIATEK=y 1x e nenhum ARCH de outro SoC =y/=m
#     (ARCH_QCOM & cia selecionam ARM_SMMU_QCOM/QCOM_IOMMU).
# E no DTS mt6899*.dts*: zero compatible de IOMMU estrangeiro.
# Arquivo ausente/vazio = FAIL, nunca skip.
#
# Usage: check-rodin-iommu-estrangeiro.py [--root <repo-root>]
import argparse
import re
import sys
from pathlib import Path

# IOMMU de outro SoC (simbolos reais no Kconfig 7.3 pinado).
ESTRANGEIROS = (
    "ARM_SMMU", "ARM_SMMU_V3", "ARM_SMMU_V3_PMU", "ARM_SMMU_V3_SVA",
    "QCOM_IOMMU", "EXYNOS_IOMMU", "ROCKCHIP_IOMMU", "SUN50I_IOMMU",
    "OMAP_IOMMU", "TEGRA_IOMMU_SMMU", "MSM_IOMMU", "SPRD_IOMMU",
    "IPMMU_VMSA", "APPLE_DART",
)
# ARCH que seleciona IOMMU estrangeiro; ausencia e ok (savedefconfig
# omite), =y/=m nunca.
ARCH_ESTRANGEIROS = (
    "ARCH_QCOM", "ARCH_EXYNOS", "ARCH_ROCKCHIP", "ARCH_SUNXI",
    "ARCH_OMAP", "ARCH_TEGRA", "ARCH_SPRD", "ARCH_APPLE",
    "ARCH_RENESAS", "ARCH_HISI", "ARCH_MESON", "ARCH_BCM",
)
# Compatible estrangeiro no DTS (fora de comentario).
DTS_PROIBIDOS = (
    "arm,smmu", "arm,mmu-", "qcom,iommu", "qcom,msm-iommu",
    "samsung,exynos-iommu", "rockchip,iommu", "allwinner,sun",
    "ti,omap-iommu", "nvidia,tegra", "sprd,iommu",
    "renesas,ipmmu", "apple,dart",
)
CONFIGS = ("arch/arm64/configs/rodin_defconfig",
           "arch/arm64/configs/seed-off.config")


def check_config(root, rel, erros):
    path = root / rel
    if not path.is_file() or path.stat().st_size == 0:
        erros.append(f"{rel}: ausente/vazio")
        return
    linhas = path.read_text().splitlines()
    for sym in ESTRANGEIROS:
        pin = f"# CONFIG_{sym} is not set"
        n_pin = linhas.count(pin)
        ligados = [l for l in linhas
                   if re.match(rf"CONFIG_{sym}=[ym]$", l)]
        if ligados:
            erros.append(f"{rel}: CONFIG_{sym} ligado {ligados}")
        if n_pin != 1:
            erros.append(f"{rel}: pin {pin!r} x{n_pin}, esperado 1")
    if linhas.count("CONFIG_ARCH_MEDIATEK=y") != 1:
        erros.append(f"{rel}: CONFIG_ARCH_MEDIATEK=y != 1x")
    for sym in ARCH_ESTRANGEIROS:
        if any(re.match(rf"CONFIG_{sym}=[ym]$", l) for l in linhas):
            erros.append(f"{rel}: CONFIG_{sym} ligado (SoC estrangeiro)")


def check_dts(root, erros):
    dtsdir = root / "arch/arm64/boot/dts/mediatek"
    arquivos = sorted(dtsdir.glob("mt6899*.dts*")) if dtsdir.is_dir() else []
    if not arquivos:
        erros.append("DTS: nenhum mt6899*.dts* (ausente = FAIL)")
        return 0
    if not (dtsdir / "mt6899-rodin.dts").is_file():
        erros.append("DTS: mt6899-rodin.dts ausente")
    for arq in arquivos:
        texto = arq.read_text()
        texto = re.sub(r"/\*.*?\*/", " ", texto, flags=re.S)
        texto = re.sub(r"//[^\n]*", " ", texto).lower()
        for tok in DTS_PROIBIDOS:
            # Prefixo de vendor so conta se o compatible for de
            # smmu/iommu, nao qualquer no daquele vendor.
            if tok in ("nvidia,tegra", "allwinner,sun") and not re.search(
                    re.escape(tok) + r"[^\"]*(smmu|iommu)", texto):
                continue
            if tok in texto:
                erros.append(f"DTS {arq.name}: compatible proibido {tok!r}")
    return len(arquivos)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    args = ap.parse_args()
    root = Path(args.root)
    erros = []
    for rel in CONFIGS:
        check_config(root, rel, erros)
    n_dts = check_dts(root, erros)
    if erros:
        for e in erros:
            print(f"FAIL iommu-estrangeiro: {e}", file=sys.stderr)
        return 1
    print(f"OK iommu-estrangeiro: {len(ESTRANGEIROS)} pins off x2 "
          f"configs, so ARCH_MEDIATEK, {n_dts} DTS sem compatible "
          f"estrangeiro (NAO-FLASHABLE HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
