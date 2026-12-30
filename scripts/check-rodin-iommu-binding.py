#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Fail-closed gate: MT6899 IOMMU/SMI binding <-> DT (lane F6).

NAO-FLASHABLE, HW=0. Audit of base 895d88a: the 42 disabled
IOMMU/SMI nodes used 7 compatibles with NO binding YAML at all
(no Documentation/devicetree/bindings/iommu/ dir), unlike
i2c/spi/clock/pinctrl. dt-schema could not validate them and a
fallback compatible / vendor prop (clocks, smi-supply, banks)
could be copied in silently, making a node look probe-ready.

This gate pins the closed census: exactly 4 binding files (3 iommu-smi + rv-apummu fase B),
their compatible enum/const set == the 7 compatibles in
mt6899-iommu-smi.dtsi (counts 4 iommu + 3 common + 35 larb),
unevaluatedProperties: false, status const disabled, required
props present, DT compatibles single-string (no fallback),
common-id/larb-id within the enumerated ids, #iommu-cells=<1>
x4 and status="disabled" x42. Missing/extra/duplicate fails,
never skips. Usage: $0 [--root <repo-root>]

Lane04 coord-0015 (forte, sem duplicar o backlog que integrou
#mediatek,larb-cells x35): o gate era regex/texto e deixava
passar (medido) remover a description do $ref de
mediatek,larb-id (dt-doc-validate: "'description' is a
dependency of '$ref'"), #mediatek,larb-cells const 1->2 no
schema, gap 6 entrando no enum de larb-id e o acoplamento
mt6991<->common-id 2 trocado. Agora o YAML e parseado e
pinado: properties/required/compatible exatos, consts de
cells, enum+$ref+description de common-id/larb-id, toda prop
vendor/$ref com description, allOf do smi-common exato e
examples sem "okay".

Lane02 noite-0753: os 3 bindings iommu/smi eram os ultimos do
subsistema com additionalProperties:false (excecao fraca em
dt-binding-exceptions.txt; nao enxerga allOf/$ref). Agora os 4
fecham com unevaluatedProperties:false e as 3 excecoes saem.
Furo vizinho fechado junto: smi-common/smi-larb nao pinavam reg
por id (janela trocada entre ids validava); allOf de reg por
common-id (3) e larb-id (35) pinado aqui, idem reg/IRQ por
compatible do iommu (antes sem pin no gate) e maxItems=1 em
reg/interrupts (minItems=1 e invalido no meta-schema cell.yaml
para entrada unica; reg/interrupts sao required).

Lote-0453: o censo do dtsi era regex sobre texto cru e sem
censo de propriedades -- clocks = <&smi_larb0 1>; apos o
status (prop vendor que o docstring diz barrar),
/delete-property/ status; dentro do no (sem status ==
enabled, contagem de texto intacta) e texto em comentario
mascarando o censo passavam rc=0; no YAML, chave top-level
extra (select: false desliga a selecao do binding no
dt-schema; patternProperties reabre o fechamento) nao era
pinada. Agora: comentarios removidos antes do censo, censo
exato de propriedades do dtsi, /delete-*/ e override
&label{/&{/ banidos no fragmento, e chaves top-level +
$schema pinados nos 4 bindings.
"""
import argparse
import re
import sys
from collections import Counter
from pathlib import Path

import yaml

DTSI = "arch/arm64/boot/dts/mediatek/mt6899-iommu-smi.dtsi"
BINDIR = "Documentation/devicetree/bindings/iommu"
# file -> (compatibles, required props)
BINDINGS = {
    "mediatek,mt6899-iommu.yaml": (
        {"mediatek,mt6899-disp-iommu", "mediatek,mt6899-mdp-iommu",
         "mediatek,mt6899-apu-iommu0", "mediatek,mt6899-apu-iommu1"},
        ["compatible", "reg", "interrupts", '"#iommu-cells"', "status"]),
    "mediatek,mt6899-smi-common.yaml": (
        {"mediatek,mt6899-smi-common", "mediatek,mt6991-smi-common"},
        ["compatible", "reg", "mediatek,common-id", "status"]),
    "mediatek,mt6899-smi-larb.yaml": (
        {"mediatek,mt6899-smi-larb"},
        ["compatible", "reg", '"#mediatek,larb-cells"',
         "mediatek,larb-id", "status"]),
    # fase B providers: apummu do APU (no fora do dtsi iommu-smi)
    "mediatek,rv-apummu-mt6899.yaml": (
        {"mediatek,rv-apummu-mt6899"},
        ["compatible", '"#address-cells"', '"#size-cells"',
         "dma-ranges", "status"]),
}
COUNTS = {"mediatek,mt6899-disp-iommu": 1, "mediatek,mt6899-mdp-iommu": 1,
          "mediatek,mt6899-apu-iommu0": 1, "mediatek,mt6899-apu-iommu1": 1,
          "mediatek,mt6899-smi-common": 2, "mediatek,mt6991-smi-common": 1,
          "mediatek,mt6899-smi-larb": 35}
LARB_IDS = {0, 1, 2, 3, 4, 5, 7, 8, 9, 11, 12, 13, 14, 15, 16, 17, 18,
            19, 20, 21, 22, 23, 25, 26, 27, 28, 29, 30, 32, 33, 34, 35,
            36, 37, 38}

# file -> (properties exatas, consts {prop: valor}, fechamento)
PIN = {
    "mediatek,mt6899-iommu.yaml": (
        {"compatible", "reg", "interrupts", "#iommu-cells", "status"},
        {"#iommu-cells": 1, "status": "disabled"},
        "unevaluatedProperties"),
    "mediatek,mt6899-smi-common.yaml": (
        {"compatible", "reg", "mediatek,common-id", "status"},
        {"status": "disabled"}, "unevaluatedProperties"),
    "mediatek,mt6899-smi-larb.yaml": (
        {"compatible", "reg", "#mediatek,larb-cells",
         "mediatek,larb-id", "status"},
        {"#mediatek,larb-cells": 1, "status": "disabled"},
        "unevaluatedProperties"),
    "mediatek,rv-apummu-mt6899.yaml": (
        {"compatible", "#address-cells", "#size-cells",
         "dma-ranges", "status"},
        {"#address-cells": 2, "#size-cells": 2,
         "status": "disabled"}, "unevaluatedProperties"),
}
# prop vendor -> enum exato (None = sem enum, so $ref/description)
ID_PROPS = {"mediatek,common-id": [0, 1, 2],
            "mediatek,larb-id": sorted(LARB_IDS)}
UINT32_REF = "/schemas/types.yaml#/definitions/uint32"
# id/compatible -> janela reg descrita no dtsi (size 0x1000);
# sem o pin, janela trocada entre ids validava no schema.
COMMON_REG = {0: 0x1E801000, 1: 0x1E809000, 2: 0x1E806000}
LARB_REG = {0: 0x1440C000, 1: 0x1440D000, 2: 0x1F002000,
            3: 0x1F802000, 4: 0x1602E000, 5: 0x1600D000,
            7: 0x17010000, 8: 0x17810000, 9: 0x15001000,
            11: 0x15230000, 12: 0x15320000, 13: 0x1A001000,
            14: 0x1A002000, 15: 0x15140000, 16: 0x1A010000,
            17: 0x1A011000, 18: 0x15006000, 19: 0x1A018000,
            20: 0x14410000, 21: 0x14411000, 22: 0x15530000,
            23: 0x15630000, 25: 0x1A016000, 26: 0x1A017000,
            27: 0x1A003000, 28: 0x15720000, 29: 0x1A004000,
            30: 0x1B801000, 32: 0x14020000, 33: 0x1420F000,
            34: 0x1A013000, 35: 0x1A015000, 36: 0x1A012000,
            37: 0x1A014000, 38: 0x15190000}
IOMMU_REG_IRQ = {"mediatek,mt6899-disp-iommu": (0x1E816000, 672),
                 "mediatek,mt6899-mdp-iommu": (0x1E81B000, 667),
                 "mediatek,mt6899-apu-iommu0": (0x19010000, 302),
                 "mediatek,mt6899-apu-iommu1": (0x19015000, 307)}


def _reg_items(addr):
    return {"items": [{"items": [{"const": 0}, {"const": addr},
                                  {"const": 0}, {"const": 0x1000}]}]}


def _id_reg_pin(prop, ident, addr):
    return {"if": {"properties": {prop: {"const": ident}}},
            "then": {"properties": {"reg": _reg_items(addr)}}}


COMMON_ALLOF = [{
    "if": {"properties": {"compatible": {"contains": {
        "const": "mediatek,mt6991-smi-common"}}}},
    "then": {"properties": {"mediatek,common-id": {"const": 2}}},
    "else": {"properties": {"mediatek,common-id": {
        "enum": [0, 1]}}},
}] + [_id_reg_pin("mediatek,common-id", i, a)
      for i, a in COMMON_REG.items()]
LARB_ALLOF = [_id_reg_pin("mediatek,larb-id", i, a)
              for i, a in LARB_REG.items()]
IOMMU_ALLOF = [{
    "if": {"properties": {"compatible": {"contains": {
        "const": compat}}}},
    "then": {"properties": {
        "reg": _reg_items(addr),
        "interrupts": {"items": [{"items": [
            {"const": 0}, {"const": irq}, {"const": 4}]}]}}},
} for compat, (addr, irq) in IOMMU_REG_IRQ.items()]


def _check_schema(name, text, compats, required, fail):
    """Pin estrutural do YAML parseado (comentario nao conta)."""
    try:
        doc = yaml.safe_load(text)
    except Exception as e:
        fail(f"{name}: YAML invalido: {e}")
        return
    if not isinstance(doc, dict):
        fail(f"{name}: documento nao e mapping")
        return
    if doc.get("$id") != f"http://devicetree.org/schemas/iommu/{name}#":
        fail(f"{name}: $id divergente")
    # chave top-level extra reabre o gate sem tocar nas
    # pinadas: select:false desliga a selecao do binding,
    # patternProperties torna prop vendor "avaliada".
    top = {"$id", "$schema", "title", "maintainers",
           "description", "properties", "required",
           "unevaluatedProperties", "examples"}
    if name != "mediatek,rv-apummu-mt6899.yaml":
        top.add("allOf")
    if set(doc) != top:
        fail(f"{name}: chaves top-level {sorted(doc)} != pinadas")
    if doc.get("$schema") != \
            "http://devicetree.org/meta-schemas/core.yaml#":
        fail(f"{name}: $schema divergente")
    props_want, consts, closure = PIN[name]
    if doc.get(closure) is not False:
        fail(f"{name}: {closure} != false")
    other = ("unevaluatedProperties" if closure == "additionalProperties"
             else "additionalProperties")
    if other in doc:
        fail(f"{name}: fechamento duplicado {other}")
    req = [r.strip('"') for r in required]
    if doc.get("required") != req:
        fail(f"{name}: required {doc.get('required')} != {req}")
    props = doc.get("properties") or {}
    if set(props) != props_want:
        fail(f"{name}: properties {sorted(props)} != "
             f"{sorted(props_want)} (prop extra/ausente)")
    compat = props.get("compatible") or {}
    got = compat.get("enum") or ([compat["const"]]
                                  if "const" in compat else [])
    if set(got) != compats or len(got) != len(compats):
        fail(f"{name}: compatible {got} != censo {sorted(compats)}")
    for prop, val in consts.items():
        if (props.get(prop) or {}).get("const") != val:
            fail(f"{name}: {prop} const != {val!r}")
    for prop in ("reg", "interrupts"):
        if prop in props and ((props[prop] or {}).get("maxItems") != 1
                              or "minItems" in (props[prop] or {})):
            fail(f"{name}: {prop} maxItems != 1 ou minItems presente")
    for prop, spec in props.items():
        spec = spec or {}
        # dt-doc-validate: vendor/$ref sem description e erro
        # ("'description' is a dependency of '$ref'"); o gate
        # local tem que reprovar igual, nao so o CI upstream.
        if "$ref" in spec or "," in prop or prop == "dma-ranges":
            if not str(spec.get("description") or "").strip():
                fail(f"{name}: {prop} sem description "
                     f"($ref/vendor exige)")
        if prop in ID_PROPS:
            if spec.get("$ref") != UINT32_REF:
                fail(f"{name}: {prop} $ref != uint32")
            if spec.get("enum") != ID_PROPS[prop]:
                fail(f"{name}: {prop} enum != censo fechado "
                     f"{ID_PROPS[prop]}")
    if name == "mediatek,mt6899-smi-common.yaml" \
            and doc.get("allOf") != COMMON_ALLOF:
        fail(f"{name}: allOf mt6991<->common-id 2 + reg/id divergente")
    if name == "mediatek,mt6899-smi-larb.yaml" \
            and doc.get("allOf") != LARB_ALLOF:
        fail(f"{name}: allOf reg por larb-id divergente")
    if name == "mediatek,mt6899-iommu.yaml" \
            and doc.get("allOf") != IOMMU_ALLOF:
        fail(f"{name}: allOf reg/IRQ por compatible divergente")
    examples = doc.get("examples") or []
    blob = "\n".join(str(e) for e in examples)
    if not examples or '"disabled"' not in blob or '"okay"' in blob:
        fail(f"{name}: examples sem disabled ou com okay")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    root = Path(ap.parse_args().root)
    fails = []

    def fail(msg):
        fails.append(msg)

    dtsi_p = root / DTSI
    if not dtsi_p.is_file():
        fail(f"ausente: {DTSI}")
        dtsi = ""
    else:
        dtsi = dtsi_p.read_text()
    # comentario nao e no: sem remover, texto comentado
    # mascara o censo e prop real some atras dele.
    dtsi = re.sub(r"/\*.*?\*/", "", dtsi, flags=re.S)
    dtsi = re.sub(r"//[^\n]*", "", dtsi)
    if re.search(r"/delete-(?:node|property)/", dtsi) or \
            re.search(r"&(?:\w+|\{[^}]*\})\s*\{", dtsi):
        fail("dtsi: /delete-*/ ou override &label{ (flip oculto)")
    # censo exato de propriedades: prop vendor extra apos o
    # status (clocks/smi-supply/power-domains) ou duplicada
    # last-wins reprova aqui, nao so no dtbs_check.
    props = Counter(re.findall(r"^\s*([#\w,-]+)\s*=", dtsi, re.M))
    want_props = {"compatible": 42, "reg": 42, "status": 42,
                  "#mediatek,larb-cells": 35,
                  "mediatek,larb-id": 35, "interrupts": 4,
                  "#iommu-cells": 4, "mediatek,common-id": 3}
    if dict(props) != want_props:
        fail(f"censo de props DT {dict(props)} != {want_props}")
    # single-string compatible only: a fallback list must fail
    for m in re.finditer(r'compatible\s*=\s*([^;]+);', dtsi):
        if m.group(1).count('"') != 2:
            fail(f"compatible com fallback: {m.group(0).strip()}")
    counts = Counter(re.findall(r'compatible\s*=\s*"([^"]+)"\s*;', dtsi))
    if dict(counts) != COUNTS:
        fail(f"censo DT {dict(counts)} != esperado {COUNTS}")
    if len(re.findall(r'status\s*=\s*"disabled"\s*;', dtsi)) != 42:
        fail('status="disabled" != 42 no dtsi')
    if re.search(r'status\s*=\s*"(?!disabled")', dtsi):
        fail("status nao-disabled no dtsi")
    if len(re.findall(r'#iommu-cells\s*=\s*<1>\s*;', dtsi)) != 4:
        fail("#iommu-cells=<1> != 4")
    # provider data: consumer form is <&smi_larbN port> (1 cell);
    # a missing/extra cell count must fail, never validate loose.
    if len(re.findall(r'#mediatek,larb-cells\s*=\s*<1>\s*;', dtsi)) != 35:
        fail("#mediatek,larb-cells=<1> != 35")
    for prop, allowed, n in (("mediatek,common-id", {0, 1, 2}, 3),
                             ("mediatek,larb-id", LARB_IDS, 35)):
        ids = [int(x) for x in
               re.findall(rf'{re.escape(prop)}\s*=\s*<(\d+)>\s*;', dtsi)]
        if len(ids) != n or set(ids) != allowed or len(set(ids)) != n:
            fail(f"{prop}: ids {sorted(ids)} != censo fechado")
    # reg do DT == pin do schema, por id/compatible: janela
    # trocada no DTS falha aqui mesmo sem dtbs_check (fase A).
    nodes = re.findall(
        r'compatible\s*=\s*"([^"]+)"\s*;\s*'
        r'reg\s*=\s*<0x0\s+(0x[0-9a-fA-F]+)\s+0x0\s+0x1000>\s*;'
        r'(?:\s*interrupts\s*=\s*<0\s+(\d+)\s+4>\s*;)?'
        r'(?:\s*#[-\w,]+\s*=\s*<1>\s*;)?'
        r'(?:\s*mediatek,(?:common|larb)-id\s*=\s*<(\d+)>\s*;)?',
        dtsi)
    if len(nodes) != 42:
        fail(f"nos parseados {len(nodes)} != 42 (reg fora do padrao?)")
    for compat, addr, irq, ident in nodes:
        addr = int(addr, 16)
        if compat in IOMMU_REG_IRQ:
            if (addr, int(irq)) != IOMMU_REG_IRQ[compat]:
                fail(f"{compat}: reg/irq DT != pin")
        elif compat.endswith("smi-common"):
            if COMMON_REG.get(int(ident)) != addr:
                fail(f"common-id {ident}: reg DT != pin")
        elif compat == "mediatek,mt6899-smi-larb":
            if LARB_REG.get(int(ident)) != addr:
                fail(f"larb-id {ident}: reg DT != pin")

    bindir = root / BINDIR
    present = sorted(p.name for p in bindir.glob("*.yaml")) \
        if bindir.is_dir() else []
    if present != sorted(BINDINGS):
        fail(f"bindings {present} != censo {sorted(BINDINGS)}")
    for name, (compats, required) in BINDINGS.items():
        p = bindir / name
        if not p.is_file():
            continue
        _check_schema(name, p.read_text(), compats, required, fail)

    if fails:
        for f in fails:
            print(f"FAIL iommu-binding: {f}", file=sys.stderr)
        return 1
    print("OK iommu-binding: 4 bindings, 8 compatibles, 42 nos disabled, "
          "schema pinado (cells/enum/$ref+description/allOf)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
