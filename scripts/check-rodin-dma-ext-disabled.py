#!/usr/bin/env python3
"""DMA estrangeiro fail-closed no rodin 7.3 (NAO-FLASHABLE, HW=0).

SoC e MT6899 (MediaTek); controladores DMA de FSL/Marvell/ARM PL330/
Xilinx/Qcom/DW-eDMA nao sao pecas do rodin e nao podem ligar =y/=m
nem sumir sem pin: cada simbolo exige exatamente uma linha exata
'# CONFIG_X is not set' no defconfig E no seed-off (espelho), e
nenhum fragmento *.config nem *_defconfig alternativo pode liga-lo.
Linha exata mata o
pin falso em comentario/substring. MTK_UART_APDMA e DMADEVICES nao
sao tocados (frente MTK/APDMA e outra lane). Motor DMA estrangeiro
sem "DMA" no nome (MV_XOR/AMBA_PL08X) tambem nao pode ligar em
defconfig/seed/fragmento. Tambem exige que o mini-build.sh chame
este checker (checker orfao = FAIL).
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
# Motores DMA estrangeiros SEM "DMA" no nome escapam do censo *DMA*
# abaixo: MV_XOR (Marvell, irmao do MV_XOR_V2 ja banido) e
# AMBA_PL08X (ARM PL08x, irmao do PL330_DMA ja banido) ligados =y
# em defconfig+seed+fragmento passavam sem reprovar. Sem pin
# exigido (ausente = off; hoje nao ha pin nos arquivos): qualquer
# linha CONFIG_X=... nas superficies varridas = FAIL. Pin explicito
# '# CONFIG_X is not set' segue aceito.
DMA_SEM_DMA_NO_NOME = ("MV_XOR", "AMBA_PL08X")
# Censo fechado DMA: simbolo *DMA* fora das listas = FAIL, senao DMA
# estrangeiro nao listado (ex. TI_EDMA/STM32_DMA/IMX_SDMA) ligava
# sem reprovar. Allowlist = estado real defconfig/seed/fragmentos;
# simbolo novo exige decisao explicita aqui, nunca passa calado.
# Classe inclui minuscula/hifen: MPC512x_DMA/PPC4xx_DMA (PowerPC)
# escapavam do censo so-maiusculas ligados =y (lote-0393).
DMA_ON_OK = frozenset(("DMADEVICES", "UDMABUF", "DMABUF_HEAPS",
                       "DMABUF_HEAPS_SYSTEM", "DMA_RESTRICTED_POOL"))
DMA_PIN_OK = frozenset((
    "VIDEOBUF2_DMA_SG", "VIDEOBUF2_DMA_CONTIG", "DMA_CMA", "ZONE_DMA",
    "SPI_DW_DMA", "MTK_UART_APDMA", "MTK_CQDMA", "MTK_HSDMA",
    "DMABUF_HEAPS_CMA", "IOMMU_DMA", "IOMMU_DEFAULT_DMA_STRICT",
    "IOMMU_DEFAULT_DMA_LAZY", "TEE_DMABUF_HEAPS")) | set(SYMBOLS)
RE_DMA_ON = re.compile(r"^CONFIG_([A-Za-z0-9_-]*DMA[A-Za-z0-9_-]*)=")
RE_DMA_PIN = re.compile(r"^# CONFIG_([A-Za-z0-9_-]*DMA[A-Za-z0-9_-]*) is not set$")


def census(name, lines, errors):
    for ln in lines:
        m = RE_DMA_ON.match(ln)
        if m and m.group(1) not in DMA_ON_OK:
            errors.append(f"{name}: DMA fora do censo ligado: {ln}")
            continue
        m = RE_DMA_PIN.match(ln)
        if m and m.group(1) not in DMA_PIN_OK:
            errors.append(f"{name}: pin DMA fora do censo: {ln}")


def banned(name, lines, errors):
    for ln in lines:
        for sym in DMA_SEM_DMA_NO_NOME:
            # =.* (nao =.+): valor vazio tambem reprova, nao escapa.
            if re.fullmatch(rf"CONFIG_{sym}=.*", ln):
                errors.append(f"{name}: DMA estrangeiro sem DMA no nome: {ln}")


def check(root):
    errors = []
    for rel in CONFIGS:
        path = root / rel
        if not path.is_file():
            errors.append(f"{rel}: ausente")
            continue
        lines = path.read_text(errors="strict").splitlines()
        census(rel, lines, errors)
        banned(rel, lines, errors)
        for sym in SYMBOLS:
            pin = f"# CONFIG_{sym} is not set"
            if lines.count(pin) != 1:
                errors.append(f"{rel}: {pin!r} x{lines.count(pin)} != 1")
            enabled = [ln for ln in lines
                       if re.fullmatch(rf"CONFIG_{sym}=.+", ln)]
            if enabled:
                errors.append(f"{rel}: DMA estrangeiro ligado: {enabled}")
    frag_dir = root / "arch/arm64/configs"
    # *.config (nao so rodin-73-*): fragmento renomeado nao escapa.
    # *_defconfig idem: renomear p/ rodin-alt_defconfig escapava de
    # censo/banidos/simbolos, e defconfig alternativo no mesmo
    # diretorio e buildavel (make <nome>_defconfig). rodin_defconfig
    # ja e checado em CONFIGS (pin exato x1); seed-off idem.
    frags = (sorted(p for p in list(frag_dir.glob("*.config"))
                    + list(frag_dir.glob("*_defconfig"))
                    if p.name not in ("seed-off.config",
                                      "rodin_defconfig"))
             if frag_dir.is_dir() else [])
    if not frags:
        errors.append("nenhum fragmento *.config/*_defconfig (scan vazio)")
    for frag in frags:
        frag_lines = frag.read_text(errors="strict").splitlines()
        census(frag.name, frag_lines, errors)
        banned(frag.name, frag_lines, errors)
        for ln in frag_lines:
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
    print(f"dma-ext OK: {len(SYMBOLS)} simbolos estrangeiros off + "
          f"{len(DMA_SEM_DMA_NO_NOME)} sem DMA no nome banidos "
          f"(defconfig+seed+fragmentos)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
