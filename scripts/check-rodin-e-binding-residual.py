#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""E-BND: binding residual lvts/charger/idle-states/opp (rodin 7.3).

Fail-closed, sem dt_validate no CI (workflow e do integrador): este
checker amarra os 4 contratos que o dt_binding_check validaria --
schema no path canonico, compatible const == no DTS, fechado
(additionalProperties/unevaluatedProperties false), status definido
(senao o no disabled do DTS e rejeitado pelo schema), example com
compatible + status disabled, no DTS disabled.  idle-states usa o
compatible generico arm,idle-state (sem schema vendor na arvore):
contrato = entry-method arm,psci, props na allowlist upstream,
latencias presentes, nenhum status okay.

Nao habilita nada: zero okay/trip/cooling/escrita.  HW=0.
"""
import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:  # fail-closed: sem parser nao ha prova
    print("FAIL: pyyaml ausente, binding nao validado")
    sys.exit(1)

# (nome, schema canonico, compatible, dts que descreve o no)
SCHEMAS = [
    ("lvts", "Documentation/devicetree/bindings/thermal/mediatek,mt6899-lvts.yaml",
     "mediatek,mt6899-lvts", "arch/arm64/boot/dts/mediatek/mt6899.dtsi"),
    ("charger", "Documentation/devicetree/bindings/power/supply/mediatek,mt6375-chg.yaml",
     "mediatek,mt6375-chg", "arch/arm64/boot/dts/mediatek/mt6899-charger-battery.dtsi"),
    ("opp", "Documentation/devicetree/bindings/cpufreq/mediatek,mt6899-cpufreq-hw.yaml",
     "mediatek,mt6899-cpufreq-hw", "arch/arm64/boot/dts/mediatek/mt6899-opp-cpufreq.dtsi"),
]
IDLE_DTS = "arch/arm64/boot/dts/mediatek/mt6899.dtsi"
IDLE_PROPS = {"compatible", "status", "arm,psci-suspend-param",
              "local-timer-stop", "entry-latency-us", "exit-latency-us",
              "min-residency-us"}
IDLE_REQUIRED = {"compatible", "entry-latency-us", "exit-latency-us",
                 "min-residency-us"}


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def block_props(dts, start):
    """(props, status) do nivel do bloco aberto em dts[start] == '{'."""
    depth, i = 0, start
    while i < len(dts):
        if dts[i] == "{":
            depth += 1
        elif dts[i] == "}":
            depth -= 1
            if depth == 0:
                break
        i += 1
    body = dts[start:i]
    # so props do nivel do no (sem filhos): remove blocos aninhados
    # iterativamente (filho com neto nao vaza status/props p/ o pai)
    while True:
        stripped = re.sub(r"\{[^{}]*\}", " <nested> ", body)
        if stripped == body:
            break
        body = stripped
    props = re.findall(r"(?m)^\s*([#\w,.-]+)\s*(?:=|;)", body)
    status = re.search(r'status\s*=\s*"([^"]+)"', body)
    return set(props), (status.group(1) if status else None)


def nodes_with_compatible(dts, compatible):
    """TODOS os nos com esse compatible: (props, status, label).

    So o 1o match era fail-open: um 2o no identico com status okay,
    ou um override &label ligando o no, passava sem o checker ver.
    """
    nodes = []
    for m in re.finditer(r'compatible\s*=\s*"' + re.escape(compatible) +
                         r'"\s*;', dts):
        start = dts.rfind("{", 0, m.start())
        if start < 0:
            continue
        label = re.search(r'([A-Za-z_][\w-]*)\s*:\s*[\w@,.-]+\s*$',
                          dts[:start])
        props, status = block_props(dts, start)
        nodes.append((props, status, label.group(1) if label else None))
    return nodes


def label_overrides(dts, label):
    """(props, status) de cada override &label { ... } no DTS."""
    return [block_props(dts, dts.index("{", m.start()))
            for m in re.finditer(r'&' + re.escape(label) + r'\s*\{', dts)]


def check(files):
    """files: dict path->texto (None = ausente). Retorna lista de erros."""
    errors = []
    for name, schema_path, compat, dts_path in SCHEMAS:
        raw = files.get(schema_path)
        if raw is None:
            errors.append(f"{name}: schema ausente no path canonico {schema_path}")
            continue
        try:
            doc = yaml.safe_load(raw)
        except yaml.YAMLError as exc:
            errors.append(f"{name}: schema nao parseia: {exc}")
            continue
        if not str(doc.get("$id", "")).endswith(
                schema_path.split("bindings/")[-1] + "#"):
            errors.append(f"{name}: $id nao casa o path canonico")
        props = doc.get("properties") or {}
        const = (props.get("compatible") or {}).get("const")
        if const != compat:
            errors.append(f"{name}: compatible const {const!r} != {compat!r}")
        if doc.get("additionalProperties") is not False and \
                doc.get("unevaluatedProperties") is not False:
            errors.append(f"{name}: schema aberto (additional/unevaluated != false)")
        if "status" not in props:
            errors.append(f"{name}: status nao definido; no disabled do DTS "
                          "seria rejeitado pelo schema fechado")
        if "compatible" not in (doc.get("required") or []):
            errors.append(f"{name}: compatible fora de required")
        examples = doc.get("examples") or []
        ex = "\n".join(str(e) for e in examples)
        if compat not in ex or 'status = "disabled"' not in ex:
            errors.append(f"{name}: example sem compatible+status disabled")
        dts = files.get(dts_path)
        if dts is None:
            errors.append(f"{name}: DTS ausente {dts_path}")
            continue
        dts = strip_comments(dts)
        nodes = nodes_with_compatible(dts, compat)
        if not nodes:
            errors.append(f"{name}: no {compat} nao descrito em {dts_path}")
            continue
        for node_props, status, label in nodes:
            if status != "disabled":
                errors.append(f"{name}: no DTS status={status!r}, "
                              "esperado disabled")
            extra = node_props - set(props)
            if extra:
                errors.append(f"{name}: props do no fora do schema: "
                              f"{sorted(extra)}")
            if label:
                for oprops, ostatus in label_overrides(dts, label):
                    if ostatus not in (None, "disabled"):
                        errors.append(f"{name}: override &{label} "
                                      f"status={ostatus!r}, esperado disabled")
                    oextra = oprops - set(props)
                    if oextra:
                        errors.append(f"{name}: props do override &{label} "
                                      f"fora do schema: {sorted(oextra)}")
    # idle-states (arm,idle-state generico, sem schema vendor)
    dts = files.get(IDLE_DTS)
    if dts is None:
        errors.append(f"idle-states: DTS ausente {IDLE_DTS}")
        return errors
    dts = strip_comments(dts)
    m = re.search(r"idle-states\s*\{", dts)
    if not m:
        errors.append("idle-states: bloco ausente")
        return errors
    depth, i = 0, dts.index("{", m.start())
    start = i
    while i < len(dts):
        if dts[i] == "{":
            depth += 1
        elif dts[i] == "}":
            depth -= 1
            if depth == 0:
                break
        i += 1
    block = dts[start:i]
    if 'entry-method = "arm,psci"' not in block:
        errors.append('idle-states: entry-method != "arm,psci"')
    if re.search(r'status\s*=\s*"okay"', block):
        errors.append("idle-states: status okay proibido (HW=0)")
    # todos os nos arm,idle-state do DTS (nao so os do 1o bloco
    # idle-states: um 2o bloco/no fora dele tambem liga idle)
    nodes = re.findall(r'compatible\s*=\s*"arm,idle-state"\s*;', dts)
    if not nodes:
        errors.append("idle-states: nenhum no arm,idle-state")
    for body in re.findall(r"\{([^{}]*)\}", dts):
        if '"arm,idle-state"' not in body:
            continue
        props = set(re.findall(r"(?m)^\s*([#\w,.-]+)\s*(?:=|;)", body))
        extra = props - IDLE_PROPS
        if extra:
            errors.append(f"idle-states: props fora da allowlist: {sorted(extra)}")
        missing = IDLE_REQUIRED - props
        if missing:
            errors.append(f"idle-states: props obrigatorias ausentes: {sorted(missing)}")
        st = re.search(r'status\s*=\s*"([^"]+)"', body)
        if st and st.group(1) != "disabled":
            errors.append(f"idle-states: status={st.group(1)!r} != disabled")
    for label in re.findall(
            r'([A-Za-z_][\w-]*)\s*:\s*[\w-]+\s*\{\s*'
            r'compatible\s*=\s*"arm,idle-state"', dts):
        for oprops, ostatus in label_overrides(dts, label):
            if ostatus not in (None, "disabled"):
                errors.append(f"idle-states: override &{label} "
                              f"status={ostatus!r} != disabled")
            oextra = oprops - IDLE_PROPS
            if oextra:
                errors.append(f"idle-states: props do override &{label} "
                              f"fora da allowlist: {sorted(oextra)}")
    return errors


def main(root="."):
    root = Path(root)
    paths = [s[1] for s in SCHEMAS] + [s[3] for s in SCHEMAS] + [IDLE_DTS]
    files = {}
    for p in set(paths):
        f = root / p
        files[p] = f.read_text() if f.is_file() else None
    errors = check(files)
    for e in errors:
        print(f"FAIL: {e}")
    if errors:
        return 1
    print("PASS: binding residual lvts/charger/opp + idle-states "
          "(schemas canonicos fechados, nos disabled, HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "."))
