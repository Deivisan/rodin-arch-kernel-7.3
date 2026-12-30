#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Bounds do indice de phandle clocks=<&provider N> (rodin 7.3).

Fail-closed, host-only, NAO-FLASHABLE (HW=0/190): os checkers
existentes conferem aridade (#clock-cells, check-rodin-phandles /
-arity-clock-irq-names) e ids do header entre si
(check-rodin-clocks-provider), mas nenhum cruza o indice N que o
consumidor DTS escreve contra o conjunto/contagem declarada do
provider. Um clocks=<&dispsys1_config_clk 54> ou
<&apmixedsys_clk 11> passava em tudo e so deferia para sempre
(provider nunca registra esse id) num flip futuro.

Regras, para clocks/assigned-clocks/assigned-clock-parents de
todo mt6899*.dts/dtsi em arch/arm64/boot/dts/mediatek/:
- provider &label tem de existir e declarar #clock-cells;
  o especificador tem exatamente esse numero de celulas;
  o valor inteiro tem de ser so grupos <...> separados por
  virgula: macro/bare-phandle/string fora de <...> (ex.:
  clocks = RODIN_BAD_CLK; com a macro expandindo p/
  <&topckgen_clk 999> no cpp) reprova, senao o especificador
  some do checker mas continua real p/ o dtc;
- #clock-cells=<0>: nenhum indice (fixed-clock);
- #clock-cells=<1>: o indice (numerico ou macro CLK_* dos
  dt-bindings) tem de pertencer ao conjunto declarado:
  topckgen/apmixedsys = ids CLK_TOP_*/CLK_APMIXED_* do
  mt6899-clk.h, sempre < *_NR_CLK (buraco nao definido =
  clock nao registrado, reprova; nao basta estar < NR);
  dispsys/dispsys1/ovlsys = ids CLK_MMSYS0_*/CLK_MMSYS1_*/
  CLK_OVLSYS_* do mt6899-mmsys-clk.h (sem NR declarado, o
  conjunto definido e o bound);
  macro de outro namespace reprova mesmo se o valor couber;
- clock-output-names do provider, quando presente, limita o
  indice a len(nomes) e tem de casar com *_NR_CLK;
- provider sem contagem declarada em header/binding
  (imp_iic_wrap_*, pericfg_ao): so os indices ja descritos no DTS sao
  aceitos (pin abaixo); indice novo reprova ate declarar a
  contagem no header/binding, nunca inventar bound;
- provider referenciado sem bound conhecido reprova;
  provider com #clock-cells>=1 sem bound e sem consumidor
  e listado como nota (infra/pericfg/afe_clk hoje);
- corpus vazio ou zero consumidores reprova (anti skip);
- override por referencia &label/&{/caminho} { ... } que
  toque #clock-cells/clock-output-names (ou os apague),
  /delete-node/ de provider (por label ou caminho) e
  qualquer #clock-cells/clock-output-names fora do nivel 1
  de um no definidor rotulado reprovam: o merge do dtc
  (inclusive reabertura por caminho, / { soc {
  clock-controller@... { ... } } }) mudaria o provider
  efetivo sem o checker ver (a ordem de include entre
  arquivos nao e modelada aqui). Override que so muda
  status etc. continua aceito.
"""
import re
import sys
from pathlib import Path

# label do provider -> prefixo dos ids declarados no header
HEADER_BOUNDS = {
    "topckgen_clk": "CLK_TOP_",
    "apmixedsys_clk": "CLK_APMIXED_",
    "dispsys_config_clk": "CLK_MMSYS0_",
    "dispsys1_config_clk": "CLK_MMSYS1_",
    "ovlsys_config_clk": "CLK_OVLSYS_",
}
# sem contagem declarada: pin dos indices ja no DTS (i2c main/
# dma; pericfg 38 = vendor CLK_PERAOP_DMA_B_I2C, so em comentario)
PINNED = {
    "imp_iic_wrap_c_clk": {1},
    "imp_iic_wrap_s_clk": {1},
    "imp_iic_wrap_w_clk": {1},
    "imp_iic_wrap_n_clk": {3},
    "pericfg_ao_clk": {38},
}
CONSUMER_PROPS = ("clocks", "assigned-clocks", "assigned-clock-parents")


def strip_comments(text):
    """Remove comentarios fora de strings: "/*" numa string nao
    abre comentario (senao clocks entre "/*" e "*/" some do
    checker mas continua real p/ o dtc)."""
    out, i, in_str = [], 0, False
    while i < len(text):
        c = text[i]
        if in_str:
            out.append(c)
            if c == "\\" and i + 1 < len(text):
                out.append(text[i + 1])
                i += 2
                continue
            in_str = c != '"'
            i += 1
        elif c == '"':
            in_str = True
            out.append(c)
            i += 1
        elif text.startswith("/*", i) and "*/" in text[i + 2:]:
            end = text.index("*/", i + 2) + 2
            out.append(" " + "\n" * text.count("\n", i, end))
            i = end
        elif text.startswith("//", i):
            end = text.find("\n", i)
            out.append(" ")
            i = len(text) if end < 0 else end
        else:
            out.append(c)
            i += 1
    return "".join(out)


def parse_defines(text):
    out = {}
    for name, val in re.findall(
            r"^#define\s+(CLK_[A-Z0-9_]+)\s+(0[xX][0-9a-fA-F]+|\d+)\s*$",
            text, flags=re.M):
        out[name] = int(val, 0)
    return out


def mask_strings(text):
    """Apaga o conteudo das strings preservando o comprimento
    (posicoes continuam validas no texto original)."""
    return re.sub(r'"[^"]*"',
                  lambda m: '"' + " " * (len(m.group(0)) - 2) + '"',
                  text)


def top_level_text(body):
    """Texto do nivel 1 do corpo do no, sem filhos aninhados:
    #clock-cells de um filho nao e o do provider."""
    out, depth = [], 1
    for c, mc in zip(body, mask_strings(body)):
        if mc == "{":
            depth += 1
        elif mc == "}":
            depth -= 1
        elif depth == 1:
            out.append(c)
    return "".join(out)


def parse_providers(text):
    """label -> (cells, n_output_names|None) do bloco do no."""
    providers = {}
    masked = mask_strings(text)
    for m in re.finditer(r"\b([a-z][a-z0-9_]*)\s*:\s*[^{};]+\{", masked):
        label, depth, i = m.group(1), 1, m.end()
        while i < len(text) and depth:
            depth += {"{": 1, "}": -1}.get(masked[i], 0)
            i += 1
        body = top_level_text(text[m.end():i - 1])
        cells = re.search(r"#clock-cells\s*=\s*<\s*(\d+)\s*>", body)
        if not cells:
            continue
        names = re.search(r"clock-output-names\s*=\s*([^;]+);", body)
        n_names = len(re.findall(r'"[^"]*"', names.group(1))) \
            if names else None
        if label in providers and providers[label] != \
                (int(cells.group(1)), n_names):
            providers[label] = ("dup", None)
        else:
            providers[label] = (int(cells.group(1)), n_names)
    return providers


def reference_overrides(text):
    """(label, corpo, inicio, fim) de blocos de override dtc
    &label { ... } e &{/caminho} { ... } (referencia por
    caminho muda o mesmo no, sem label p/ o checker seguir).

    Strings sao mascaradas antes p/ chave dentro de string
    nao quebrar o casamento de chaves; o chamador passa texto
    ja mascarado, entao inicio/fim valem nele.
    """
    text = mask_strings(text)
    out = []
    for m in re.finditer(r"&(?:([a-z][a-z0-9_]*)|\{([^}]*)\})\s*\{",
                         text):
        depth, i = 1, m.end()
        while i < len(text) and depth:
            depth += {"{": 1, "}": -1}.get(text[i], 0)
            i += 1
        label = m.group(1) or "{" + m.group(2).strip() + "}"
        out.append((label, text[m.end():i - 1], m.end(), i - 1))
    return out


def labeled_body_top_positions(text):
    """Posicoes no nivel 1 do corpo de nos rotulados
    label: no { ... } (texto com strings mascaradas).

    #clock-cells/clock-output-names so sao legitimos ai, no
    no definidor; em filho aninhado ou em no reaberto por
    caminho sao merge que muda o provider efetivo.
    """
    covered = set()
    for m in re.finditer(r"\b([a-z][a-z0-9_]*)\s*:\s*[^{};]+\{", text):
        depth, i = 1, m.end()
        while i < len(text) and depth:
            c = text[i]
            if c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
            elif depth == 1:
                covered.add(i)
            i += 1
    return covered


def check(dts_texts, header_texts):
    errors, notes = [], []
    defines = {}
    for text in header_texts.values():
        defines.update(parse_defines(text))
    if not defines:
        errors.append("nenhum #define CLK_* nos headers")
    providers = {}
    for fname, text in dts_texts.items():
        for label, spec in parse_providers(strip_comments(text)).items():
            if spec[0] == "dup" or (label in providers
                                    and providers[label] != spec):
                errors.append(f"{fname}: provider {label} duplicado/"
                              "divergente")
            providers[label] = spec
    if not providers:
        errors.append("nenhum provider #clock-cells no corpus DTS")
    for fname, raw in sorted(dts_texts.items()):
        text = strip_comments(raw)
        clean = mask_strings(text)
        overrides = reference_overrides(clean)
        for label, body, _, _ in overrides:
            if re.search(r"#clock-cells|clock-output-names", body):
                errors.append(
                    f"{fname}: override &{label} toca "
                    "#clock-cells/clock-output-names (provider "
                    "efetivo diverge do no definidor)")
        covered = labeled_body_top_positions(clean)
        for m in re.finditer(r"#clock-cells|clock-output-names",
                             clean):
            if m.start() in covered:
                continue
            if any(s <= m.start() < e for _, _, s, e in overrides):
                continue  # ja reprovado no override acima
            errors.append(
                f"{fname}: {m.group(0)} fora de no definidor "
                "rotulado (merge por caminho/reabertura muda o "
                "provider efetivo)")
        for label in re.findall(
                r"/delete-node/\s*&([a-z][a-z0-9_]*)\s*;", text):
            if label in providers:
                errors.append(f"{fname}: /delete-node/ &{label} "
                              "apaga provider conferido")
        for path in re.findall(r"/delete-node/\s*&\{([^}]*)\}\s*;",
                               text):
            errors.append(f"{fname}: /delete-node/ "
                          f"&{{{path.strip()}}} por caminho nao "
                          "resolvido (pode apagar provider "
                          "conferido)")

    bounds = {}
    for label, prefix in HEADER_BOUNDS.items():
        ids = {v for k, v in defines.items()
               if k.startswith(prefix) and not k.endswith("_NR_CLK")}
        nr = defines.get(prefix + "NR_CLK")
        if not ids:
            errors.append(f"{label}: sem ids {prefix}* no header")
        if nr is not None and ids and max(ids) >= nr:
            errors.append(f"{label}: id {max(ids)} >= {prefix}NR_CLK={nr}")
        bounds[label] = ids
        if label in providers and nr is not None:
            n_names = providers[label][1]
            if n_names is not None and n_names != nr:
                errors.append(f"{label}: clock-output-names={n_names} "
                              f"!= {prefix}NR_CLK={nr}")
    bounds.update(PINNED)

    consumers = 0
    referenced = set()
    for fname, raw in sorted(dts_texts.items()):
        text = strip_comments(raw)
        for prop in CONSUMER_PROPS:
            for m in re.finditer(rf"(?<![-\w]){prop}\s*=\s*([^;]+);",
                                 text):
                value = m.group(1)
                groups = re.findall(r"<([^>]*)>", value)
                residue = re.sub(r"<[^>]*>", "", value)
                residue = re.sub(r"(?m)^\s*#.*$", "", residue)
                if not groups or residue.strip(" \t\r\n,"):
                    errors.append(
                        f"{fname}: {prop} valor fora de <...> nao "
                        f"conferido: {value.strip()!r} (macro/bare/"
                        "string esconde especificador do checker, "
                        "mas o cpp/dtc o ve)")
                for grp in groups:
                    toks = grp.split()
                    if not toks or not toks[0].startswith("&"):
                        errors.append(f"{fname}: {prop} sem phandle "
                                      f"<{grp.strip()}>")
                        continue
                    label, args = toks[0][1:], toks[1:]
                    consumers += 1
                    referenced.add(label)
                    if label not in providers:
                        errors.append(f"{fname}: {prop} provider "
                                      f"&{label} inexistente/sem "
                                      "#clock-cells")
                        continue
                    cells, n_names = providers[label]
                    if len(args) != cells:
                        errors.append(f"{fname}: {prop} <&{label} "
                                      f"{' '.join(args)}> tem "
                                      f"{len(args)} celulas, "
                                      f"#clock-cells=<{cells}>")
                        continue
                    if cells == 0:
                        continue
                    if cells != 1:
                        errors.append(f"{fname}: &{label} "
                                      f"#clock-cells=<{cells}> sem "
                                      "bound conhecido")
                        continue
                    tok = args[0]
                    if re.fullmatch(r"0[xX][0-9a-fA-F]+|\d+", tok):
                        idx = int(tok, 0)
                    elif tok in defines:
                        prefix = HEADER_BOUNDS.get(label)
                        if prefix is None or not tok.startswith(prefix):
                            errors.append(f"{fname}: {prop} macro {tok} "
                                          f"fora do namespace de "
                                          f"&{label}")
                            continue
                        idx = defines[tok]
                    else:
                        errors.append(f"{fname}: {prop} indice {tok!r} "
                                      "nao numerico nem macro CLK_* "
                                      "conhecida")
                        continue
                    if label not in bounds:
                        errors.append(f"{fname}: {prop} &{label} {idx} "
                                      "sem bound declarado (header/"
                                      "binding) nem pin")
                    elif idx not in bounds[label]:
                        errors.append(
                            f"{fname}: {prop} <&{label} {idx}> fora "
                            f"do conjunto declarado "
                            f"{sorted(bounds[label])}")
                    if n_names is not None and idx >= n_names:
                        errors.append(f"{fname}: {prop} <&{label} "
                                      f"{idx}> >= clock-output-names"
                                      f" ({n_names})")
    if consumers == 0:
        errors.append("zero consumidores clocks no corpus (skip?)")
    for label, (cells, _) in sorted(providers.items()):
        if cells != 0 and label not in bounds \
                and label not in referenced:
            notes.append(f"provider &{label} #clock-cells=<{cells}> "
                         "sem bound declarado e sem consumidor")
    return errors, notes, consumers, providers


def main(argv):
    root = Path(argv[1]) if len(argv) > 1 else \
        Path(__file__).resolve().parent.parent
    dts_dir = root / "arch/arm64/boot/dts/mediatek"
    dts = {p.name: p.read_text()
           for p in sorted(dts_dir.glob("mt6899*.dts*"))}
    hdr_dir = root / "include/dt-bindings/clock"
    hdrs = {n: (hdr_dir / n).read_text()
            for n in ("mt6899-clk.h", "mt6899-mmsys-clk.h")}
    errors, notes, consumers, providers = check(dts, hdrs)
    for note in notes:
        print(f"NOTA: {note}")
    if errors:
        for err in errors:
            print(f"FAIL: {err}")
        return 1
    print(f"PASS: {consumers} especificadores clocks, "
          f"{len(providers)} providers, indices dentro do bound")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
