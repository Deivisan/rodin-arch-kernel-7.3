#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Coerencia de tres lados do IOMMU/SMI MT6899 (issue #24, gate G2).

NAO-FLASHABLE, HW=0. Os checkers existentes pinam cada lado
contra constantes proprias (binding<->DT em
check-rodin-iommu-binding.py, driver/build em
check-rodin-iommu-smi-driver.py, disabled em
check-rodin-iommu-smi-disabled.py). Este gate fecha o conjunto
inteiro parseando as fontes umas contra as outras, sem
constante de compatible duplicada: o conjunto de compatibles
dos 3 bindings == compatibles do DTS == of_match do esqueleto,
censo de nos 42 (3 common + 35 larb + 4 iommu) todos
status="disabled", celulas de provider #iommu-cells=<1> x4 e
#mediatek,larb-cells=<1> x35, ZERO phandle de consumidor
(iommus=/mediatek,larb=/mediatek,smi-supply=) no dtsi --
provider descrito nao e consumidor armado --, probe delega
ao gate puro do header exatamente uma vez (alegacoes zero,
recusa -ENODEV) sem "return 0;" nem contorno, e os 4 simbolos
(MTK_MT6899_IOMMU_SMI, MTK_IOMMU, MTK_SMI, IOMMU_SUPPORT)
pinados off exatamente uma vez no defconfig fonte e no
fragmento iommu-ext, sem =y/=m. Qualquer divergencia entre
lados falha, nunca pula. Nao credita hardware nem autoriza
status="okay": sair do "nao" no placar exige reauditoria
independente. Usage: $0 [--root <repo-root>]
"""
import argparse
import re
import sys
from collections import Counter
from pathlib import Path

BINDINGS = (
    "Documentation/devicetree/bindings/iommu/"
    "mediatek,mt6899-iommu.yaml",
    "Documentation/devicetree/bindings/iommu/"
    "mediatek,mt6899-smi-common.yaml",
    "Documentation/devicetree/bindings/iommu/"
    "mediatek,mt6899-smi-larb.yaml",
)
DTSI = "arch/arm64/boot/dts/mediatek/mt6899-iommu-smi.dtsi"
SRC = "drivers/iommu/mtk-iommu-smi-mt6899.c"
KCFG = "drivers/iommu/Kconfig.mt6899-iommu-smi"
CONFIGS = ("arch/arm64/configs/rodin_defconfig",
           "arch/arm64/configs/rodin-73-iommu-ext.config")
SYMBOLS = ("MTK_MT6899_IOMMU_SMI", "MTK_IOMMU", "MTK_SMI",
           "IOMMU_SUPPORT")
COUNTS = {"mediatek,mt6899-disp-iommu": 1,
          "mediatek,mt6899-mdp-iommu": 1,
          "mediatek,mt6899-apu-iommu0": 1,
          "mediatek,mt6899-apu-iommu1": 1,
          "mediatek,mt6899-smi-common": 2,
          "mediatek,mt6991-smi-common": 1,
          "mediatek,mt6899-smi-larb": 35}
CONSUMER = (r"\biommus\s*=", r"mediatek,larbs?\s*=",
            r"mediatek,smi-supply\s*=")


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def check(files):
    """files: {relpath: text}. Returns list of failure strings."""
    fails = []
    for rel in BINDINGS + (DTSI, SRC, KCFG) + CONFIGS:
        if not files.get(rel):
            fails.append(f"missing/empty: {rel}")
    if fails:
        return fails

    # Lado 1: bindings (enum/const de compatible).
    bind = set()
    for rel in BINDINGS:
        # So o bloco properties.compatible (enum/const): o
        # compatible tambem aparece em description/allOf/
        # examples, e remover do enum tem que reprovar.
        m = re.search(r"^  compatible:\n((?:    .*\n|      .*\n)+)",
                      files[rel], flags=re.M)
        block = m.group(1) if m else ""
        found = set(re.findall(
            r"mediatek,mt6[89][0-9a-z-]*(?![0-9a-z-]|\.yaml)",
            block))
        if not found:
            fails.append(f"{rel}: nenhum compatible parseado")
        if bind & found:
            fails.append(f"{rel}: compatible duplicado entre "
                         f"bindings {sorted(bind & found)}")
        bind |= found
        if "unevaluatedProperties: false" not in files[rel]:
            fails.append(f"{rel}: sem unevaluatedProperties: false")
        if not re.search(r"status:\s*\n\s*const: disabled",
                         files[rel]):
            fails.append(f"{rel}: status nao e const disabled")

    # Lado 2: DTS (censo, disabled, celulas, zero consumidor).
    dtsi = strip_comments(files[DTSI])
    counts = Counter(re.findall(
        r'compatible\s*=\s*"([^"]+)"\s*;', dtsi))
    if dict(counts) != COUNTS:
        fails.append(f"censo DTS {dict(counts)} != {COUNTS}")
    if len(re.findall(r'status\s*=\s*"disabled"\s*;', dtsi)) != 42:
        fails.append('status="disabled" != 42 no dtsi')
    if re.search(r'status\s*=\s*"(?!disabled")', dtsi):
        fails.append("status nao-disabled no dtsi (flip proibido)")
    if len(re.findall(r"#iommu-cells\s*=\s*<1>\s*;", dtsi)) != 4:
        fails.append("#iommu-cells=<1> != 4")
    if len(re.findall(r"#mediatek,larb-cells\s*=\s*<1>\s*;",
                      dtsi)) != 35:
        fails.append("#mediatek,larb-cells=<1> != 35")
    for pat in CONSUMER:
        if re.search(pat, dtsi):
            fails.append(f"phandle de consumidor proibido /{pat}/ "
                         "no dtsi (provider != consumidor armado)")
    # /delete-property/ status; apaga o disabled ja contado
    # (no sem status = habilitado) sem tocar censo/contagens;
    # /delete-node/ idem. Nenhum dos dois existe no dtsi legitimo.
    if re.search(r"/delete-(?:property|node)/", dtsi):
        fails.append("/delete-property/ ou /delete-node/ no dtsi "
                     "(apagaria status=disabled ja contado)")

    # Lado 3: driver esqueleto fail-closed.
    src = files[SRC]
    of_match = re.findall(r'\{\s*\.compatible\s*=\s*"([^"]+)"'
                          r'(?:\s*,\s*\.data\s*=\s*[^}]+)?\s*\}',
                          src)
    if len(of_match) != len(set(of_match)):
        fails.append("of_match com compatible duplicado")
    if src.count("return mtk_iommu_smi_mt6899_probe_gate(&deps);") != 1:
        fails.append("probe deve delegar ao gate puro exatamente 1x")
    # Regex, nao literal: "return 0 ;"/"return (0);"/tab escapam
    # de "return 0;" em src e fingiriam sucesso no probe.
    if re.search(r"\breturn\s*\(?\s*-\s*ENODEV\s*\)?\s*;", src):
        fails.append("probe contorna o gate puro (return -ENODEV;)")
    if re.search(r"\breturn\s*\(?\s*0\s*\)?\s*;", src):
        fails.append("probe nao pode fingir sucesso (return 0;)")

    # Tres lados, um conjunto so.
    if bind != set(counts):
        fails.append(f"binding {sorted(bind)} != DTS "
                     f"{sorted(counts)}")
    if set(of_match) != set(counts):
        fails.append(f"of_match {sorted(of_match)} != DTS "
                     f"{sorted(counts)}")

    # Kconfig: simbolo existe, tristate, sem select/imply/default.
    kcfg = files[KCFG]
    if not re.search(r"^config MTK_MT6899_IOMMU_SMI\s*$", kcfg,
                     flags=re.M):
        fails.append("Kconfig sem config MTK_MT6899_IOMMU_SMI")
    for bad in (r"^\s*select\s", r"^\s*imply\s",
                r"^\s*default\s", r"^\s*def_(bool|tristate)\s"):
        if re.search(bad, kcfg, flags=re.M):
            fails.append(f"Kconfig com /{bad}/ (armaria o core)")

    # Defconfig fonte unica + fragmento: pin off exato x1.
    for rel in CONFIGS:
        for sym in SYMBOLS:
            off = len(re.findall(
                rf"^# CONFIG_{sym} is not set$", files[rel],
                flags=re.M))
            on = re.search(rf"^CONFIG_{sym}=[ym]$", files[rel],
                           flags=re.M)
            if off != 1 or on:
                fails.append(f"{rel}: CONFIG_{sym} pin off x{off}"
                             f"{' + ligado' if on else ''}, "
                             "queria off x1")
    return fails


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    root = Path(ap.parse_args().root)
    files = {}
    for rel in BINDINGS + (DTSI, SRC, KCFG) + CONFIGS:
        p = root / rel
        files[rel] = p.read_text() if p.is_file() else ""
    fails = check(files)
    if fails:
        for f in fails:
            print(f"FAIL iommu-smi-coerencia: {f}", file=sys.stderr)
        return 1
    print("OK iommu-smi-coerencia: binding==DTS==of_match (7 "
          "compatibles), 42 nos disabled, celulas 4+35, zero "
          "iommus/larb de consumidor, probe -ENODEV, 4 simbolos "
          "off no defconfig+fragmento (HW=0, sem flip)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
