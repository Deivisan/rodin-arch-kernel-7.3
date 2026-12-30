#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Gate fail-closed: clocks do codec MT6368 no DTS disabled (rodin 7.3).

HW=0/190, NAO-FLASHABLE, zero playback/DL0/FS19xx.  Codec real e o
MT6368; MT6363 e o PMIC principal, nao codec nem provider de clock
do codec.  Hoje mt6899-audio-codec-amp.dtsi tem so compatible +
status="disabled" nos nos codec/amp: nenhum clock, supply ou
dai-link fiado, e o binding rodin,mt6368-aw882xx.yaml fecha o resto.

Angulo novo vs gates existentes: check-rodin-audio-mt6368-aw882xx.py
baniu o token clocks no shape exato e check-rodin-clk-assigned-rates.py
baniu assigned-clock-* em mt6899{,-clocks,-rodin} (nao neste dtsi),
mas nenhum diagnosticava a COERENCIA de uma fiacao tentada: nomes sem
clock, clock sem nome, aridade clock-names x clocks, provider trocado
(ex.: &mt6363_*), rate fora do envelope das raizes, dai-link/clock sem
vaud18-supply, supply trocada.  Um armamento parcial passava como
"token proibido" generico -- ou, pior, uma lane futura que relaxasse o
shape para aceitar clocks herdaria zero validacao de aridade/rate.

Regras (comentarios removidos antes de medir; arquivo ausente = FAIL):
 1. codec/amp: exatamente os 2 nos, compatible exato, status disabled
    (okay/ausente/outro reprova nomeado);
 2. qualquer fiacao reprova hoje, mesmo coerente (enable e lane
    revisada com binding+medicao+OK nominal, nunca flip); fiacao
    incoerente reprova tambem pelo motivo especifico:
    - clock-names sem clocks = clock faltando; clocks sem
      clock-names = nome faltando; contagens diferentes = aridade;
      nome duplicado/invalido = clock trocado;
    - provider de clocks/assigned-clocks fora do conjunto definido
      (labels de mt6899-clocks.dtsi + raizes clk26m/clk13m/ulposc)
      = provider trocado/desconhecido (mt6363 incluso);
    - assigned-clock-rates sem assigned-clocks, aridade rates x
      assigned-clocks, rate 0 ou > 520 MHz (maior raiz do DTS,
      ulposc) = rate fora; clock-frequency no no do codec idem;
    - clocks ou dai-link presentes sem vaud18-supply = supply
      ausente (armamento parcial); supply que nao seja exatamente
      vaud18-supply = <&mt6368_vaud18> = supply trocada;
    - dai-link/sound-dai sem clocks = clock faltando com dai-link;
 3. providers em mt6899-clocks.dtsi: estrutura exata /{soc{...}}
    com so os labels definidos (no sem label/fragmento reprova),
    todos status="disabled", sem filhos (flip do provider reprova);
 4. raizes fixed-clock exatas clk26m=26M, clk13m=13M, ulposc=520M e
    rail mt6368_vaud18 unico, props exatas, sem always/boot-on, sem
    consumidor (&mt6368_vaud18) no dtsi de audio; zero mt6363 audio.
    Reabertura por referencia (&label { ... };) ou overlay
    (target = <&label>) de provider/raiz/vaud18 reprova: o dtc funde
    a reabertura na definicao original, entao status/rate/always-on
    mudavam sem tocar o bloco medido (fail-open provado lote 0403).

Uso: check-rodin-audio-mt6368-clocks.py [--root <repo>] | --self-test
"""
import argparse
import re
import sys
from pathlib import Path

DTS_DIR = "arch/arm64/boot/dts/mediatek"
AUDIO = "mt6899-audio-codec-amp.dtsi"
CLOCKS = "mt6899-clocks.dtsi"
MAIN = "mt6899.dtsi"
NODES = {
    "rodin_mt6368_codec": ("audio-codec-mt6368",
                           "mediatek,mt6368-codec-rodin"),
    "aw882xx_amp": ("audio-amplifier-aw882xx", "awinic,aw882xx-rodin"),
}
PROVIDERS = ("topckgen_clk", "infra_infracfg_ao_reg_clk",
             "apmixedsys_clk", "pericfg_ao_clk", "dispsys_config_clk",
             "dispsys1_config_clk", "ovlsys_config_clk")
ROOTS = {"clk26m": 26_000_000, "clk13m": 13_000_000,
         "ulposc": 520_000_000}
MAX_RATE = ROOTS["ulposc"]
ALLOWED_PROVIDERS = set(PROVIDERS) | set(ROOTS)


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    return re.sub(r"//[^\n]*", " ", text)


def split_body(body):
    """(props dict, [(header, child_body)]) na profundidade 0, ou None."""
    props, children, depth, in_str, start = {}, [], 0, False, 0
    header = cstart = None
    i = 0
    while i < len(body):
        c = body[i]
        if c == '"':
            in_str = not in_str
        elif not in_str and c == "{":
            if depth == 0:
                header, cstart = body[start:i].strip(), i + 1
            depth += 1
        elif not in_str and c == "}":
            depth -= 1
            if depth < 0:
                return None
            if depth == 0:
                children.append((header, body[cstart:i]))
                start = i + 1
        elif not in_str and c == ";" and depth == 0:
            stmt, start = body[start:i].strip(), i + 1
            if stmt:
                name, eq, value = stmt.partition("=")
                name = name.strip()
                if name in props:
                    return None
                props[name] = re.sub(r"\s+", " ", value.strip()) if eq \
                    else None
        i += 1
    if depth or in_str or body[start:].strip().strip(";"):
        return None
    return props, children


def phandle_specs(value):
    """[label, ...] de '<&a 1>, <&b>' ou '<&a 1 &b 2>'; None se invalido."""
    if value is None:
        return None
    cells = re.findall(r"<([^<>]*)>", value)
    if not cells or re.sub(r"<[^<>]*>", "", value).replace(",", "") \
            .strip():
        return None
    labels = []
    for cell in cells:
        toks = cell.split()
        if not toks:
            return None
        for tok in toks:
            if tok.startswith("&"):
                if not re.fullmatch(r"&[A-Za-z0-9_]+", tok):
                    return None
                labels.append(tok[1:])
            elif not re.fullmatch(r"0[xX][0-9a-fA-F]+|\d+", tok):
                return None
        if not toks[0].startswith("&"):
            return None
    return labels


def string_list(value):
    if value is None:
        return None
    names = re.findall(r'"([^"]*)"', value)
    if re.sub(r'"[^"]*"', "", value).replace(",", "").strip():
        return None
    return names


def int_cells(value):
    if value is None:
        return None
    m = re.fullmatch(r"<([\d\s]+)>", value.strip())
    return [int(x) for x in m.group(1).split()] if m else None


def block_of(text, label):
    """Corpo do no 'label: nome { ... }' (brace-match), ou None."""
    m = re.search(rf"\b{label}\s*:\s*[A-Za-z0-9_,.@+-]+\s*\{{", text)
    if not m:
        return None
    depth, i = 1, m.end()
    while i < len(text) and depth:
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        i += 1
    return text[m.end():i - 1] if depth == 0 else None


def check_node(label, props, children, fails):
    name, compat = NODES[label]
    if props.get("compatible") != f'"{compat}"':
        fails.append(f"{label}: compatible {props.get('compatible')!r} "
                     f"!= {compat!r} (MT6368 e o codec; MT6363 e PMIC)")
    status = props.get("status")
    if status != '"disabled"':
        fails.append(f"{label}: status {status!r} != \"disabled\" "
                     "(status okay/ausente = flip sem HW, HW=0)")
    for header, _ in children:
        fails.append(f"{label}: no filho {header!r} (dai-link/sound-dai "
                     "fiado sem clock/supply revisados = proibido)")

    clocks = phandle_specs(props["clocks"]) if "clocks" in props else None
    if "clocks" in props and clocks is None:
        fails.append(f"{label}: clocks nao parseavel (fail-closed)")
    names = string_list(props["clock-names"]) \
        if "clock-names" in props else None
    if "clock-names" in props and names is None:
        fails.append(f"{label}: clock-names nao parseavel (fail-closed)")
    if names is not None and clocks is None:
        fails.append(f"{label}: clock faltando: clock-names {names} "
                     "sem clocks")
    if clocks is not None and names is None:
        fails.append(f"{label}: clock-names ausente p/ clocks {clocks} "
                     "(nome faltando)")
    if clocks is not None and names is not None \
            and len(names) != len(clocks):
        fails.append(f"{label}: aridade clock-names {len(names)} != "
                     f"clocks {len(clocks)} (clock faltando/sobrando)")
    if names is not None:
        if len(set(names)) != len(names) or any(
                not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", n)
                for n in names):
            fails.append(f"{label}: clock-names {names} duplicado/"
                         "invalido (clock trocado)")
    for prop in ("clocks", "assigned-clocks",
                 "assigned-clock-parents"):
        if prop in props:
            specs = phandle_specs(props[prop])
            if specs is None:
                fails.append(f"{label}: {prop} nao parseavel "
                             "(fail-closed)")
            else:
                for prov in specs:
                    if prov not in ALLOWED_PROVIDERS:
                        fails.append(
                            f"{label}: provider trocado/desconhecido "
                            f"&{prov} em {prop} (so labels de "
                            "mt6899-clocks.dtsi + clk26m/clk13m/ulposc; "
                            "MT6363 e PMIC, nao provider do codec)")
                if len(set(specs)) != len(specs) and prop == "clocks":
                    fails.append(f"{label}: clocks {specs} com provider "
                                 "duplicado (clock trocado)")

    assigned = phandle_specs(props["assigned-clocks"]) \
        if "assigned-clocks" in props else None
    rates = int_cells(props["assigned-clock-rates"]) \
        if "assigned-clock-rates" in props else None
    if "assigned-clock-rates" in props and rates is None:
        fails.append(f"{label}: assigned-clock-rates nao parseavel "
                     "(fail-closed)")
    if rates is not None and assigned is None:
        fails.append(f"{label}: rate fora: assigned-clock-rates "
                     f"{rates} sem assigned-clocks")
    if rates is not None and assigned is not None \
            and len(rates) != len(assigned):
        fails.append(f"{label}: aridade assigned-clock-rates "
                     f"{len(rates)} != assigned-clocks "
                     f"{len(assigned)} (rate fora da aridade)")
    for rate in rates or []:
        if not 0 < rate <= MAX_RATE:
            fails.append(f"{label}: rate fora do envelope {rate} "
                         f"(0 < rate <= {MAX_RATE}, maior raiz ulposc)")
    if "clock-frequency" in props:
        freq = int_cells(props["clock-frequency"])
        if not freq or len(freq) != 1 or not 0 < freq[0] <= MAX_RATE:
            fails.append(f"{label}: rate fora: clock-frequency "
                         f"{props['clock-frequency']!r} invalida/"
                         "acima da maior raiz")
        else:
            fails.append(f"{label}: clock-frequency inventada no codec "
                         "(rate sem fonte vendor/medicao, HW=0)")

    supplies = {k: v for k, v in props.items() if k.endswith("-supply")}
    has_link = bool(children) or "dai-link" in props \
        or "sound-dai" in props
    if (clocks is not None or has_link) \
            and "vaud18-supply" not in supplies:
        fails.append(f"{label}: supply ausente com clock/dai-link "
                     "presente (armamento parcial: clock sem "
                     "vaud18-supply do MT6368)")
    if has_link and clocks is None:
        fails.append(f"{label}: clock faltando com dai-link presente "
                     "(link sem clock do codec)")
    for key, value in supplies.items():
        if key != "vaud18-supply" or \
                re.sub(r"\s+", "", value or "") != "<&mt6368_vaud18>":
            fails.append(f"{label}: supply trocada {key} = {value!r} "
                         "(unica coerente: vaud18-supply = "
                         "<&mt6368_vaud18>; MT6363 nao tem rail vaud)")

    extra = sorted(set(props) - {"compatible", "status"})
    if extra:
        fails.append(f"{label}: fiacao {extra} no DTS disabled "
                     "(mesmo coerente reprova hoje: enable exige "
                     "binding+medicao+OK nominal do DL0, HW=0)")


def check_texts(audio, clocks_dtsi, main):
    fails = []
    for name, text in ((AUDIO, audio), (CLOCKS, clocks_dtsi),
                       (MAIN, main)):
        if not text or not text.strip():
            fails.append(f"{name}: ausente ou vazio (fail-closed)")
    if fails:
        return fails
    audio_c = strip_comments(audio)
    clocks_c = strip_comments(clocks_dtsi)
    main_c = strip_comments(main)

    if "mt6363" in audio_c.lower():
        fails.append(f"{AUDIO}: mt6363 no dtsi de audio (PMIC "
                     "principal, nao codec/provider/supply do MT6368)")
    if "&mt6368_vaud18" in audio_c:
        fails.append(f"{AUDIO}: consumidor &mt6368_vaud18 fiado "
                     "(supply sem binding/constraint/OK do DL0)")

    parsed = split_body(audio_c)
    roots = split_body(parsed[1][0][1]) if parsed and not parsed[0] \
        and len(parsed[1]) == 1 and parsed[1][0][0] == "/" else None
    if roots is None or roots[0]:
        fails.append(f"{AUDIO}: estrutura nao parseavel/sem raiz / "
                     "limpa (fail-closed)")
    else:
        seen = set()
        for header, body in roots[1]:
            m = re.fullmatch(r"([A-Za-z0-9_]+)\s*:\s*"
                             r"([A-Za-z0-9_,.@+-]+)", header)
            if not m or m.group(1) not in NODES or m.group(1) in seen:
                fails.append(f"{AUDIO}: no inesperado/duplicado "
                             f"{header!r}")
                continue
            seen.add(m.group(1))
            if m.group(2) != NODES[m.group(1)][0]:
                fails.append(f"{AUDIO}: {m.group(1)} nome "
                             f"{m.group(2)!r} != "
                             f"{NODES[m.group(1)][0]!r}")
            inner = split_body(body)
            if inner is None:
                fails.append(f"{AUDIO}: {m.group(1)} nao parseavel "
                             "(fail-closed)")
            else:
                check_node(m.group(1), inner[0], inner[1], fails)
        if seen != set(NODES):
            fails.append(f"{AUDIO}: nos {sorted(seen)} != "
                         f"{sorted(NODES)} (codec MT6368/amp sumiu)")

    # Reabertura por referencia/overlay funde no no original (dtc):
    # medir so a definicao aceitava &topckgen_clk{status="okay"},
    # &clk26m{clock-frequency=<999M>} e &mt6368_vaud18{always-on}.
    for label, text, fname in (
            [(p, clocks_c, CLOCKS) for p in PROVIDERS]
            + [(r, main_c, MAIN) for r in (*ROOTS, "mt6368_vaud18")]):
        if re.search(rf"&{label}\s*\{{", text):
            fails.append(f"{fname}: {label} reaberto por referencia "
                         f"&{label} {{...}} (dtc funde: flip/rate/"
                         "always-on fora do bloco medido, HW=0)")
        if re.search(rf"target\s*=\s*<\s*&{label}\s*>", text):
            fails.append(f"{fname}: overlay target=<&{label}> "
                         "(flip/rate/always-on via fragmento, HW=0)")

    # Estrutura exata do clocks: no extra sem label (provider okay
    # novo) passava porque so os labels eram conferidos.
    parsed_clocks = split_body(clocks_c)
    soc = None
    if parsed_clocks and not parsed_clocks[0] \
            and len(parsed_clocks[1]) == 1 \
            and parsed_clocks[1][0][0] == "/":
        root_body = split_body(parsed_clocks[1][0][1])
        if root_body and not root_body[0] \
                and len(root_body[1]) == 1 \
                and root_body[1][0][0] == "soc":
            soc = split_body(root_body[1][0][1])
    if soc is None or soc[0]:
        fails.append(f"{CLOCKS}: estrutura nao parseavel/sem "
                     "raiz/soc limpa (fail-closed)")
    else:
        seen = []
        for header, _body in soc[1]:
            m = re.fullmatch(r"([A-Za-z0-9_]+)\s*:\s*"
                             r"[A-Za-z0-9_,.@+-]+", header)
            seen.append(m.group(1) if m else header)
        if sorted(seen) != sorted(PROVIDERS) \
                or len(seen) != len(set(seen)):
            fails.append(f"{CLOCKS}: estrutura soc nos {seen} != "
                         f"providers exatos {sorted(PROVIDERS)} "
                         "(provider novo/sem label/trocado)")

    for prov in PROVIDERS:
        if len(re.findall(rf"\b{prov}\s*:", clocks_c)) != 1:
            fails.append(f"{CLOCKS}: provider {prov} != 1x exato")
            continue
        blk = block_of(clocks_c, prov)
        # Status tem de ser prop do proprio no: substring no bloco
        # aceitava provider okay com filho dummy disabled (fail-open).
        parsed_prov = split_body(blk) if blk is not None else None
        if parsed_prov is None \
                or parsed_prov[0].get("status") != '"disabled"' \
                or parsed_prov[1] \
                or any(k.startswith("/") for k in parsed_prov[0]):
            fails.append(f"{CLOCKS}: provider {prov} sem status "
                         "disabled (flip do provider de clock do "
                         "codec sem medicao, HW=0)")
    labels = set(re.findall(r"^\s*([A-Za-z0-9_]+)\s*:\s*"
                            r"[A-Za-z0-9_,.@+-]+\s*\{", clocks_c, re.M))
    if labels != set(PROVIDERS):
        fails.append(f"{CLOCKS}: labels {sorted(labels)} != "
                     f"{sorted(PROVIDERS)} (provider novo/trocado)")

    for root, rate in ROOTS.items():
        blk = block_of(main_c, root)
        freq = re.search(r"clock-frequency\s*=\s*<(\d+)>", blk or "")
        if not freq or int(freq.group(1)) != rate:
            fails.append(f"{MAIN}: raiz {root} rate "
                         f"{freq.group(1) if freq else None} != {rate}")
        parsed_root = split_body(blk) if blk is not None else None
        if parsed_root is None or parsed_root[1] or parsed_root[0] != {
                "compatible": '"fixed-clock"',
                "#clock-cells": "<0>",
                "clock-frequency": f"<{rate}>"}:
            fails.append(f"{MAIN}: raiz {root} props exatas != "
                         "fixed-clock/#clock-cells/clock-frequency "
                         "(status/delete/prop extra na raiz, HW=0)")
    if len(re.findall(r"\bmt6368_vaud18\s*:\s*vaud18\s*\{",
                      main_c)) != 1:
        fails.append(f"{MAIN}: rail mt6368_vaud18 != 1x exato")
    blk = block_of(main_c, "mt6368_vaud18") or ""
    if 'regulator-name = "mt6368_vaud18";' not in blk:
        fails.append(f"{MAIN}: vaud18 sem regulator-name mt6368_vaud18")
    if "regulator-always-on" in blk or "regulator-boot-on" in blk:
        fails.append(f"{MAIN}: vaud18 always/boot-on (rail do codec "
                     "ligado sem consumidor revisado)")
    parsed_vaud = split_body(blk) if blk else None
    if parsed_vaud is None or parsed_vaud[1] or parsed_vaud[0] != {
            "regulator-compatible": '"VAUD18"',
            "regulator-name": '"mt6368_vaud18"',
            "regulator-min-microvolt": "<600000>",
            "regulator-max-microvolt": "<2100000>",
            "regulator-enable-ramp-delay": "<680>",
            "regulator-allowed-modes": "<0 2>"}:
        fails.append(f"{MAIN}: vaud18 props exatas divergem "
                     "(prop extra/delete/filho no rail, HW=0)")
    return fails


def check(root):
    base = root / "tree" if (root / "tree" / DTS_DIR).is_dir() else root
    texts = []
    for name in (AUDIO, CLOCKS, MAIN):
        p = base / DTS_DIR / name
        texts.append(p.read_text(errors="strict") if p.is_file() else "")
    return check_texts(*texts)


def _fixtures():
    audio = ('/ {\n'
             '\trodin_mt6368_codec: audio-codec-mt6368 {\n'
             '\t\tcompatible = "mediatek,mt6368-codec-rodin";\n'
             '\t\tstatus = "disabled";\n\t};\n'
             '\taw882xx_amp: audio-amplifier-aw882xx {\n'
             '\t\tcompatible = "awinic,aw882xx-rodin";\n'
             '\t\tstatus = "disabled";\n\t};\n};\n')
    clocks = "/ {\n\tsoc {\n" + "".join(
        f"\t\t{p}: clock-controller@0 {{\n\t\t\t#clock-cells = <1>;\n"
        f'\t\t\tstatus = "disabled";\n\t\t}};\n' for p in PROVIDERS) \
        + "\t};\n};\n"
    main = "".join(
        f"\t{r}: {r} {{\n\t\tcompatible = \"fixed-clock\";\n"
        f"\t\t#clock-cells = <0>;\n"
        f"\t\tclock-frequency = <{v}>;\n\t}};\n"
        for r, v in ROOTS.items())
    main += ('\tmt6368_vaud18: vaud18 {\n'
             '\t\tregulator-compatible = "VAUD18";\n'
             '\t\tregulator-name = "mt6368_vaud18";\n'
             '\t\tregulator-min-microvolt = <600000>;\n'
             '\t\tregulator-max-microvolt = <2100000>;\n'
             '\t\tregulator-enable-ramp-delay = <680>;\n'
             '\t\tregulator-allowed-modes = <0 2>;\n\t};\n')
    return audio, clocks, main


def self_test():
    audio, clocks, main = _fixtures()
    cases = [("limpo", audio, clocks, main, None)]

    def mut(name, needle, a=None, c=None, m=None):
        cases.append((name, audio if a is None else a,
                      clocks if c is None else c,
                      main if m is None else m, needle))

    codec_status = '\t\tstatus = "disabled";\n\t};\n\taw882xx_amp'
    wire = lambda props: audio.replace(  # noqa: E731
        codec_status, props + codec_status, 1)
    mut("status-okay", "status '\"okay\"'",
        a=audio.replace('status = "disabled";', 'status = "okay";', 1))
    mut("status-ausente", "status None",
        a=audio.replace('\t\tstatus = "disabled";\n', "", 1))
    mut("clock-faltando-names-sem-clocks", "clock faltando",
        a=wire('\t\tclock-names = "mclk";\n'))
    mut("clocks-sem-names", "clock-names ausente",
        a=wire('\t\tclocks = <&topckgen_clk 1>;\n'
               '\t\tvaud18-supply = <&mt6368_vaud18>;\n'))
    mut("aridade-names-menor", "aridade clock-names 1 != clocks 2",
        a=wire('\t\tclocks = <&topckgen_clk 1>, <&clk26m>;\n'
               '\t\tclock-names = "mclk";\n'
               '\t\tvaud18-supply = <&mt6368_vaud18>;\n'))
    mut("clock-trocado-provider-mt6363", "provider trocado",
        a=wire('\t\tclocks = <&mt6363_clk 1>;\n'
               '\t\tclock-names = "mclk";\n'
               '\t\tvaud18-supply = <&mt6368_vaud18>;\n'))
    mut("provider-desconhecido", "provider trocado/desconhecido &sound",
        a=wire('\t\tclocks = <&sound 1>;\n'
               '\t\tclock-names = "mclk";\n'
               '\t\tvaud18-supply = <&mt6368_vaud18>;\n'))
    mut("nome-duplicado", "duplicado/invalido",
        a=wire('\t\tclocks = <&topckgen_clk 1>, <&clk26m>;\n'
               '\t\tclock-names = "mclk", "mclk";\n'
               '\t\tvaud18-supply = <&mt6368_vaud18>;\n'))
    mut("rate-fora-alta", "rate fora do envelope 999999999",
        a=wire('\t\tclocks = <&topckgen_clk 1>;\n'
               '\t\tclock-names = "mclk";\n'
               '\t\tassigned-clocks = <&topckgen_clk 1>;\n'
               '\t\tassigned-clock-rates = <999999999>;\n'
               '\t\tvaud18-supply = <&mt6368_vaud18>;\n'))
    mut("rate-zero", "rate fora do envelope 0",
        a=wire('\t\tassigned-clocks = <&topckgen_clk 1>;\n'
               '\t\tassigned-clock-rates = <0>;\n'))
    mut("rate-sem-assigned", "sem assigned-clocks",
        a=wire('\t\tassigned-clock-rates = <26000000>;\n'))
    mut("supply-ausente-com-clock", "supply ausente com clock/dai-link",
        a=wire('\t\tclocks = <&topckgen_clk 1>;\n'
               '\t\tclock-names = "mclk";\n'))
    mut("supply-trocada-mt6363", "supply trocada",
        a=wire('\t\tvaud18-supply = <&mt6363_vaud18>;\n'))
    mut("dai-link-sem-clock-supply", "clock faltando com dai-link",
        a=audio.replace(codec_status,
                        '\t\tdai-link {\n\t\t};\n' + codec_status, 1))
    mut("fiacao-coerente-mas-disabled", "mesmo coerente reprova hoje",
        a=wire('\t\tclocks = <&topckgen_clk 1>;\n'
               '\t\tclock-names = "mclk";\n'
               '\t\tassigned-clocks = <&topckgen_clk 1>;\n'
               '\t\tassigned-clock-rates = <26000000>;\n'
               '\t\tvaud18-supply = <&mt6368_vaud18>;\n'))
    mut("provider-clock-okay", "provider topckgen_clk sem status",
        c=clocks.replace('status = "disabled";', 'status = "okay";', 1))
    mut("provider-okay-filho-dummy-disabled",
        "provider topckgen_clk sem status",
        c=clocks.replace('status = "disabled";',
                         'status = "okay";\n\t\t dummy { '
                         'status = "disabled"; };', 1))
    mut("raiz-rate-trocada", "raiz clk26m rate 24000000",
        m=main.replace("<26000000>", "<24000000>", 1))
    mut("vaud-always-on", "vaud18 always/boot-on",
        m=main.replace('regulator-name = "mt6368_vaud18";',
                       'regulator-name = "mt6368_vaud18";\n'
                       '\t\tregulator-always-on;', 1))
    mut("reopen-provider-okay", "topckgen_clk reaberto por referencia",
        c=clocks + '&topckgen_clk { status = "okay"; };\n')
    mut("reopen-vaud-always-on",
        "mt6368_vaud18 reaberto por referencia",
        m=main + "&mt6368_vaud18 { regulator-always-on; };\n")
    mut("reopen-clk26m-rate", "clk26m reaberto por referencia",
        m=main + "&clk26m { clock-frequency = <999000000>; };\n")
    mut("overlay-vaud", "overlay target=<&mt6368_vaud18>",
        m=main + "fragment@0 { target = <&mt6368_vaud18>; "
                 "__overlay__ { regulator-always-on; }; };\n")
    mut("provider-sem-label-extra", "estrutura nao parseavel",
        c=clocks + '/ { soc { clock-controller@dead0000 {\n'
                   '\tcompatible = "mediatek,mt6899-topckgen";\n'
                   '\t#clock-cells = <1>;\n'
                   '\tstatus = "okay";\n}; }; };\n')
    mut("raiz-status-extra", "raiz clk26m props exatas",
        m=main.replace("clock-frequency = <26000000>;",
                       'clock-frequency = <26000000>;\n'
                       '\t\tstatus = "disabled";', 1))
    mut("arquivo-ausente", "ausente ou vazio", a="")

    bad = 0
    for name, a, c, m, needle in cases:
        fails = check_texts(a, c, m)
        ok = (not fails) if needle is None else \
            any(needle in f for f in fails)
        bad += 0 if ok else 1
        print(f"{'OK ' if ok else 'ERRO'} {name}: "
              f"esperado={'PASS' if needle is None else 'FAIL~' + needle} "
              f"falhas={len(fails)}"
              + (f" ({fails[0]})" if fails else ""))
    print(f"self-test: {len(cases) - bad}/{len(cases)} casos corretos "
          f"({len(cases) - 1} mutantes mortos)")
    return 1 if bad else 0


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)
    if args.self_test:
        return self_test()
    try:
        fails = check(Path(args.root))
    except Exception as exc:  # fail-closed
        print(f"FAIL: audio-mt6368-clocks check error: {exc}",
              file=sys.stderr)
        return 1
    for f in fails:
        print(f"FAIL: {f}", file=sys.stderr)
    if fails:
        return 1
    print("OK: codec MT6368/amp disabled, zero clock/clock-names/"
          "assigned-rate/supply/dai-link fiados, providers de clock "
          "disabled, raizes 26M/13M/520M e vaud18 sem consumidor "
          "(HW=0, NAO-FLASHABLE)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
