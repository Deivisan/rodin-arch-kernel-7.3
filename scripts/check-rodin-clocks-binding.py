#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Fail-closed gate: MT6899 clock bindings <-> DT (lane A-BND).

NAO-FLASHABLE, HW=0. Residual na base c05b172: iommu/pinctrl/
memory ja tem checker rodando em scripts/ci/mini-build.sh, mas
nenhum gate do CI nomeia os 2 schemas de clock e nenhum dos dois
pina status (additionalProperties: false sem propriedade status;
iommu/pinctrl pinam const: disabled). Sem dt_validate/
dt_binding_check/dtbs_check no workflow, um flip de status ou
compatible estrangeiro nos 7 nos de mt6899-clocks.dtsi passava
sem gate nomeado. Este checker fecha o censo: enum dos 2 schemas
== compatibles do DTS (4+3, sem fallback alem de syscon no
mmsys), status const disabled nos schemas e nos 7 nos,
#clock-cells const 1, required completo, examples presentes.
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
CLOCK_ENUM = {
    "mediatek,mt6899-topckgen",
    "mediatek,mt6899-infra_infracfg_ao_reg",
    "mediatek,mt6899-apmixedsys",
    "mediatek,mt6899-pericfg_ao",
}
MMSYS_ENUM = {
    "mediatek,mt6899-mmsys0",
    "mediatek,mt6899-mmsys1",
    "mediatek,mt6899-ovlsys_config",
}


def _enum_set(node):
    out = set()
    if isinstance(node, dict):
        for k, v in node.items():
            if k == "enum" and isinstance(v, list):
                out |= {x for x in v if isinstance(x, str)}
            else:
                out |= _enum_set(v)
    elif isinstance(node, list):
        for v in node:
            out |= _enum_set(v)
    return out


def _check_schema(name, text, want_enum, errs):
    try:
        doc = yaml.safe_load(text)
    except Exception as e:  # yaml quebrado = FAIL, nunca skip
        errs.append(f"{name}: YAML invalido: {e}")
        return
    if not isinstance(doc, dict):
        errs.append(f"{name}: documento nao e mapping")
        return
    if doc.get("additionalProperties") is not False:
        errs.append(f"{name}: additionalProperties != false")
    if not doc.get("examples"):
        errs.append(f"{name}: examples ausente/vazio (check vacuoso)")
    req = set(doc.get("required") or [])
    if not {"compatible", "reg", "#clock-cells"} <= req:
        errs.append(f"{name}: required incompleto: {sorted(req)}")
    props = doc.get("properties") or {}
    if (props.get("#clock-cells") or {}).get("const") != 1:
        errs.append(f"{name}: #clock-cells const != 1")
    # O pin que faltava na base: status livre/ausente nao prova
    # no disabled; iommu/pinctrl ja pinam const: disabled.
    if (props.get("status") or {}).get("const") != "disabled":
        errs.append(f"{name}: status nao pinado const disabled")
    got = _enum_set((props.get("compatible") or {}))
    if got != want_enum:
        errs.append(f"{name}: enum {sorted(got)} != {sorted(want_enum)}")


def check_texts(clock_yaml, mmsys_yaml, dtsi):
    """Funcao pura (mutacao em memoria no teste). [] = PASS."""
    errs = []
    _check_schema(CLOCK, clock_yaml, CLOCK_ENUM, errs)
    _check_schema(MMSYS, mmsys_yaml, MMSYS_ENUM, errs)
    body = re.sub(r"/\*.*?\*/", "", dtsi, flags=re.S)
    body = re.sub(r"//[^\n]*", "", body)
    nodes = re.findall(r'compatible\s*=\s*([^;]+);', body)
    compats = []
    for n in nodes:
        strs = re.findall(r'"([^"]+)"', n)
        compats.append(strs)
        extra = [s for s in strs if s != "syscon"]
        if len(extra) != 1:
            errs.append(f"DTS: compatible com fallback/extra: {strs}")
        if "syscon" in strs and extra and extra[0] not in MMSYS_ENUM:
            errs.append(f"DTS: syscon fora do mmsys: {strs}")
    flat = [s for strs in compats for s in strs if s != "syscon"]
    if sorted(flat) != sorted(CLOCK_ENUM | MMSYS_ENUM):
        errs.append(f"DTS: censo {sorted(flat)} != 7 esperados")
    if len(re.findall(r'status\s*=\s*"disabled"\s*;', body)) != 7:
        errs.append("DTS: status disabled != 7 nos")
    if re.search(r'status\s*=\s*"okay"', body):
        errs.append("DTS: status okay proibido (sem provider+HW+OK)")
    if len(re.findall(r"#clock-cells\s*=\s*<1>\s*;", body)) != 7:
        errs.append("DTS: #clock-cells=<1> != 7 nos")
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
          "(7 nos disabled, status pinado)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
