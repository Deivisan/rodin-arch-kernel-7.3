#!/usr/bin/env python3
# Fail-closed: DMA/APDMA/CQDMA do MT6899 (rodin) fica desligado no 7.3.
# NAO-FLASHABLE, HW=0. Passar aqui nao autoriza flash/reboot/UFS nem
# ligar no: so prova que nada pode probar DMA hoje.
#
# Furo fechado (lane1786, main 0a52ed09): o no apdma ja era disabled
# em mt6899.dtsi + mt6899-rodin.dts e nenhum consumidor tinha dmas=,
# mas o rodin_defconfig (seed arm64/GKI) ligava CONFIG_MTK_UART_APDMA=m
# e DMA estrangeiro =y/=m (FSL_EDMA, PL330, MV_XOR_V2, QCOM_HIDMA,
# XILINX*, DW_EDMA, SPI_DW_DMA) sem nenhuma peca correspondente no
# MT6899, e CQDMA nao tinha pin explicito: um select/fragmento futuro
# ligaria driver sem no DTS, sem clock pericfg e sem prova HW.
# mini-build.sh nao tinha guarda DMA nenhuma.
#
# Regras (arquivo ausente/vazio = FAIL, nunca skip):
#  1. apdma: exatamente 1 definicao (mt6899.dtsi, compatible
#     mediatek,mt6985-uart-dma, status disabled) + 1 override
#     &apdma disabled em mt6899-rodin.dts; nenhum outro status.
#  2. Zero dmas=/dma-names=/cqdma fora de comentario em todo
#     mt6899*.dts/.dtsi (sem consumidor, sem CQDMA inventado).
#  3. rodin_defconfig + fragmento rodin-73-dma.config: pins OFF
#     explicitos e identicos; nenhum simbolo da lista =y/=m.
# Uso: check-rodin-dma-disabled.py [--root <repo-root>]
import argparse
import re
import sys
from pathlib import Path

OFF = (
    "CONFIG_MTK_UART_APDMA", "CONFIG_MTK_CQDMA", "CONFIG_MTK_HSDMA",
    "CONFIG_FSL_EDMA", "CONFIG_MV_XOR_V2", "CONFIG_PL330_DMA",
    "CONFIG_XILINX_DMA", "CONFIG_XILINX_ZYNQMP_DMA",
    "CONFIG_XILINX_ZYNQMP_DPDMA", "CONFIG_QCOM_HIDMA_MGMT",
    "CONFIG_QCOM_HIDMA", "CONFIG_DW_EDMA", "CONFIG_SPI_DW_DMA",
)


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    return re.sub(r"//[^\n]*", " ", text)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    root = Path(ap.parse_args().root)
    fails = []

    def read(rel):
        p = root / rel
        if not p.is_file() or not p.read_text(errors="strict").strip():
            fails.append(f"ausente/vazio: {rel}")
            return ""
        return p.read_text(errors="strict")

    dts_dir = root / "arch/arm64/boot/dts/mediatek"
    dts_files = sorted(dts_dir.glob("mt6899*.dts")) + \
        sorted(dts_dir.glob("mt6899*.dtsi"))
    if not dts_files:
        fails.append("nenhum mt6899*.dts/.dtsi encontrado")
    for p in dts_files:
        body = strip_comments(p.read_text(errors="strict"))
        for tok in (r"\bdmas\s*=", r"\bdma-names\s*=", r"cqdma"):
            if re.search(tok, body, flags=re.I):
                fails.append(f"{p.name}: token proibido {tok!r} "
                             "(consumidor/CQDMA sem provider provado)")

    soc = strip_comments(read("arch/arm64/boot/dts/mediatek/mt6899.dtsi"))
    defs = re.findall(r"\bapdma\s*:\s*dma-controller@11300e80\s*\{([^}]*)\}",
                      soc)
    if len(defs) != 1:
        fails.append(f"mt6899.dtsi: apdma definido {len(defs)}x, esperado 1")
    elif ('compatible = "mediatek,mt6985-uart-dma"' not in defs[0]
          or 'status = "disabled"' not in defs[0]
          or "okay" in defs[0]):
        fails.append("mt6899.dtsi: apdma sem compatible/status disabled")
    if len(re.findall(r"\bapdma\s*:", soc)) != 1:
        fails.append("mt6899.dtsi: label apdma duplicado")

    board = strip_comments(
        read("arch/arm64/boot/dts/mediatek/mt6899-rodin.dts"))
    ovr = re.findall(r"&apdma\s*\{([^}]*)\}", board)
    if len(ovr) != 1 or ovr[0].strip() != 'status = "disabled";':
        fails.append(f"mt6899-rodin.dts: override &apdma invalido: {ovr!r}")

    for rel in ("arch/arm64/configs/rodin_defconfig",
                "arch/arm64/configs/rodin-73-dma.config"):
        text = read(rel)
        for sym in OFF:
            if re.search(rf"^{sym}=[ym]$", text, flags=re.M):
                fails.append(f"{rel}: {sym} ligado (=y/=m) sem peca/no")
            if f"# {sym} is not set" not in text:
                fails.append(f"{rel}: pin OFF ausente p/ {sym}")

    if fails:
        for f in fails:
            print(f"FAIL dma-disabled: {f}", file=sys.stderr)
        return 1
    print(f"dma-disabled OK: apdma disabled x2, 0 dmas/cqdma em "
          f"{len(dts_files)} DTS, {len(OFF)} pins OFF defconfig+fragmento")
    return 0


if __name__ == "__main__":
    sys.exit(main())
