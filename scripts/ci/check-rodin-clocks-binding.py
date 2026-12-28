#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Checker especifico clocks:binding (MT6899, NAO-FLASHABLE).

Fail-closed, stdlib apenas (sem PyYAML: o job dtb-real nao o
instala). Nao substitui dt_binding_check/dtbs_check upstream
(fase B): trava a forma exata que a re-auditoria apontou fraca
-- required, sem fallback de compatible, clocks proibido,
unevaluatedProperties fechado -- e cruza binding x DTS real
(mt6899-clocks.dtsi): os 4 nos, todos disabled, #clock-cells=1,
sem clocks, voter so em topckgen/apmixedsys, clock-output-names
so em apmixedsys com os 11 nomes em ordem de id.

Uso: check-rodin-clocks-binding.py [--binding PATH] [--dtsi PATH]
Exit 0 = ok; 1 = violacao (lista todas); 2 = arquivo ausente.
"""
import argparse
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
COMPATS = [
    "mediatek,mt6899-topckgen",
    "mediatek,mt6899-infra_infracfg_ao_reg",
    "mediatek,mt6899-apmixedsys",
    "mediatek,mt6899-pericfg_ao",
]
OUTPUTS = ["apll2", "apll1", "emipll2", "msdcpll", "emipll",
           "adsppll", "mainpll", "univpll", "mmpll", "imgpll",
           "tvdpll"]


def check_binding(text):
    errs = []
    for c in COMPATS:
        if text.count(c) < 1:
            errs.append(f"compatible ausente no binding: {c}")
    # required exato: compatible/reg/#clock-cells/status.
    m = re.search(r"^required:\n((?:  - .+\n|  #.*\n)+)", text, re.M)
    if not m:
        errs.append("bloco required ausente")
    else:
        req = re.findall(r"^  - (.+)$", m.group(1), re.M)
        want = ["compatible", "reg", '"#clock-cells"', "status"]
        if req != want:
            errs.append(f"required={req} != {want}")
    for token, why in [
        ('"#clock-cells":\n    const: 1', "#clock-cells != const 1"),
        ("status:\n    const: disabled", "status != const disabled"),
    ]:
        if token not in text:
            errs.append(f"{why}: falta {token!r}")
    # Unicidade, nao so presenca: chave YAML duplicada depois
    # (clocks: false + clocks: true) pode vencer em silencio no
    # parser do dtschema sem gerar violacao nova no baseline.
    for token, definicao in [
            ("unevaluatedProperties: false",
             r"^unevaluatedProperties:"),
            ("clocks: false", r"^  clocks:"),
            ("clock-names: false", r"^  clock-names:")]:
        n = len(re.findall(definicao, text, re.M))
        if token not in text or n != 1:
            errs.append(f"{token!r}: definicoes x{n} != 1 "
                        "(ausente, liberado ou duplicado)")
    # Os dois condicionais allOf sao "not contains" (output-names
    # e voter fora do dono); perder um not inverte a regra.
    if text.count("          not:\n") != 2:
        errs.append("allOf: not: x%d != 2 (condicional invertido?)"
                    % text.count("          not:\n"))
    if "additionalProperties: true" in text:
        errs.append("additionalProperties: true abre o schema")
    # compatible: enum exato dos 4 (exatamente um, sem fallback;
    # maxItems/minItems/items junto de enum reprova no
    # meta-schema e abriria fallback). reg: entrada unica.
    # clock-output-names: items com 11 consts fixa o tamanho.
    m = re.search(r"^  compatible:\n((?:    .*\n|      - .*\n)+)",
                  text, re.M)
    comp = re.findall(r"^      - (\S+)$", m.group(1), re.M) \
        if m else []
    if comp != COMPATS or not m or "    enum:\n" not in m.group(1) \
            or re.search(r"^    (maxItems|minItems|items):",
                         m.group(1), re.M):
        errs.append(f"compatible enum={comp} != {COMPATS} exato "
                    "(fallback livre ou forma invalida)")
    if "reg:\n    maxItems: 1\n" not in text \
            or "reg:\n    minItems:" in text:
        errs.append("reg sem maxItems: 1 unico (meta-schema)")
    if re.search(r"clock-output-names:\n(?:.*\n)*?    "
                 r"(minItems|maxItems):", text):
        errs.append("clock-output-names com min/maxItems "
                    "redundante (meta-schema reprova)")
    got = re.findall(r"^      - const: (\w+)$", text, re.M)
    if got != OUTPUTS:
        errs.append(f"clock-output-names consts={got} != {OUTPUTS}")
    # Condicionais: voter/output-names proibidos fora do dono.
    if text.count("clock-output-names: false") != 1:
        errs.append("clock-output-names:false condicional ausente")
    if text.count("mediatek,hardware-voter: false") != 1:
        errs.append("mediatek,hardware-voter:false condicional ausente")
    # Exemplo cobre os 4 compatibles (dt-validate-examples).
    ex = text.split("examples:", 1)[-1]
    for c in COMPATS:
        if f'compatible = "{c}"' not in ex:
            errs.append(f"exemplo sem no {c}")
    if ex.count('status = "disabled"') != 4:
        errs.append("exemplo: nem todos os 4 nos disabled")
    if re.search(r"^\s*clocks\s*=", ex, re.M):
        errs.append("exemplo declara clocks (binding proibe)")
    return errs


def check_dtsi(text):
    errs = []
    # So os 4 nos deste binding (mmsys/ovlsys tem binding proprio).
    nodes = re.findall(
        r'compatible = "(mediatek,mt6899-[^"]+)";(.*?)\n\t\t\};',
        text, re.S)
    mine = [(c, body) for c, body in nodes if c in COMPATS]
    if [c for c, _ in mine] != COMPATS:
        errs.append(f"nos DTS {[c for c, _ in mine]} != {COMPATS}")
    for compat, body in mine:
        if "#clock-cells = <1>;" not in body:
            errs.append(f"{compat}: sem #clock-cells = <1>")
        if 'status = "disabled";' not in body:
            errs.append(f"{compat}: nao disabled (NAO-FLASHABLE)")
        if re.search(r"^\s*clocks\s*=", body, re.M):
            errs.append(f"{compat}: declara clocks (binding proibe)")
        if re.search(r"^\s*clock-names\s*=", body, re.M):
            errs.append(f"{compat}: declara clock-names (proibido)")
        # Whitelist de propriedades do no: prop nova exige mudar
        # binding + checker juntos (fase B dtbs_check tambem pega,
        # mas este gate roda no job rapido sem dtschema).
        props = set(re.findall(r"^\t\t\t([\w#,-]+)\s*=", body, re.M))
        extra = props - {"compatible", "reg", "#clock-cells",
                         "status", "mediatek,hardware-voter",
                         "clock-output-names"}
        if extra:
            errs.append(f"{compat}: props fora da whitelist {extra}")
        voter = "mediatek,hardware-voter" in body
        if voter != compat.endswith(("topckgen", "apmixedsys")):
            errs.append(f"{compat}: hardware-voter indevido/ausente")
        names = "clock-output-names" in body
        if names != compat.endswith("apmixedsys"):
            errs.append(f"{compat}: clock-output-names indevido/ausente")
        if names:
            got = re.findall(r'"(\w+)"',
                             body.split("clock-output-names =", 1)[1]
                             .split(";", 1)[0])
            if got != OUTPUTS:
                errs.append(f"{compat}: outputs {got} != {OUTPUTS}")
    return errs


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--binding", type=pathlib.Path, default=ROOT /
                    "Documentation/devicetree/bindings/clock/"
                    "mediatek,mt6899-clock.yaml")
    ap.add_argument("--dtsi", type=pathlib.Path, default=ROOT /
                    "arch/arm64/boot/dts/mediatek/mt6899-clocks.dtsi")
    a = ap.parse_args(argv)
    for p in (a.binding, a.dtsi):
        if not p.is_file():
            print(f"ERRO: ausente: {p}", file=sys.stderr)
            return 2
    errs = check_binding(a.binding.read_text()) + \
        check_dtsi(a.dtsi.read_text())
    if errs:
        for e in errs:
            print(f"FAIL clocks:binding: {e}", file=sys.stderr)
        return 1
    print("OK clocks:binding: required fechado, 4 nos disabled, "
          "sem clocks, unevaluatedProperties=false")
    return 0


if __name__ == "__main__":
    sys.exit(main())
