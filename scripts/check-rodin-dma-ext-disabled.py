#!/usr/bin/env python3
"""DMA estrangeiro fail-closed no rodin 7.3 (NAO-FLASHABLE, HW=0).

SoC e MT6899 (MediaTek); controladores DMA de FSL/Marvell/ARM PL330/
Xilinx/Qcom/DW-eDMA nao sao pecas do rodin e nao podem ligar =y/=m
nem sumir sem pin: cada simbolo exige exatamente uma linha exata
'# CONFIG_X is not set' no defconfig E no seed-off (espelho), e
nenhum fragmento rodin-73-*.config pode liga-lo. Linha exata mata o
pin falso em comentario/substring. MTK_UART_APDMA e DMADEVICES nao
sao tocados (frente MTK/APDMA e outra lane). Tambem exige que o
mini-build.sh chame este checker (checker orfao = FAIL).
"""
import argparse
import pathlib
import re
import sys

SYMBOLS = (
    "FSL_EDMA", "MV_XOR_V2", "PL330_DMA", "XILINX_DMA",
    "XILINX_ZYNQMP_DMA", "XILINX_ZYNQMP_DPDMA", "QCOM_HIDMA_MGMT",
    "QCOM_HIDMA", "DW_EDMA",
)
CONFIGS = ("arch/arm64/configs/rodin_defconfig",
           "arch/arm64/configs/seed-off.config")


def check(root):
    errors = []
    for rel in CONFIGS:
        path = root / rel
        if not path.is_file():
            errors.append(f"{rel}: ausente")
            continue
        lines = path.read_text(errors="strict").splitlines()
        for sym in SYMBOLS:
            pin = f"# CONFIG_{sym} is not set"
            if lines.count(pin) != 1:
                errors.append(f"{rel}: {pin!r} x{lines.count(pin)} != 1")
            enabled = [ln for ln in lines
                       if re.fullmatch(rf"CONFIG_{sym}=.+", ln)]
            if enabled:
                errors.append(f"{rel}: DMA estrangeiro ligado: {enabled}")
    frag_dir = root / "arch/arm64/configs"
    frags = sorted(frag_dir.glob("rodin-73-*.config")) if frag_dir.is_dir() else []
    if not frags:
        errors.append("nenhum fragmento rodin-73-*.config (scan vazio)")
    for frag in frags:
        for ln in frag.read_text(errors="strict").splitlines():
            for sym in SYMBOLS:
                if re.fullmatch(rf"CONFIG_{sym}=.+", ln):
                    errors.append(f"{frag.name}: liga DMA estrangeiro: {ln}")
    mini = root / "scripts/ci/mini-build.sh"
    call = 'python3 "$ROOT/scripts/check-rodin-dma-ext-disabled.py" --root "$ROOT"'
    if not mini.is_file() or mini.read_text(errors="strict").splitlines().count(call) != 1:
        errors.append("mini-build.sh nao chama o checker exatamente 1x (orfao)")
    return errors


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    args = ap.parse_args()
    errors = check(pathlib.Path(args.root))
    for err in errors:
        print(f"FAIL dma-ext: {err}", file=sys.stderr)
    if errors:
        return 1
    print(f"dma-ext OK: {len(SYMBOLS)} simbolos estrangeiros off (defconfig+seed+fragmentos)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
