#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Memoria/zram/swap rodin (MT6899) 7.3 -- fail-closed, NAO-FLASHABLE.

Furo que fecha (lane1803, main 0a52ed093fb8): o defconfig trazia
CONFIG_ZRAM_WRITEBACK=y. Com writeback, /sys/block/zramX/backing_dev
aceita qualquer block device -- inclusive particao UFS -- e paginas
incompressiveis/idle sao escritas nele. Sem backing device medido e
com a trava zero-escrita-UFS, isso e caminho de escrita em flash
escondido atras de um =m. Zram fica RAM-only (swap comprimido em RAM).
Alem disso CMA/DMA_CMA/ZSWAP nao tinham pin explicito no defconfig
(o fragmento reserved-memory nao e aplicado pelo mini-build, que so
resolve rodin_defconfig): simbolo ausente nao e conferido pela guarda
do mini-build, entao um select/default futuro ligaria CMA (carve-out
padrao de 16 MiB via DMA_CMA) em silencio, contra o DTS onde o pool
ssmr shared-dma-pool esta disabled. SWAP=y explicito: era default do
Kconfig, e o zram-swap depende dele -- pin, nao heranca.
"""
import argparse
import pathlib
import re
import sys

# valor exigido identico no defconfig (fonte) e no fragmento (espelho)
EXIGIDOS = {
    "CONFIG_SWAP": "y",               # pin: default Kconfig nao e prova
    "CONFIG_ZRAM": "m",               # RAM-only, carregavel/descarregavel
    "CONFIG_ZRAM_MULTI_COMP": "y",
    "CONFIG_ZRAM_WRITEBACK": "n",     # backing_dev = escrita em flash
    "CONFIG_ZSWAP": "n",              # writeback p/ swap device idem
    "CONFIG_CMA": "n",                # pool ssmr disabled no DTS
    "CONFIG_DMA_CMA": "n",            # sem carve-out padrao silencioso
}
RE_LINHA = re.compile(r"^(CONFIG_[A-Z0-9_]+)=(.*)$")
RE_OFF = re.compile(r"^# (CONFIG_[A-Z0-9_]+) is not set$")


def parse_config(texto, nome, erros):
    valores = {}
    for linha in texto.splitlines():
        m = RE_LINHA.match(linha) or RE_OFF.match(linha)
        if not m:
            continue
        sym = m.group(1)
        valor = m.group(2) if m.re is RE_LINHA else "n"
        if sym in valores:
            erros.append(f"{nome}: {sym} duplicado")
        valores[sym] = valor
    return valores


def bloco(texto, abertura):
    """Corpo entre chaves de `abertura {`, com contagem de profundidade."""
    i = texto.find(abertura)
    if i < 0:
        return None
    j = texto.find("{", i)
    if j < 0:
        return None
    prof = 0
    for k in range(j, len(texto)):
        if texto[k] == "{":
            prof += 1
        elif texto[k] == "}":
            prof -= 1
            if prof == 0:
                return texto[j + 1:k]
    return None


def check(defconfig, fragmento, dts):
    erros = []
    fonte = parse_config(defconfig, "rodin_defconfig", erros)
    espelho = parse_config(fragmento, "rodin-73-memory.config", erros)
    for sym, esperado in EXIGIDOS.items():
        for nome, valores in (("defconfig", fonte), ("fragmento", espelho)):
            if valores.get(sym) != esperado:
                erros.append(
                    f"{nome}: {sym}={valores.get(sym, 'AUSENTE')} "
                    f"(exigido {esperado}; ausente nao e off provado)")
    # DTS: placeholder de 1 GiB verbatim (LK patcha o real); mudar o reg
    # aqui inventaria mapa de DRAM nao medido.
    if "reg = <0 0x40000000 0 0x40000000>;" not in dts:
        erros.append("dts: memory@40000000 divergiu do placeholder vendor")
    reservado = bloco(dts, "reserved-memory")
    if reservado is None:
        erros.append("dts: reserved-memory ausente")
        return erros
    if 'status = "okay"' in reservado:
        erros.append("dts: reserved-memory com filho okay (fail-open)")
    # 4 pools vendor (mkp/dpmaif x2/ssmr) disabled; pmsg sem compatible.
    if reservado.count('status = "disabled"') != 4:
        erros.append("dts: esperados 4 pools reserved-memory disabled")
    pmsg = bloco(reservado, "pmsg@6ec00000")
    if pmsg is None or "no-map;" not in pmsg or "compatible" in pmsg:
        erros.append("dts: pmsg@6ec00000 tem que ser no-map sem compatible")
    if pmsg is not None and "reg = <0x0 0x6ec00000 0x0 0x410000>;" not in pmsg:
        erros.append("dts: reg do pmsg divergiu do vendor 0x6ec00000/0x410000")
    return erros


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(pathlib.Path(__file__).resolve().parents[1]))
    args = ap.parse_args()
    root = pathlib.Path(args.root)
    try:
        defconfig = (root / "arch/arm64/configs/rodin_defconfig").read_text()
        fragmento = (root / "arch/arm64/configs/rodin-73-memory.config").read_text()
        dts = (root / "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts").read_text()
    except OSError as e:
        print(f"FAIL memoria: {e}", file=sys.stderr)
        return 1
    erros = check(defconfig, fragmento, dts)
    for e in erros:
        print(f"FAIL memoria: {e}", file=sys.stderr)
    if erros:
        return 1
    print("memoria fail-closed OK: zram RAM-only, sem writeback/zswap/CMA")
    return 0


if __name__ == "__main__":
    sys.exit(main())
