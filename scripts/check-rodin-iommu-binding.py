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
additionalProperties: false, status const disabled, required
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
        "additionalProperties"),
    "mediatek,mt6899-smi-common.yaml": (
        {"compatible", "reg", "mediatek,common-id", "status"},
        {"status": "disabled"}, "additionalProperties"),
    "mediatek,mt6899-smi-larb.yaml": (
        {"compatible", "reg", "#mediatek,larb-cells",
         "mediatek,larb-id", "status"},
        {"#mediatek,larb-cells": 1, "status": "disabled"},
        "additionalProperties"),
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
COMMON_ALLOF = [{
    "if": {"properties": {"compatible": {"contains": {
        "const": "mediatek,mt6991-smi-common"}}}},
    "then": {"properties": {"mediatek,common-id": {"const": 2}}},
    "else": {"properties": {"mediatek,common-id": {
        "enum": [0, 1]}}},
}]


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
    if "reg" in props and (props["reg"] or {}).get("maxItems") != 1:
        fail(f"{name}: reg maxItems != 1")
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
        fail(f"{name}: allOf mt6991<->common-id 2 divergente")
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
