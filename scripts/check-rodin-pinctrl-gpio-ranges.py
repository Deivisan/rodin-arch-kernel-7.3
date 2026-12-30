#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Gate gpio-ranges/pin groups MT6899 (rodin 7.3). NAO-FLASHABLE, HW=0.

Dedupe (base 134af0a): check-rodin-pinctrl-binding-dt.py ja pina o
valor exato gpio-ranges = <&pio 0 0 235> dentro de mt6899.dtsi;
check-rodin-pinmux-conflitos-v2.py ja exige que todo macro PINMUX
usado exista no pinfunc; check-rodin-pinmux-claims.py ja zera
pinctrl-N, pin em 2 grupos e pinconf. Nada disso olha o ESCOPO:

  - um segundo gpio-ranges em qualquer outro fragmento (override
    &pio { gpio-ranges = <&pio 0 200 35>, <&pio 200 0 35>; }; num
    mt6899-*.dtsi posterior) substitui a faixa unica por faixas
    sobrepostas/com furo sem tocar mt6899.dtsi -- dtc aceita, o
    binding-dt continua verde e so o probe (que nunca roda, pio
    disabled) recusaria;
  - gpio-ranges-group-names / ngpios / gpio-line-names redefinem
    contagem/nomes de GPIO sem medicao vendor;
  - /delete-property/ de gpio-ranges/gpio-controller/#gpio-cells
    apaga a faixa depois de descrita;
  - grupo generico function = "..." / groups = "..." (estilo
    pinmux generico) escapa da validacao pinmux do driver e dos
    checkers de macro;
  - referencia &<label>_pins fora da definicao e consumidor de
    grupo por propriedade que nao e pinctrl-N (claims so zera
    pinctrl-N); grupo definido 2x ou sem exatamente 1 pinmux idem.

Este gate exige, em todo .dts/.dtsi de mediatek/ (comentarios fora):
  - exatamente 1 gpio-ranges, em mt6899.dtsi, celulas parseadas
    <&pio 0 0 NPINS> com NPINS lido de MT6899_NPINS no header do
    driver: faixa unica [0, NPINS) sem sobreposicao nem furo;
  - zero gpio-ranges-group-names/ngpios/gpio-line-names e zero
    /delete-property/ das props acima;
  - zero function=/groups= genericos;
  - labels *_pins de mt6899-pinmux.dtsi unicos, nome de no unico,
    exatamente 1 propriedade pinmux por grupo, zero referencia
    &*_pins em qualquer fragmento.
Arquivo/pattern ausente e FAIL, nunca skip.
Uso: check-rodin-pinctrl-gpio-ranges.py [--root <tree>] | [<tree>]
"""
import argparse
import re
import sys
from pathlib import Path

MEDIATEK = Path("arch/arm64/boot/dts/mediatek")
DTSI = MEDIATEK / "mt6899.dtsi"
PINMUX = MEDIATEK / "mt6899-pinmux.dtsi"
HDR = Path("drivers/pinctrl/mediatek/pinctrl-mt6899.h")
FORBIDDEN = ["gpio-ranges-group-names", "ngpios", "gpio-line-names"]
DELETE_FORBIDDEN = ["gpio-ranges", "gpio-controller", "#gpio-cells"]


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def check_root(root):
    root = Path(root)
    errs = []
    for rel in (DTSI, PINMUX, HDR):
        if not (root / rel).is_file():
            errs.append(f"ausente: {rel}")
    if errs:
        return errs
    m = re.search(r"^#define\s+MT6899_NPINS\s+(\d+)\s*$",
                  (root / HDR).read_text(), re.M)
    if not m:
        return ["MT6899_NPINS nao encontrado no header do driver"]
    npins = int(m.group(1))

    # Todo .dts/.dtsi sob mediatek/ (recursivo), nao so mt6899*: um
    # fragmento incluido com outro nome (ex.: rodin-pio-override.dtsi
    # via #include no board .dts) escapava de todos os gates acima.
    frags = sorted(p for p in (root / MEDIATEK).rglob("*.dts*")
                   if p.suffix in (".dts", ".dtsi"))
    if not frags:
        return ["nenhum fragmento .dts/.dtsi em mediatek/"]
    texts = {p.relative_to(root / MEDIATEK).as_posix():
             strip_comments(p.read_text()) for p in frags}

    # --- gpio-ranges: exatamente uma, em mt6899.dtsi, tiling exato
    found = []
    for name, text in texts.items():
        for mm in re.finditer(r"gpio-ranges\s*=\s*([^;]+);", text):
            found.append((name, re.sub(r"\s+", " ", mm.group(1)).strip()))
    if len(found) != 1:
        errs.append(f"gpio-ranges x{len(found)} em mediatek/ "
                    f"(esperado exatamente 1): {found}")
    else:
        name, value = found[0]
        if name != DTSI.name:
            errs.append(f"gpio-ranges fora de mt6899.dtsi: {name}")
        cells = re.fullmatch(r"<&pio (\d+) (\d+) (\d+)>", value)
        if not cells:
            errs.append(f"gpio-ranges nao e faixa unica <&pio a b c>: "
                        f"<{value}> (split/sobreposicao/furo nao provado)")
        else:
            pbase, gbase, count = (int(cells.group(i)) for i in (1, 2, 3))
            if (pbase, gbase, count) != (0, 0, npins):
                errs.append(f"gpio-ranges <&pio {pbase} {gbase} {count}> "
                            f"!= <&pio 0 0 {npins}> (MT6899_NPINS): faixa "
                            f"nao cobre [0,{npins}) sem furo/sobreposicao")

    for name, text in texts.items():
        for prop in FORBIDDEN:
            if re.search(rf"(?<![\w-]){re.escape(prop)}\s*=", text):
                errs.append(f"{name}: {prop} presente (contagem/nome de "
                            f"GPIO sem medicao vendor)")
        for prop in DELETE_FORBIDDEN:
            if re.search(rf"/delete-property/\s*{re.escape(prop)}\b", text):
                errs.append(f"{name}: /delete-property/ {prop} apaga a "
                            f"descricao gpio depois do fato")
        for prop in ("function", "groups"):
            if re.search(rf"(?:^|[{{;])\s*{prop}\s*=", text, re.M):
                errs.append(f"{name}: {prop} = generico escapa da "
                            f"validacao pinmux do driver/checkers")
        for ref in re.findall(r"&(\w+_pins)\b", text):
            errs.append(f"{name}: referencia &{ref} fora da definicao "
                        f"(consumidor de grupo sem pinctrl-N provado)")

    # --- pin groups: label/no unicos, 1 pinmux por grupo
    groups = re.findall(r"(\w+_pins):\s*([\w-]+)\s*\{([^{}]*)\}",
                        texts[PINMUX.name])
    if not groups:
        errs.append("nenhum grupo *_pins em mt6899-pinmux.dtsi")
    labels = [g[0] for g in groups]
    nodes = [g[1] for g in groups]
    for kind, seq in (("label", labels), ("no", nodes)):
        dup = sorted({x for x in seq if seq.count(x) > 1})
        if dup:
            errs.append(f"grupo pinmux {kind} duplicado: {dup}")
    for label, node, body in groups:
        n = len(re.findall(r"(?<![\w-])pinmux\s*=", body))
        if n != 1:
            errs.append(f"grupo {label} ({node}): pinmux x{n} "
                        f"(esperado exatamente 1)")
    return errs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=None)
    ap.add_argument("root_pos", nargs="?", default=None)
    args = ap.parse_args()
    root = args.root or args.root_pos or Path(__file__).resolve().parent.parent
    errs = check_root(root)
    if errs:
        for e in errs:
            print(f"FAIL: {e}", file=sys.stderr)
        return 1
    print("PASS gpio-ranges unica <&pio 0 0 NPINS> sem override/split, "
          "sem group-names/ngpios/delete, grupos *_pins unicos 1 pinmux, "
          "sem function=/groups=/ref &*_pins")
    return 0


if __name__ == "__main__":
    sys.exit(main())
