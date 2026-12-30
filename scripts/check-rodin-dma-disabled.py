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
#     Estrutura vendor exata (lane 03-dmaengine): 8 janelas reg
#     0x80 stride 0x80 desde 0x11300e80, 8 SPIs, dma-requests=<8>,
#     #dma-cells=<1> e zero clocks/clock-names -- o id pericfg do
#     APDMA nao esta provado nesta arvore, inventar phandle/id
#     ligaria gate errado num flip futuro; dtc sozinho nao pega
#     janela/IRQ trocada nem #dma-cells=<2>.
#     Allowlist exata de propriedades (lane 05-dma-apdma): o no
#     so pode ter compatible/reg/interrupts/dma-requests/
#     #dma-cells/status, nessa ordem, cada 1x, e compatible e
#     string unica. Sem isso, fallback de compatible ou prop
#     extra (dma-coherent, mediatek,dma-33bits, power-domains,
#     resets, iommus) passava neste checker (substring/forma
#     parcial), no de aridade (so pares *-names, no sem binding
#     local) e no dtbs_check (dma/mediatek,uart-dma.yaml fora
#     de dt-binding-expected.txt/DT_SCHEMA_FILES). dma-controller;
#     e clocks seguem ausentes de proposito (flip futuro exige
#     prova + atualizar esta allowlist no mesmo commit).
#  2. Zero dmas=/dma-names=/cqdma/hsdma fora de comentario em
#     todo mt6899*.dts/.dtsi (sem consumidor, sem CQDMA/HSDMA
#     inventado); &apdma so no override de mt6899-rodin.dts e
#     label apdma:/dma-controller@ so na definicao de
#     mt6899.dtsi -- include tardio (pinmux/scp/mipi apos o
#     override do rodin.dts) com &apdma okay venceria o
#     disabled e passava neste gate (lane 02-dmaengine-mtk).
#     Include pinado (lote-0270): o scan so cobre mt6899*,
#     entao #include "evil.dtsi" no fim do rodin.dts com
#     &apdma okay passava sem ser lido. Quoted so pode ser
#     mt6899*.dtsi do mesmo dir (arquivo escaneado), angle
#     so dt-bindings/*.h, /include/ proibido.
#  3. rodin_defconfig + rodin-73-dma.config + seed-off.config:
#     cada pin OFF exatamente 1x como linha exata (substring em
#     comentario nao conta, duplicado falha); nenhum simbolo
#     =y/=m; nenhum fragmento rodin-73-*.config liga simbolo
#     da lista OFF (MTK ou estrangeiro: fragmento aplicado apos
#     o defconfig religaria PL330/FSL/QCOM/etc. sem peca).
# Lane0441: splice cpp fase2 escapava de todo o scan DTS --
# "&apd\<newline>ma { status = \"okay\"; };" e "dm\<newline>as ="
# apendados no rodin.dts passavam (exit 0), mas o preprocessador
# apaga backslash-newline antes de tokenizar e o dtc ve &apdma
# okay/dmas= reais vencendo o disabled. Idem pin CRLF contado via
# read_text().splitlines() (lane0418) e checker orfao sem exigir
# chamada no mini-build.sh (dma-ext ja exigia). Splice e apagado
# antes de strip_comments (fase2 antes da fase3, inclusive dentro
# de comentario //), linhas de config sao cruas e a chamada exata
# 1x no mini-build.sh e exigida.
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
    # String-aware (lote-0392): o regex antigo tratava /* e //
    # dentro de string DTS como comentario, entao
    #   / { a { x = "/*"; }; };
    #   &apdma { status = "okay"; };
    #   / { b { y = "*/"; }; };
    # passava: o strip apagava o override real entre as duas
    # strings, mas cpp/dtc veem strings e o okay final vence o
    # disabled. Idem "//" em string escondia o resto da linha.
    # Scanner com estados normal/string/char/comentario, como o
    # preprocessador; newline de comentario e preservado.
    # Fase2 do cpp antes da fase3: backslash-newline some em
    # qualquer lugar (token, string, comentario // que continua
    # na linha seguinte), como o dtc ve.
    text = text.replace("\\\r\n", "").replace("\\\n", "")
    out = []
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if c in "\"'":
            quote = c
            out.append(c)
            i += 1
            while i < n:
                out.append(text[i])
                if text[i] == "\\" and i + 1 < n:
                    out.append(text[i + 1])
                    i += 2
                    continue
                i += 1
                if text[i - 1] == quote:
                    break
        elif c == "/" and nxt == "*":
            out.append(" ")
            i += 2
            while i < n and text[i:i + 2] != "*/":
                if text[i] == "\n":
                    out.append("\n")
                i += 1
            i += 2
        elif c == "/" and nxt == "/":
            out.append(" ")
            i += 2
            while i < n and text[i] != "\n":
                i += 1
        else:
            out.append(c)
            i += 1
    return "".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    root = Path(ap.parse_args().root)
    fails = []

    def read(rel):
        # Bytes+decode cru: read_text() traduz CRLF e o pin CRLF
        # contaria como exato sem o Kconfig honrar (lane0418).
        p = root / rel
        if not p.is_file():
            fails.append(f"ausente/vazio: {rel}")
            return ""
        text = p.read_bytes().decode()
        if not text.strip():
            fails.append(f"ausente/vazio: {rel}")
            return ""
        return text

    dts_dir = root / "arch/arm64/boot/dts/mediatek"
    dts_files = sorted(dts_dir.glob("mt6899*.dts")) + \
        sorted(dts_dir.glob("mt6899*.dtsi"))
    if not dts_files:
        fails.append("nenhum mt6899*.dts/.dtsi encontrado")
    for p in dts_files:
        body = strip_comments(p.read_bytes().decode())
        inc_body = body.replace("\\\n", "")
        if "/include/" in inc_body:
            fails.append(f"{p.name}: /include/ proibido (arquivo "
                         "fora do scan mt6899*)")
        for quoted, angled in re.findall(
                r'#\s*include(?:_next)?\s*(?:"([^"]+)"|<([^>]+)>)',
                inc_body):
            if quoted and not re.fullmatch(r"mt6899[\w-]*\.dtsi",
                                           quoted):
                fails.append(f"{p.name}: include {quoted!r} fora "
                             "de mt6899*.dtsi escaneado (include "
                             "nao-lido com &apdma okay venceria "
                             "o disabled)")
            if angled and not re.fullmatch(
                    r"dt-bindings/[\w/-]+\.h", angled):
                fails.append(f"{p.name}: include <{angled}> fora "
                             "de dt-bindings/*.h")
        for tok in (r"\bdmas\s*=", r"\bdma-names\s*=", r"cqdma",
                    r"hsdma"):
            if re.search(tok, body, flags=re.I):
                fails.append(f"{p.name}: token proibido {tok!r} "
                             "(consumidor/CQDMA/HSDMA sem provider "
                             "provado)")
        if p.name != "mt6899-rodin.dts" and \
                re.search(r"&apdma\b", body):
            fails.append(f"{p.name}: &apdma fora do override de "
                         "mt6899-rodin.dts (include tardio com "
                         "okay venceria o disabled)")
        if p.name != "mt6899.dtsi" and (
                re.search(r"\bapdma\s*:", body)
                or re.search(r"\bdma-controller@", body)):
            fails.append(f"{p.name}: label apdma:/dma-controller@ "
                         "fora de mt6899.dtsi (provider DMA extra "
                         "sem prova)")

    soc = strip_comments(read("arch/arm64/boot/dts/mediatek/mt6899.dtsi"))
    defs = re.findall(r"\bapdma\s*:\s*dma-controller@11300e80\s*\{([^}]*)\}",
                      soc)
    if len(defs) != 1:
        fails.append(f"mt6899.dtsi: apdma definido {len(defs)}x, esperado 1")
    elif ('compatible = "mediatek,mt6985-uart-dma"' not in defs[0]
          or 'status = "disabled"' not in defs[0]
          or "okay" in defs[0]):
        fails.append("mt6899.dtsi: apdma sem compatible/status disabled")
    else:
        node = defs[0]
        regs = [(int(a, 16), int(s, 16)) for a, s in re.findall(
            r"<0\s+(0x[0-9a-fA-F]+)\s+0\s+(0x[0-9a-fA-F]+)>", node)]
        want_regs = [(0x11300E80 + 0x80 * i, 0x80) for i in range(8)]
        if regs != want_regs:
            fails.append(f"mt6899.dtsi: apdma reg {regs!r} != "
                         f"8 janelas vendor {want_regs!r}")
        irqs = [int(n) for n in re.findall(
            r"<GIC_SPI\s+(\d+)\s+IRQ_TYPE_LEVEL_HIGH>", node)]
        if irqs != [748, 749, 750, 769, 770, 771, 772, 773]:
            fails.append(f"mt6899.dtsi: apdma interrupts {irqs!r} != "
                         "SPIs vendor [748,749,750,769,770,771,772,773]")
        for prop in ("dma-requests = <8>;", "#dma-cells = <1>;"):
            if node.count(prop) != 1:
                fails.append(f"mt6899.dtsi: apdma {prop!r} "
                             f"x{node.count(prop)} != 1")
        if re.search(r"\bclocks?\b|\bclock-names\b", node):
            fails.append("mt6899.dtsi: apdma com clocks sem id pericfg "
                         "provado (nao inventar gate)")
        # Props inline apos ";" escapavam da ancora ^ (provado
        # por mutante patches-0038: status disabled + inline
        # power-domains/dma-coherent passava; em linha propria
        # falhava). DTS permite varias props/linha, entao a
        # allowlist ancora em inicio de linha OU apos ";".
        # Filho inline tambem passava (defs [^}]* trunca no
        # "}" do filho): "{" no corpo = filho/delete, fail.
        if "{" in node or "/delete-" in node:
            fails.append("mt6899.dtsi: apdma com no filho ou "
                         "/delete-* inline (allowlist so props)")
        props = re.findall(
            r"(?m)(?:^|;)\s*([#\w][\w,-]*)\s*(?:=|;)", node)
        want_props = ["compatible", "reg", "interrupts",
                      "dma-requests", "#dma-cells", "status"]
        if props != want_props:
            fails.append(f"mt6899.dtsi: apdma propriedades {props!r} != "
                         f"allowlist exata {want_props!r} (prop extra/"
                         "ausente/duplicada sem prova nem binding local)")
        if not re.search(
                r'compatible\s*=\s*"mediatek,mt6985-uart-dma"\s*;', node):
            fails.append("mt6899.dtsi: apdma compatible nao e a string "
                         "unica mediatek,mt6985-uart-dma (fallback "
                         "esconderia match de outro SoC)")
    if len(re.findall(r"\bapdma\s*:", soc)) != 1:
        fails.append("mt6899.dtsi: label apdma duplicado")

    board = strip_comments(
        read("arch/arm64/boot/dts/mediatek/mt6899-rodin.dts"))
    ovr = re.findall(r"&apdma\s*\{([^}]*)\}", board)
    if len(ovr) != 1 or ovr[0].strip() != 'status = "disabled";':
        fails.append(f"mt6899-rodin.dts: override &apdma invalido: {ovr!r}")

    for rel in ("arch/arm64/configs/rodin_defconfig",
                "arch/arm64/configs/rodin-73-dma.config",
                "arch/arm64/configs/seed-off.config"):
        lines = read(rel).split("\n")
        for sym in OFF:
            if any(re.fullmatch(rf"{sym}=.+", ln) for ln in lines):
                fails.append(f"{rel}: {sym} ligado sem peca/no provado")
            pin = f"# {sym} is not set"
            if lines.count(pin) != 1:
                fails.append(f"{rel}: pin OFF {pin!r} "
                             f"x{lines.count(pin)} != 1")
    frag_dir = root / "arch/arm64/configs"
    frags = sorted(frag_dir.glob("rodin-73-*.config")) \
        if frag_dir.is_dir() else []
    if not frags:
        fails.append("nenhum fragmento rodin-73-*.config (scan vazio)")
    for frag in frags:
        for ln in frag.read_bytes().decode().split("\n"):
            if any(re.fullmatch(rf"{sym}=.+", ln) for sym in OFF):
                fails.append(f"{frag.name}: liga DMA OFF: {ln}")

    # Binding do apdma (vigia-1833 lane5): nao existia schema p/
    # mediatek,mt6985-uart-dma, dtbs_check nao validava o no.
    # Pin exato: consts/required/unevaluated e zero clocks/
    # dma-controller declarados (flip exige prova + este pin).
    binding = read("Documentation/devicetree/bindings/dma/"
                   "mediatek,mt6985-uart-dma.yaml")
    for tok in ("const: mediatek,mt6985-uart-dma",
                "const: 8", "const: 1", "const: disabled",
                "unevaluatedProperties: false"):
        n = len(re.findall(rf"(?m)^\s*{re.escape(tok)}$", binding))
        if n != 1:
            fails.append(f"binding apdma: {tok!r} x{n} != 1")
    if binding.count("minItems: 8") != 2 or \
            binding.count("maxItems: 8") != 2:
        fails.append("binding apdma: reg/interrupts sem "
                     "minItems=maxItems=8 (8 canais)")
    for prop in ("compatible", "reg", "interrupts",
                 "dma-requests", '"#dma-cells"', "status"):
        if not re.search(rf"(?m)^  - {re.escape(prop)}$", binding):
            fails.append(f"binding apdma: required sem {prop}")
    if re.search(r"(?m)^  (clocks|dma-controller):", binding):
        fails.append("binding apdma: clocks/dma-controller "
                     "declarado sem gate/driver provado")

    mini = root / "scripts/ci/mini-build.sh"
    call = ('python3 "$ROOT/scripts/check-rodin-dma-disabled.py"'
            ' --root "$ROOT"')
    try:
        n_call = mini.read_bytes().decode().split("\n").count(call)
    except (OSError, UnicodeDecodeError):
        n_call = 0
    if n_call != 1:
        fails.append(
            "mini-build.sh nao chama o checker exatamente 1x (orfao)")

    if fails:
        for f in fails:
            print(f"FAIL dma-disabled: {f}", file=sys.stderr)
        return 1
    print(f"dma-disabled OK: apdma disabled x2 (8 reg/8 SPI/cells=1, "
          f"sem clocks), binding dma pinado, 0 dmas/cqdma em "
          f"{len(dts_files)} DTS, {len(OFF)} pins OFF x1 "
          f"defconfig+fragmento+seed-off, {len(frags)} fragmentos "
          f"sem DMA OFF ligado")
    return 0


if __name__ == "__main__":
    sys.exit(main())
