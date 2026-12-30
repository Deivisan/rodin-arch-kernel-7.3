#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Gate fail-closed: PCIe MT6991 do MT6899 (rodin) segue DISABLED.

NAO-FLASHABLE, HW=0/190. Nao ha driver host/phy mt6991-pcie na 7.3,
nem providers pextp (clocks/resets/scpsys PEXTP/pinctrl): o fragmento
mt6899-pcie.dtsi descreve pcie0/1 + pciephy0/1 + pcie-eint todos
status="disabled", sem props de provider penduradas. Este checker
pina esse contrato: qualquer flip p/ "okay" (no fragmento ou via
override &pcie* no board DTS), troca de phys/domain/ranges, ou
provider adicionado sem driver reprova. Sem flip CONFIG/status aqui:
mudar o contrato exige driver portado + OK do Deivison, nao so
editar este arquivo.
"""
import re
import sys
from pathlib import Path

LABELS = {"pcie0", "pcie1", "pciephy0", "pciephy1",
          "pcie_intc0", "pcie_intc1", "pcie_eint"}
DISABLED = ["pcie0", "pcie1", "pciephy0", "pciephy1", "pcie_eint"]
# Host: fallback mt8196-pcie obrigatorio no binding upstream
# pci/mediatek-pcie-gen3.yaml (items [mt6991, mt8196]), gate G1.
COMPAT = {
    "pcie0": ["mediatek,mt6991-pcie", "mediatek,mt8196-pcie"],
    "pcie1": ["mediatek,mt6991-pcie", "mediatek,mt8196-pcie"],
    "pciephy0": ["mediatek,mt6991-pcie-phy"],
    "pciephy1": ["mediatek,mt6991-pcie-phy"],
    "pcie_eint": ["mediatek,pcie-eint-wake"],
}
# reg = <0 base 0 size> (2 celulas de endereco/tamanho, soc)
REG = {
    "pcie0": [(0x16910000, 0x4000)],
    "pcie1": [(0x16940000, 0x4000)],
    "pciephy0": [(0x16900000, 0x10000), (0x16920000, 0x10000)],
    "pciephy1": [(0x16930000, 0x10000), (0x16950000, 0x10000)],
}
REG_NAMES = {"pcie0": ["pcie-mac"], "pcie1": ["pcie-mac"],
             "pciephy0": ["sif", "ckm"], "pciephy1": ["sif", "ckm"]}
PHYS = {"pcie0": "pciephy0", "pcie1": "pciephy1"}  # sem cruzamento
DOMAIN = {"pcie0": 0, "pcie1": 1}
SPI = {"pcie0": 337, "pcie1": 338}
# ranges: (cpu_base, tamanho); janelas contiguas, sem overlap
RANGES = {"pcie0": (0x50000000, 0x08000000),
          "pcie1": (0x58000000, 0x18000000)}
FLAGS = {"pcie0": {"mediatek,peri-reset-dis", "mediatek,dvfs-req-dis",
                   "mediatek,suspend-mode-l12"},
         "pcie1": {"mediatek,peri-reset-dis", "mediatek,dvfs-req-dis"}}
LANES = {"pciephy0": 1, "pciephy1": 2}
# providers nao portados: prop presente = phandle pendurado/probe
# meio-alimentado. Adicionar exige driver+provider medidos.
FORBIDDEN = ["clocks", "clock-names", "resets", "reset-names",
             "power-domains", "power-domain-names", "pinctrl-names",
             "nvmem", "nvmem-cells", "interrupt-parent",
             "assigned-clocks", "assigned-clock-rates",
             "assigned-clock-parents", "wakeup-source"]
# pinctrl-<n> qualquer estado (0..N), nao so pinctrl-0
PINCTRL_RE = r"(?<![\w#-])pinctrl-\d+\s*="


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def node_block(text, label):
    """Bloco { ... } do no com esse label (brace-match), ou None."""
    m = re.search(rf"\b{re.escape(label)}\s*:\s*[\w@-]+\s*\{{", text)
    if not m:
        return None
    depth, i = 0, m.end() - 1
    while i < len(text):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return text[m.end():i]
        i += 1
    return None


def cells(block, prop):
    # (?<![\w#-]) e nao \b: props #address-cells comecam com #
    m = re.search(rf"(?<![\w#-]){re.escape(prop)}\s*=\s*<([^>]*)>\s*;",
                  block)
    if not m:
        return None
    out = []
    for tok in m.group(1).split():
        try:
            out.append(int(tok, 0))
        except ValueError:
            return None
    return out


def reg_pairs(block):
    """reg = <0 base 0 size>[, <0 base 0 size>]; -> [(base, size)]"""
    m = re.search(r"(?<![\w#-])reg\s*=\s*([^;]*);", block)
    if not m:
        return None
    pairs = []
    for group in re.findall(r"<([^>]*)>", m.group(1)):
        vals = [int(t, 0) for t in group.split()]
        if len(vals) != 4 or vals[0] != 0 or vals[2] != 0:
            return None
        pairs.append((vals[1], vals[3]))
    return pairs or None


def strings(block, prop):
    m = re.search(rf"\b{re.escape(prop)}\s*=\s*([^;]*);", block)
    if not m:
        return None
    return re.findall(r'"([^"]*)"', m.group(1))


def check_text(pcie, rodin=None, soc=None):
    """Retorna lista de erros (vazia = PASS). Textos crus, com comentarios."""
    errs = []
    body = strip_comments(pcie)
    found = re.findall(r"\b(pcie\w*|pciephy\w*|pcie_\w+)\s*:\s*[\w@-]+\s*\{",
                       body)
    if set(found) != LABELS or len(found) != len(LABELS):
        errs.append(f"labels {sorted(found)} != {sorted(LABELS)} "
                    "(pcie2/pciephy2 nao sao fiados no rodin)")
    if re.search(r'status\s*=\s*"okay"', body):
        errs.append('status="okay" no fragmento pcie (flip proibido)')
    # Sem ancora de inicio de linha: "status=...; clocks=...;" na
    # mesma linha e prop valida p/ o dtc e escapava do gate.
    for prop in FORBIDDEN:
        if re.search(rf"(?<![\w#-]){re.escape(prop)}\s*[=;]", body):
            errs.append(f"prop de provider nao portado presente: {prop}")
    if re.search(PINCTRL_RE, body):
        errs.append("prop de provider nao portado presente: pinctrl-<n>")
    # /delete-property/ status; apaga o disabled no dtc (sem status
    # o no nasce okay) sem tocar no texto que este gate le. O
    # fragmento e so pcie: nenhuma diretiva delete e legitima nele.
    if re.search(r"/delete-(?:node|property)/", body):
        errs.append("/delete-node|property/ no fragmento pcie "
                    "(apaga status/no fora do texto checado)")
    # Nos sem label escapam da checagem de labels: pcie@ extra sem
    # status nasce okay. Contagem exata de nos por nome.
    for pat, want, nome in ((r"(?<![\w-])pcie@[0-9a-f]+\s*\{", 2, "pcie@"),
                            (r"(?<![\w-])phy@169[0-9a-f]+\s*\{", 2, "phy@169"),
                            (r"(?<![\w-])pcie-eint\s*\{", 1, "pcie-eint"),
                            (r"(?<![\w-])interrupt-controller\s*\{", 2,
                             "interrupt-controller")):
        got = len(re.findall(pat, body))
        if got != want:
            errs.append(f"nos {nome} no fragmento: {got} != {want}")
    blocks = {}
    for label in LABELS:
        blocks[label] = node_block(body, label)
        if blocks[label] is None:
            errs.append(f"no ausente ou sem fechamento: {label}")
    for label in DISABLED:
        blk = blocks.get(label) or ""
        if strings(blk, "status") != ["disabled"]:
            errs.append(f"{label}: status != disabled")
        if strings(blk, "compatible") != COMPAT[label]:
            errs.append(f"{label}: compatible != {COMPAT[label]}")
    for label, want in REG.items():
        pairs = reg_pairs(blocks.get(label) or "")
        if pairs != want:
            errs.append(f"{label}: reg {pairs} != {want}")
        if strings(blocks.get(label) or "", "reg-names") != REG_NAMES[label]:
            errs.append(f"{label}: reg-names != {REG_NAMES[label]}")
    for label in ("pcie0", "pcie1"):
        blk = blocks.get(label) or ""
        if not re.search(rf"phys\s*=\s*<&{PHYS[label]}>\s*;", blk):
            errs.append(f"{label}: phys != <&{PHYS[label]}>")
        if strings(blk, "phy-names") != ["pcie-phy"]:
            errs.append(f"{label}: phy-names != pcie-phy")
        if cells(blk, "linux,pci-domain") != [DOMAIN[label]]:
            errs.append(f"{label}: linux,pci-domain != {DOMAIN[label]}")
        irq = re.search(r"interrupts\s*=\s*<\s*GIC_SPI\s+(\d+)\s+"
                        r"IRQ_TYPE_LEVEL_HIGH\s*>", blk)
        if not irq or int(irq.group(1)) != SPI[label]:
            errs.append(f"{label}: interrupts != GIC_SPI {SPI[label]} LEVEL_HIGH")
        rng = re.search(r"ranges\s*=\s*<([^>]*)>\s*;", blk, flags=re.S)
        vals = ([int(t, 0) for t in rng.group(1).split()]
                if rng else [])
        # <0x82000000 0 cpu_base 0 cpu_base 0 tamanho>; celulas
        # altas (1/3/5) tem que ser 0, senao a janela muda de lugar
        if (len(vals) != 7 or vals[0] != 0x82000000
                or vals[1] or vals[3] or vals[5]
                or (vals[2], vals[6]) != RANGES[label]
                or vals[4] != vals[2]):
            errs.append(f"{label}: ranges != cpu {RANGES[label]}")
        flags = {f for f in FLAGS["pcie0"] | FLAGS["pcie1"]
                 if re.search(rf"(?<![\w#-]){re.escape(f)}\s*;", blk)}
        if flags != FLAGS[label]:
            errs.append(f"{label}: flags mediatek,* {sorted(flags)} "
                        f"!= {sorted(FLAGS[label])}")
        intc = f"pcie_intc{DOMAIN[label]}"
        pins = re.findall(rf"<0 0 0 (\d+) &{intc} (\d+)>", blk)
        # Entrada extra fora do formato de pino nao aparece em pins:
        # contar todas as entradas <...> da prop, nao so as casadas.
        imap = re.search(r"(?<![\w#-])interrupt-map\s*=\s*([^;]*);", blk)
        entries = re.findall(r"<[^>]*>", imap.group(1)) if imap else []
        if len(entries) != 4 or \
                pins != [("1", "0"), ("2", "1"), ("3", "2"), ("4", "3")]:
            errs.append(f"{label}: interrupt-map != pinos 1-4 -> &{intc} 0-3")
        if cells(blk, "#address-cells") != [3] or \
                cells(blk, "#size-cells") != [2] or \
                cells(blk, "#interrupt-cells") != [1]:
            errs.append(f"{label}: #address/#size/#interrupt-cells != 3/2/1")
        if strings(blk, "device_type") != ["pci"]:
            errs.append(f'{label}: device_type != "pci"')
        if cells(blk, "bus-range") != [0, 0xFF]:
            errs.append(f"{label}: bus-range != <0x00 0xff>")
        if cells(blk, "interrupt-map-mask") != [0, 0, 0, 7]:
            errs.append(f"{label}: interrupt-map-mask != <0 0 0 7> "
                        "(INTx pinos 1-4 nao roteiam)")
    for label in ("pcie_intc0", "pcie_intc1"):
        blk = blocks.get(label) or ""
        if not re.search(r"(?<![\w#-])interrupt-controller\s*;", blk):
            errs.append(f"{label}: sem bare interrupt-controller; "
                        "(no nao e interrupt-controller)")
        if cells(blk, "#address-cells") != [0] or \
                cells(blk, "#interrupt-cells") != [1]:
            errs.append(f"{label}: #address/#interrupt-cells != 0/1")
    if cells(blocks.get("pcie0") or "", "max-link-speed") != [3]:
        errs.append("pcie0: max-link-speed != <3> (valor da placa)")
    if "max-link-speed" in (blocks.get("pcie1") or ""):
        errs.append("pcie1: max-link-speed presente (vendor nao declara)")
    for label, lanes in LANES.items():
        if cells(blocks.get(label) or "", "num-lanes") != [lanes]:
            errs.append(f"{label}: num-lanes != {lanes}")
        if cells(blocks.get(label) or "", "#phy-cells") != [0]:
            errs.append(f"{label}: #phy-cells != 0")
    eint = blocks.get("pcie_eint") or ""
    if re.search(r"\binterrupts\s*=", eint):
        errs.append("pcie_eint: interrupts presente (IRQ145 nao roteia: "
                    "gap EINT 131-234, ver comentario no fragmento)")
    base0, size0 = RANGES["pcie0"]
    if base0 + size0 != RANGES["pcie1"][0]:
        errs.append("ranges pcie0/pcie1 nao contiguas (overlap/gap)")
    # Override fora do fragmento, board E soc: &label, &{/path} e
    # reabertura por path (soc { pcie@16910000 { ... } }) fundem no
    # mesmo no p/ o dtc; so o &pcie* no board era checado.
    for nome, texto in (("board DTS", rodin), ("mt6899.dtsi", soc)):
        if texto is None:
            continue
        limpo = strip_comments(texto)
        over = re.findall(r"&(pcie\w*)\s*\{", limpo)
        over += re.findall(r"&\{[^}]*?(pcie[^}]*)\}", limpo)
        over += re.findall(r"(?<![\w-])((?:pcie|phy)@169[0-9a-f]*|"
                           r"pcie-eint)\s*\{", limpo)
        over += re.findall(r"/delete-(?:node|property)/\s*[^;]*?(pcie\w*)",
                           limpo)
        if over:
            errs.append(f"override pcie no {nome}: {over} "
                        "(flip so com driver + OK do Deivison)")
    if soc is not None:
        inc = strip_comments(soc).count('#include "mt6899-pcie.dtsi"')
        if inc != 1:
            errs.append(f"mt6899.dtsi inclui mt6899-pcie.dtsi {inc}x != 1")
    return errs


def main(argv):
    root = Path(__file__).resolve().parent.parent
    dts = root / "arch/arm64/boot/dts/mediatek"
    paths = {"pcie": dts / "mt6899-pcie.dtsi",
             "rodin": dts / "mt6899-rodin.dts",
             "soc": dts / "mt6899.dtsi"}
    fragment_only = "--fragment-only" in argv
    texts = {}
    for key, path in paths.items():
        if fragment_only and key != "pcie":
            texts[key] = None
        elif not path.is_file():
            print(f"FAIL: arquivo ausente: {path}", file=sys.stderr)
            return 1
        else:
            texts[key] = path.read_text()
    errs = check_text(texts["pcie"], texts["rodin"], texts["soc"])
    for err in errs:
        print(f"FAIL: {err}", file=sys.stderr)
    if errs:
        return 1
    print("PASS: pcie mt6991 disabled (pcie0/1+phy0/1+eint, sem "
          "providers, sem override no board) NAO-FLASHABLE HW=0/190")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
