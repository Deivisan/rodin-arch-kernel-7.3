#!/usr/bin/env python3
# Fail-closed: nenhum IOMMU/SMMU estrangeiro nem core IOMMU residual
# no rodin (MT6899). NAO-FLASHABLE, HW=0, 85,26% @04c4667 (162/190 @04c4667).
#
# Superset lane1878 sobre 1823 (ARM_SMMU/V3/PMU + drivers estrangeiros,
# nunca integrado) e da parte config da 1774 (MTK_IOMMU sem driver
# data mt6899; censo DTS 42 nos segue na 1774, nao duplicado aqui).
# Residuos NOVOS fechados aqui:
#  - default/select: ARM_SMMU_QCOM, ARM_SMMU_DISABLE_BYPASS_BY_DEFAULT
#    e o core que os drivers selecionam/ligam por default
#    (IOMMU_SUPPORT/DMA/DEFAULT_*/DEBUGFS/IO_PGTABLE_LPAE/SVA/IOMMUFD):
#    desligar so o driver deixava o core religavel por qualquer select
#    futuro sem pin que reprovasse na guarda do mini-build.
#  - pin sem espelho: defconfig, seed-off E fragmento
#    rodin-73-iommu-ext.config tem o MESMO conjunto de pins, 1x cada.
#  - checker orfao: este checker exige a propria linha de wiring 1x
#    em mini-build.sh e build-rodin-dtb.sh; remover o wiring = FAIL.
#  - substring: parse ancorado linha inteira. Pin de ARM_SMMU_V3 nao
#    satisfaz ARM_SMMU, comentario com o texto do pin nao conta, e
#    CORESIGHT_PMU_ARCH_* nao e ARCH estrangeiro. Censo fechado: todo
#    simbolo *IOMMU*/*SMMU*/DART/IPMMU citado em config/fragmento tem
#    de estar na lista abaixo como pin off; simbolo novo = FAIL.
#  - DTS: compatible parseado (fora de comentario), nao substring:
#    comentario citando arm,smmu-v3 nao reprova, compatible real sim.
# Lote 0453: o scan DTS so lia mt6899*.dts* no nivel do diretorio,
# entao um include de arquivo com outro nome/extensao (rodin-*.dtsi,
# .h) com compatible estrangeiro passava; idem compatible montado
# por concatenacao de strings ("arm," "smmu-v3", que o cpp junta),
# por macro (compatible = COMPAT;) e mascarado por "/*" dentro de
# string (o strip ingenuo apagava ate o "*/" da string seguinte).
# Agora: todo arquivo sob mediatek/ (recursivo), strip de comentario
# ciente de string, strings adjacentes concatenadas e compatible
# nao-literal = FAIL. Fragmento rodin-73-* tambem nao pode ligar
# ARCH estrangeiro (so o censo IOMMU era conferido nele).
# Arquivo ausente/vazio = FAIL, nunca skip (guarda245 anti-Skipped).
#
# Usage: check-rodin-iommu-estrangeiro.py [--root <repo-root>]
import argparse
import re
import sys
from pathlib import Path

PINS = (
    # drivers estrangeiros (1823) + impl QCOM/default do SMMUv3
    "ARM_SMMU", "ARM_SMMU_V3", "ARM_SMMU_V3_PMU", "ARM_SMMU_V3_SVA",
    "ARM_SMMU_QCOM", "ARM_SMMU_DISABLE_BYPASS_BY_DEFAULT",
    "QCOM_IOMMU", "MSM_IOMMU", "EXYNOS_IOMMU", "ROCKCHIP_IOMMU",
    "SUN50I_IOMMU", "OMAP_IOMMU", "TEGRA_IOMMU_SMMU", "SPRD_IOMMU",
    "IPMMU_VMSA", "APPLE_DART",
    # nativo sem driver data mt6899 (1774): nos todos disabled
    "MTK_IOMMU", "MTK_SMI", "MTK_MT6899_IOMMU_SMI",
    # core default/select residual (1878)
    "IOMMU_SUPPORT", "IOMMU_DMA", "IOMMU_DEFAULT_DMA_STRICT",
    "IOMMU_DEFAULT_DMA_LAZY", "IOMMU_DEFAULT_PASSTHROUGH",
    "IOMMU_DEBUGFS", "IOMMU_IO_PGTABLE_LPAE", "IOMMU_SVA", "IOMMUFD",
)
ARCH_ESTRANGEIROS = (
    "ARCH_QCOM", "ARCH_EXYNOS", "ARCH_ROCKCHIP", "ARCH_SUNXI",
    "ARCH_OMAP", "ARCH_TEGRA", "ARCH_SPRD", "ARCH_APPLE",
    "ARCH_RENESAS", "ARCH_HISI", "ARCH_MESON", "ARCH_BCM",
)
CONFIGS = ("arch/arm64/configs/rodin_defconfig",
           "arch/arm64/configs/seed-off.config",
           "arch/arm64/configs/rodin-73-iommu-ext.config")
WIRING = (("scripts/ci/mini-build.sh",
           'python3 "$ROOT/scripts/check-rodin-iommu-estrangeiro.py" '
           '--root "$ROOT"'),
          ("scripts/build-rodin-dtb.sh",
           'python3 "$root/scripts/check-rodin-iommu-estrangeiro.py" '
           '--root "$root"'))
RE_ON = re.compile(r"^CONFIG_([A-Z0-9_]+)=([ym])$")
RE_PIN = re.compile(r"^# CONFIG_([A-Z0-9_]+) is not set$")
RE_CENSO = re.compile(r"IOMMU|SMMU|DART|IPMMU")
RE_COMPAT = re.compile(r'(?<![\w,-])compatible\s*=\s*([^;]*);')
RE_STR = re.compile(r'"([^"]*)"')
RE_TOKEN = re.compile(r'"([^"]*)"|(,)')


def strip_comments(texto):
    """Remove /* */ e // sem apagar o que esta dentro de string:
    model = "/*"; nao abre comentario (mascarava o compatible)."""
    out, i, n = [], 0, len(texto)
    while i < n:
        if texto[i] == '"':
            j = i + 1
            while j < n and texto[j] != '"':
                j += 2 if texto[j] == "\\" else 1
            out.append(texto[i:j + 1])
            i = j + 1
        elif texto.startswith("/*", i):
            j = texto.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out.append("".join(c if c == "\n" else " "
                               for c in texto[i:j]))
            i = j
        elif texto.startswith("//", i):
            j = texto.find("\n", i)
            j = n if j < 0 else j
            out.append(" " * (j - i))
            i = j
        else:
            out.append(texto[i])
            i += 1
    return "".join(out)
COMPAT_ESTRANGEIRO = re.compile(
    r"^(arm,smmu|arm,mmu-|qcom,.*iommu|samsung,exynos-iommu|"
    r"rockchip,iommu|allwinner,sun.*iommu|ti,omap-iommu|"
    r"nvidia,tegra.*smmu|sprd,iommu|renesas,ipmmu|apple,dart)")


def parse_config(root, rel, erros):
    path = root / rel
    if not path.is_file() or path.stat().st_size == 0:
        erros.append(f"{rel}: ausente/vazio")
        return {}, []
    on, pins = {}, []
    for linha in path.read_text().splitlines():
        m = RE_ON.match(linha)
        if m:
            on.setdefault(m.group(1), []).append(m.group(2))
            continue
        m = RE_PIN.match(linha)
        if m:
            pins.append(m.group(1))
    return on, pins


def check_config(root, rel, erros, espelho):
    on, pins = parse_config(root, rel, erros)
    for sym in PINS:
        if sym in on:
            erros.append(f"{rel}: CONFIG_{sym}={on[sym]} ligado")
        if pins.count(sym) != 1:
            erros.append(f"{rel}: pin CONFIG_{sym} x{pins.count(sym)}, "
                         "esperado 1 (espelho defconfig/seed/fragmento)")
    # censo fechado ancorado: simbolo IOMMU/SMMU fora da lista = FAIL
    for sym in sorted(set(on) | set(pins)):
        if RE_CENSO.search(sym) and sym not in PINS:
            erros.append(f"{rel}: simbolo IOMMU/SMMU fora do censo: "
                         f"CONFIG_{sym}")
    if rel.endswith("rodin-73-iommu-ext.config"):
        extra = sorted(set(pins) - set(PINS))
        if extra or on:
            erros.append(f"{rel}: fragmento so pode ter os pins do "
                         f"censo; on={sorted(on)} extra={extra}")
    else:
        if on.get("ARCH_MEDIATEK") != ["y"]:
            erros.append(f"{rel}: CONFIG_ARCH_MEDIATEK=y != 1x")
        for sym in ARCH_ESTRANGEIROS:
            if sym in on:
                erros.append(f"{rel}: CONFIG_{sym} ligado (estrangeiro)")
    espelho[rel] = [s for s in pins if s in PINS]


def check_fragmentos(root, erros):
    cfg = root / "arch/arm64/configs"
    frags = sorted(cfg.glob("rodin-73-*.config")) if cfg.is_dir() else []
    if not frags:
        erros.append("fragmentos: nenhum rodin-73-*.config (FAIL)")
        return
    for frag in frags:
        if frag.name == "rodin-73-iommu-ext.config":
            continue
        on, pins = parse_config(root, f"arch/arm64/configs/{frag.name}",
                                erros)
        for sym in sorted(set(on) | set(pins)):
            if RE_CENSO.search(sym):
                erros.append(f"{frag.name}: CONFIG_{sym} fora do "
                             "fragmento iommu-ext (pin sem espelho)")
        for sym in ARCH_ESTRANGEIROS:
            if sym in on:
                erros.append(f"{frag.name}: CONFIG_{sym} ligado "
                             "(estrangeiro via fragmento)")


def check_wiring(root, erros):
    for rel, linha in WIRING:
        path = root / rel
        if not path.is_file() or path.stat().st_size == 0:
            erros.append(f"{rel}: ausente/vazio (checker orfao)")
            continue
        n = path.read_text().splitlines().count(linha)
        if n != 1:
            erros.append(f"{rel}: wiring iommu-estrangeiro x{n}, "
                         "esperado 1 (checker orfao/duplicado)")


def check_dts(root, erros):
    dtsdir = root / "arch/arm64/boot/dts/mediatek"
    # Todo arquivo sob mediatek/, nao so mt6899*.dts*: um include
    # pode trazer qualquer nome/extensao (rodin-*.dtsi, .h, subdir).
    arquivos = (sorted(p for p in dtsdir.rglob("*") if p.is_file())
                if dtsdir.is_dir() else [])
    if not arquivos or not (dtsdir / "mt6899-rodin.dts").is_file():
        erros.append("DTS: mediatek/*/rodin ausente (FAIL)")
        return len(arquivos)
    for arq in arquivos:
        rel = arq.relative_to(dtsdir).as_posix()
        texto = strip_comments(arq.read_text(errors="replace"))
        for valor in RE_COMPAT.findall(texto):
            # Strings adjacentes concatenam no cpp ("arm," "smmu-v3"
            # == "arm,smmu-v3"); virgula fora de string separa.
            compats, atual = [], None
            for tok in RE_TOKEN.finditer(valor):
                if tok.group(2):
                    if atual is not None:
                        compats.append(atual)
                    atual = None
                else:
                    atual = (atual or "") + tok.group(1)
            if atual is not None:
                compats.append(atual)
            resto = RE_STR.sub("", valor).replace(",", "").strip()
            if resto:
                erros.append(f"DTS {rel}: compatible nao-literal "
                             f"{resto!r} (macro/expressao, fail-closed)")
            for compat in compats:
                if COMPAT_ESTRANGEIRO.match(compat.lower()):
                    erros.append(f"DTS {rel}: compatible "
                                 f"estrangeiro {compat!r}")
    return len(arquivos)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    args = ap.parse_args()
    root = Path(args.root)
    erros, espelho = [], {}
    for rel in CONFIGS:
        check_config(root, rel, erros, espelho)
    conjuntos = {tuple(sorted(v)) for v in espelho.values()}
    if len(conjuntos) > 1:
        erros.append(f"espelho divergente defconfig/seed/fragmento: "
                     f"{ {k: len(v) for k, v in espelho.items()} }")
    check_fragmentos(root, erros)
    check_wiring(root, erros)
    n_dts = check_dts(root, erros)
    if erros:
        for e in erros:
            print(f"FAIL iommu-estrangeiro: {e}", file=sys.stderr)
        return 1
    print(f"OK iommu-estrangeiro: {len(PINS)} pins off x3 espelhos "
          f"(defconfig/seed/fragmento), censo fechado, wiring x2, "
          f"{n_dts} DTS sem compatible estrangeiro "
          f"(NAO-FLASHABLE HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
