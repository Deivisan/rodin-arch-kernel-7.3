#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Fail-closed gate: MT6899 clock bindings <-> DT (lane A-BND).

NAO-FLASHABLE, HW=0. Censo estrutural, nao substring/contagem
global (backlog-2309 lane04, excecao fraca->forte): a versao
anterior deixava passar syscon antes do compatible real, mmsys
sem status em required (no nasce okay por omissao), allOf do
mm-hw-ccf removido e drift de reg/label. Agora:

- schema: required inclui status nos DOIS bindings, reg
  maxItems 1, compatible com forma exata (clock: enum unico;
  mmsys: oneOf enum | items[enum, const syscon] exato,
  sem 3o item; min/maxItems nao entram: o meta-schema do
  dt-doc-validate os rejeita como redundantes com items),
  clock-output-names 11 consts exatos, allOf pinado
  (clock: 3 regras; mmsys: mm-hw-ccf so mmsys1);
- DTS por no (tabela oraculo vendor 0011/0119): label,
  unit-address, compatible exato em ordem (syscon so como
  2o item dos 3 mmsys), reg exato, 1x status disabled,
  1x #clock-cells <1>, voter so topckgen/apmixedsys,
  mm-hw-ccf so mmsys1, clock-output-names so apmixedsys.
Produtividade-1941 lane1: decoy/comentario (medido na main
5ba6784, todos passavam): no extra okay SEM label, props
extras/duplicadas no no (clocks/assigned-clocks, 2o
#clock-cells <2>, 2o reg), label duplicado com o no ruim
primeiro (dict sobrescrevia) e chave YAML duplicada
(safe_load last-wins: const okay escondido por const
disabled). Agora: headers de no exatos (soc + 7 rotulados,
nome pinado), props exatas por no sem duplicar, label
unico, diretivas /delete-*/&amendment rejeitadas, strip de
comentario ciente de string e YAML sem chave duplicada.
Lane04 coord-0015: pin estrutural que faltava (medido:
passava remover description do $ref hardware-voter, trocar a
condicao do allOf apmixedsys->topckgen, adicionar prop clocks
ao schema e example com status okay). Agora properties sao
exatas, toda prop $ref/vendor tem $ref exato + description,
allOf e comparado inteiro com o oraculo e examples nao podem
ter "okay". imp-iic-wrap/ufscfg ficam com os gates proprios
(i2c-spi/ufs), sem duplicar aqui.
Lote-0386: chaves top-level nao eram pinadas (medido na main
1019df1: `select:` com compatible que nunca casa passava --
dtbs_check nao aplicaria o schema a nenhum no real, gate
vacuoso; idem patternProperties furando unevaluatedProperties).
Agora o conjunto top-level e exato nos dois bindings.
Lote-0408: valor dos phandles extras nao era conferido, so a
presenca (medido na main a8ea0c2c: hardware-voter do topckgen
trocado &hw_ccf -> &mm_hw_ccf passava -- voter votando pelo
syscon errado num flip futuro). Agora o alvo e exato por no:
hardware-voter = <&hw_ccf> (topckgen/apmixedsys) e
mm-hw-ccf = <&mm_hw_ccf> (mmsys1), 1x cada.
Lote-0435: diretiva de pre-processador escapava (medido na
main b57234bb: `#include "..."` no fim do dtsi passava --
so a forma /.../ era barrada, mas o cpp mescla o arquivo
incluido antes do dtc e um amendment nele flipa sem tocar
o no oraculo). Agora diretiva cpp em inicio de linha reprova.
Nunca afrouxa: schema rejeita => corrige no/schema.
Usage: $0 [--root <repo-root>]
"""
import argparse
import re
import sys
from pathlib import Path

import yaml

CLOCK = "Documentation/devicetree/bindings/clock/mediatek,mt6899-clock.yaml"
MMSYS = "Documentation/devicetree/bindings/clock/mediatek,mt6899-mmsys-clock.yaml"
DTSI = "arch/arm64/boot/dts/mediatek/mt6899-clocks.dtsi"
CLOCK_ENUM = [
    "mediatek,mt6899-topckgen",
    "mediatek,mt6899-infra_infracfg_ao_reg",
    "mediatek,mt6899-apmixedsys",
    "mediatek,mt6899-pericfg_ao",
]
MMSYS_ENUM = [
    "mediatek,mt6899-mmsys0",
    "mediatek,mt6899-mmsys1",
    "mediatek,mt6899-ovlsys_config",
]
APM_NAMES = ["apll2", "apll1", "emipll2", "msdcpll", "emipll",
             "adsppll", "mainpll", "univpll", "mmpll", "imgpll",
             "tvdpll"]
# label -> (compatibles em ordem, reg, extras exatos)
ORACLE = {
    "topckgen_clk": (["mediatek,mt6899-topckgen"], 0x10000000,
                     {"mediatek,hardware-voter"}),
    "infra_infracfg_ao_reg_clk": (
        ["mediatek,mt6899-infra_infracfg_ao_reg"], 0x10001000, set()),
    "apmixedsys_clk": (["mediatek,mt6899-apmixedsys"], 0x1000C000,
                       {"mediatek,hardware-voter",
                        "clock-output-names"}),
    "pericfg_ao_clk": (["mediatek,mt6899-pericfg_ao"], 0x11036000,
                       set()),
    "dispsys_config_clk": (["mediatek,mt6899-mmsys0", "syscon"],
                           0x14000000, set()),
    "dispsys1_config_clk": (["mediatek,mt6899-mmsys1", "syscon"],
                            0x14200000, {"mediatek,mm-hw-ccf"}),
    "ovlsys_config_clk": (["mediatek,mt6899-ovlsys_config", "syscon"],
                          0x14400000, set()),
}
EXTRAS = {"mediatek,hardware-voter", "mediatek,mm-hw-ccf",
          "clock-output-names"}
# Alvo exato do phandle extra: presenca sem valor deixava
# trocar &hw_ccf por &mm_hw_ccf (voter no syscon errado).
EXTRA_PHANDLE = {"mediatek,hardware-voter": "hw_ccf",
                 "mediatek,mm-hw-ccf": "mm_hw_ccf"}
NODE_NAMES = {
    "topckgen_clk": "clock-controller",
    "infra_infracfg_ao_reg_clk": "clock-controller",
    "apmixedsys_clk": "clock-controller",
    "pericfg_ao_clk": "clock-controller",
    "dispsys_config_clk": "syscon",
    "dispsys1_config_clk": "syscon",
    "ovlsys_config_clk": "syscon",
}
BASE_PROPS = {"compatible", "reg", "#clock-cells", "status"}


class _UniqueLoader(yaml.SafeLoader):
    """safe_load e last-wins em chave duplicada: um decoy
    `const: okay` antes do `const: disabled` sumia no
    parser. Chave duplicada em qualquer mapping = FAIL."""


def _construct_mapping(loader, node, deep=False):
    mapping = {}
    for k_node, v_node in node.value:
        key = loader.construct_object(k_node, deep=deep)
        try:
            dup = key in mapping
        except TypeError:
            dup = False
        if dup:
            raise ValueError(
                f"chave YAML duplicada {key!r} "
                f"(linha {k_node.start_mark.line + 1})")
        mapping[key] = loader.construct_object(v_node, deep=deep)
    return mapping


_UniqueLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG,
    _construct_mapping)


def _load(name, text, errs):
    try:
        doc = yaml.load(text, Loader=_UniqueLoader)
    except Exception as e:  # yaml quebrado = FAIL, nunca skip
        errs.append(f"{name}: YAML invalido: {e}")
        return None
    if not isinstance(doc, dict):
        errs.append(f"{name}: documento nao e mapping")
        return None
    return doc


PHANDLE_REF = "/schemas/types.yaml#/definitions/phandle"
# clocks/clock-names entram como false explicito (forma nova
# do binding): nenhum no declara clock pai, declarar seria
# inventar dependencia nao medida (fail-closed, nao omissao).
CLOCK_PROPS = {"compatible", "reg", "#clock-cells", "status",
               "clocks", "clock-names", "clock-output-names",
               "mediatek,hardware-voter"}
MMSYS_PROPS = {"compatible", "reg", "#clock-cells", "status",
               "mediatek,mm-hw-ccf"}


def _contains(compat):
    return {"properties": {"compatible": {"contains": {
        "const": compat}}}}


CLOCK_ALLOF = [
    {"if": _contains("mediatek,mt6899-apmixedsys"),
     "then": {"required": ["clock-output-names"]}},
    {"if": {"properties": {"compatible": {"not": {"contains": {
        "const": "mediatek,mt6899-apmixedsys"}}}}},
     "then": {"properties": {"clock-output-names": False}}},
    {"if": {"properties": {"compatible": {"not": {"contains": {
        "enum": ["mediatek,mt6899-topckgen",
                 "mediatek,mt6899-apmixedsys"]}}}}},
     "then": {"properties": {"mediatek,hardware-voter": False}}},
]
MMSYS_ALLOF = [
    {"if": {"properties": {"compatible": {"not": {"contains": {
        "const": "mediatek,mt6899-mmsys1"}}}}},
     "then": {"properties": {"mediatek,mm-hw-ccf": False}}},
]


def _check_props_exact(name, doc, props, want, errs):
    if set(props) != want:
        errs.append(f"{name}: properties {sorted(props)} != "
                    f"{sorted(want)} (prop extra/ausente)")
    for prop, spec in props.items():
        spec = spec or {}
        if "$ref" in spec or "," in prop:
            if not str(spec.get("description") or "").strip():
                errs.append(f"{name}: {prop} sem description "
                            f"($ref/vendor exige)")
        if prop in ("mediatek,hardware-voter",
                    "mediatek,mm-hw-ccf") \
                and spec.get("$ref") != PHANDLE_REF:
            errs.append(f"{name}: {prop} $ref != phandle")
    blob = "\n".join(str(e) for e in doc.get("examples") or [])
    if '"okay"' in blob or '"disabled"' not in blob:
        errs.append(f"{name}: examples sem disabled ou com okay")


TOP_KEYS = {"$id", "$schema", "title", "maintainers",
            "description", "properties", "required", "allOf",
            "unevaluatedProperties", "examples"}


def _check_common(name, doc, errs):
    # Chave top-level extra e fail-open: select que nunca casa
    # desliga o schema no dtbs_check, patternProperties fura o
    # unevaluatedProperties: false. Conjunto exato, sem excecao.
    if set(doc) != TOP_KEYS:
        errs.append(f"{name}: chaves top-level {sorted(doc)} != "
                    f"{sorted(TOP_KEYS)} (select/patternProperties?)")
    if doc.get("additionalProperties") is not False and \
            doc.get("unevaluatedProperties") is not False:
        errs.append(f"{name}: additionalProperties != false")
    if not doc.get("examples"):
        errs.append(f"{name}: examples ausente/vazio (check vacuoso)")
    req = set(doc.get("required") or [])
    # status em required nos dois: sem ele o no nasce okay por
    # omissao mesmo com const disabled na propriedade.
    if not {"compatible", "reg", "#clock-cells", "status"} <= req:
        errs.append(f"{name}: required incompleto: {sorted(req)}")
    props = doc.get("properties") or {}
    if (props.get("#clock-cells") or {}).get("const") != 1:
        errs.append(f"{name}: #clock-cells const != 1")
    if (props.get("status") or {}).get("const") != "disabled":
        errs.append(f"{name}: status nao pinado const disabled")
    if (props.get("reg") or {}).get("maxItems") != 1:
        errs.append(f"{name}: reg maxItems != 1")
    return props


def _check_clock(text, errs):
    doc = _load(CLOCK, text, errs)
    if doc is None:
        return
    props = _check_common(CLOCK, doc, errs)
    if props.get("compatible") != {"enum": CLOCK_ENUM}:
        errs.append(f"{CLOCK}: compatible != enum exato {CLOCK_ENUM}")
    names = props.get("clock-output-names") or {}
    consts = [i.get("const") for i in names.get("items") or []]
    if consts != APM_NAMES or "minItems" in names \
            or "maxItems" in names:
        errs.append(f"{CLOCK}: clock-output-names != 11 exatos")
    # Presenca nao basta: clocks/clock-names com outro valor
    # (ex. maxItems, ou chave duplicada vencendo no parser)
    # liberaria clock pai inventado. Valor exato false.
    for prop in ("clocks", "clock-names"):
        if props.get(prop) is not False:
            errs.append(f"{CLOCK}: {prop} != false explicito "
                        f"({props.get(prop)!r})")
    _check_props_exact(CLOCK, doc, props, CLOCK_PROPS, errs)
    if doc.get("allOf") != CLOCK_ALLOF:
        errs.append(f"{CLOCK}: allOf != oraculo exato (3 regras: "
                    "output-names so apmixedsys, voter so "
                    "topckgen/apmixedsys)")


def _check_mmsys(text, errs):
    doc = _load(MMSYS, text, errs)
    if doc is None:
        return
    props = _check_common(MMSYS, doc, errs)
    oneof = (props.get("compatible") or {}).get("oneOf") or []
    want_items = {"items": [{"enum": MMSYS_ENUM},
                            {"const": "syscon"}]}
    if oneof != [{"enum": MMSYS_ENUM}, want_items]:
        errs.append(f"{MMSYS}: compatible oneOf != enum | "
                    "[enum, syscon] exato (excecao syscon forte)")
    _check_props_exact(MMSYS, doc, props, MMSYS_PROPS, errs)
    if doc.get("allOf") != MMSYS_ALLOF:
        errs.append(f"{MMSYS}: allOf != oraculo exato "
                    "(mm-hw-ccf so mmsys1)")


def _strip_comments(text):
    """Remove /* */ e // so fora de string: `//`/`/*` dentro
    de valor nao pode apagar o resto da linha/bloco e
    esconder (ou inventar) prop; comentario real some."""
    out, i, n = [], 0, len(text)
    while i < n:
        if text[i] == '"':
            j = i + 1
            while j < n and text[j] != '"':
                j += 2 if text[j] == "\\" else 1
            out.append(text[i:j + 1])
            i = j + 1
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            i = n if j < 0 else j + 2
        elif text.startswith("//", i):
            j = text.find("\n", i)
            i = n if j < 0 else j
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def _nodes(dtsi, errs):
    body = _strip_comments(dtsi)
    # /delete-node/, /delete-property/, /include/ e amendment
    # &label { status = "okay"; } virariam flip sem tocar o
    # no oraculo; nenhum existe neste dtsi.
    if re.search(r"/[a-z][a-z-]*/", body) or "&" in re.sub(
            r"<&[\w]+[^>]*>", "", body):
        errs.append("DTS: diretiva/amendment proibido "
                    "(/.../ ou &label fora de phandle)")
    # #include/#define do cpp rodam antes do dtc: incluir
    # outro dtsi mescla nos/amendments invisiveis aqui
    # (#clock-cells nao casa: nao e diretiva conhecida).
    if re.search(r"(?m)^[ \t]*#[ \t]*(?:include|define|undef|"
                 r"if|ifdef|ifndef|elif|else|endif|error|"
                 r"pragma)\b", body):
        errs.append("DTS: diretiva de pre-processador proibida "
                    "(#include/#define/... fora do oraculo)")
    # Headers exatos: soc + 7 rotulados. No extra sem label
    # (okay) ou filho aninhado nao entra no dict de labels,
    # mas entra aqui e reprova.
    headers = [(m.group(1), m.group(2)) for m in re.finditer(
            r"(?:(\w+):\s*)?([\w-]+)(?:@[0-9a-fA-F]+)?\s*\{",
            body)]
    want = [(None, "soc")] + [(k, NODE_NAMES[k]) for k in ORACLE]
    if sorted(headers, key=str) != sorted(want, key=str):
        errs.append(f"DTS: headers {headers} != soc + 7 nos "
                    f"oraculo {want} (no decoy/sem label?)")
    out = {}
    for m in re.finditer(
            r"(\w+):\s*[\w-]+@([0-9a-fA-F]+)\s*\{([^{}]*)\};",
            body):
        if m.group(1) in out:
            errs.append(f"DTS: label duplicado {m.group(1)} "
                        "(decoy sobrescrito no dict)")
        out[m.group(1)] = (int(m.group(2), 16), m.group(3))
    return out


def _check_dtsi(dtsi, errs):
    nodes = _nodes(dtsi, errs)
    if set(nodes) != set(ORACLE):
        errs.append(f"DTS: labels {sorted(nodes)} != oraculo "
                    f"{sorted(ORACLE)}")
        return
    for label, (compats, reg, extras) in ORACLE.items():
        unit, body = nodes[label]
        if unit != reg:
            errs.append(f"DTS {label}: unit-address {unit:#x} "
                        f"!= reg oraculo {reg:#x}")
        # Props exatas, 1x cada: extra (clocks/assigned-*/
        # boolean) ou duplicada (2o #clock-cells <2>, 2o reg
        # com outro tamanho) passava porque cada regex so
        # contava a forma boa.
        props = []
        for stmt in body.split(";"):
            if not stmt.strip():
                continue
            pm = re.fullmatch(r"\s*([#\w,-]+)\s*(=.*)?",
                              stmt, flags=re.S)
            props.append(pm.group(1) if pm else f"?{stmt.strip()}")
        if sorted(props) != sorted(BASE_PROPS | extras):
            errs.append(f"DTS {label}: props {props} != exatas "
                        f"{sorted(BASE_PROPS | extras)}")
        m = re.findall(r'compatible\s*=\s*([^;]+);', body)
        got = re.findall(r'"([^"]+)"', m[0]) if len(m) == 1 else []
        if got != compats:
            errs.append(f"DTS {label}: compatible {got} != {compats}")
        regs = re.findall(
            r"reg\s*=\s*<\s*0\s+(0x[0-9a-fA-F]+)\s+0\s+0x1000\s*>;",
            body)
        if [int(r, 16) for r in regs] != [reg]:
            errs.append(f"DTS {label}: reg {regs} != <0 {reg:#x} "
                        "0 0x1000>")
        if len(re.findall(r'status\s*=\s*"disabled"\s*;', body)) != 1 \
                or "status" in re.sub(
                    r'status\s*=\s*"disabled"\s*;', "", body):
            errs.append(f"DTS {label}: status != 1x disabled")
        if len(re.findall(r"#clock-cells\s*=\s*<1>\s*;", body)) != 1:
            errs.append(f"DTS {label}: #clock-cells != 1x <1>")
        present = {e for e in EXTRAS
                   if re.search(rf"(?<![\w,-]){re.escape(e)}\s*=", body)}
        if present != extras:
            errs.append(f"DTS {label}: extras {sorted(present)} "
                        f"!= {sorted(extras)}")
        for extra in sorted(extras & set(EXTRA_PHANDLE)):
            want = EXTRA_PHANDLE[extra]
            if len(re.findall(
                    rf"(?<![\w,-]){re.escape(extra)}\s*=\s*"
                    rf"<&{want}>\s*;", body)) != 1:
                errs.append(f"DTS {label}: {extra} != 1x "
                            f"<&{want}> (alvo do phandle)")
        if "clock-output-names" in extras:
            m = re.search(r"clock-output-names\s*=\s*([^;]+);", body)
            got = re.findall(r'"([^"]+)"', m.group(1)) if m else []
            if got != APM_NAMES:
                errs.append(f"DTS {label}: output-names != 11 exatos")


def check_texts(clock_yaml, mmsys_yaml, dtsi):
    """Funcao pura (mutacao em memoria no teste). [] = PASS."""
    errs = []
    _check_clock(clock_yaml, errs)
    _check_mmsys(mmsys_yaml, errs)
    _check_dtsi(dtsi, errs)
    return errs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    root = Path(ap.parse_args().root)
    texts = []
    for rel in (CLOCK, MMSYS, DTSI):
        p = root / rel
        if not p.is_file():
            print(f"FAIL: ausente {rel}", file=sys.stderr)
            return 1
        texts.append(p.read_text())
    errs = check_texts(*texts)
    if errs:
        for e in errs:
            print(f"FAIL: {e}", file=sys.stderr)
        return 1
    print(f"PASS clocks-binding: {CLOCK} + {MMSYS} == {DTSI} "
          "(7 nos oraculo disabled, syscon so 2o item, "
          "status required+const)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
