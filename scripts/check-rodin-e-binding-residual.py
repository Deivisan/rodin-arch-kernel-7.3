#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""E-BND: binding residual lvts/charger/idle-states/opp (rodin 7.3).

Fail-closed, sem dt_validate no CI (workflow e do integrador): este
checker amarra os 4 contratos que o dt_binding_check validaria --
schema no path canonico, compatible const == no DTS, fechado
(additionalProperties/unevaluatedProperties false), status definido
(senao o no disabled do DTS e rejeitado pelo schema), example com
compatible + status disabled, no DTS disabled -- censado em
todos os DTS/DTSI mediatek, nao so no arquivo canonico:
override &label no board ligava o no sem ser lido (lote 0446).
idle-states usa o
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


def check(files, all_dts=None):
    """files: dict path->texto (None = ausente). Retorna lista de erros.

    all_dts: dict path->texto de TODOS os DTS/DTSI mediatek (main
    coleta). Sem ele, o censo cai nos DTS canonicos de files --
    mas override &label ou 2o no em outro arquivo (board
    mt6899-rodin.dts e o padrao canonico) ligava o no sem este
    checker ler o arquivo (lote 0446); com all_dts, nos,
    overrides e idle-states sao censados em todos os arquivos.
    """
    errors = []
    if all_dts is None:
        census = {p: t for p, t in files.items()
                  if t is not None and p.endswith(
                      (".dts", ".dtsi", ".dtso"))}
    else:
        census = dict(all_dts)
        if not census:
            errors.append("censo DTS mediatek vazio (fail-closed)")
    census = {p: strip_comments(t) for p, t in census.items()}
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
        if not nodes_with_compatible(strip_comments(dts), compat):
            errors.append(f"{name}: no {compat} nao descrito em {dts_path}")
            continue
        # censo em todos os arquivos: 2o no ou override &label em
        # outro DTS (board) tambem mescla no DTB (lote 0446)
        labels = set()
        for cpath, ctext in sorted(census.items()):
            for node_props, status, label in \
                    nodes_with_compatible(ctext, compat):
                if label:
                    labels.add(label)
                if status != "disabled":
                    errors.append(f"{name}: no DTS em {cpath} "
                                  f"status={status!r}, esperado disabled")
                extra = node_props - set(props)
                if extra:
                    errors.append(f"{name}: props do no em {cpath} fora "
                                  f"do schema: {sorted(extra)}")
        for label in sorted(labels):
            for cpath, ctext in sorted(census.items()):
                for oprops, ostatus in label_overrides(ctext, label):
                    if ostatus not in (None, "disabled"):
                        errors.append(f"{name}: override &{label} em "
                                      f"{cpath} status={ostatus!r}, "
                                      "esperado disabled")
                    oextra = oprops - set(props)
                    if oextra:
                        errors.append(f"{name}: props do override "
                                      f"&{label} em {cpath} fora do "
                                      f"schema: {sorted(oextra)}")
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
    # todos os nos arm,idle-state de TODOS os arquivos do censo
    # (nao so o 1o bloco do DTS canonico: 2o bloco/no/override em
    # outro arquivo, ex. board, tambem liga idle -- lote 0446)
    nodes = 0
    idle_labels = set()
    for cpath, ctext in sorted(census.items()):
        if cpath != IDLE_DTS and re.search(r"idle-states\s*\{", ctext):
            errors.append(f"idle-states: bloco fora do DTS canonico "
                          f"em {cpath} (entry-method nao censado)")
        nodes += len(re.findall(
            r'compatible\s*=\s*"arm,idle-state"\s*;', ctext))
        idle_labels.update(re.findall(
            r'([A-Za-z_][\w-]*)\s*:\s*[\w-]+\s*\{\s*'
            r'compatible\s*=\s*"arm,idle-state"', ctext))
        for body in re.findall(r"\{([^{}]*)\}", ctext):
            if '"arm,idle-state"' not in body:
                continue
            props = set(re.findall(r"(?m)^\s*([#\w,.-]+)\s*(?:=|;)", body))
            extra = props - IDLE_PROPS
            if extra:
                errors.append(f"idle-states: props fora da allowlist "
                              f"em {cpath}: {sorted(extra)}")
            missing = IDLE_REQUIRED - props
            if missing:
                errors.append(f"idle-states: props obrigatorias "
                              f"ausentes em {cpath}: {sorted(missing)}")
            st = re.search(r'status\s*=\s*"([^"]+)"', body)
            if st and st.group(1) != "disabled":
                errors.append(f"idle-states: status={st.group(1)!r} "
                              f"em {cpath} != disabled")
    if not nodes:
        errors.append("idle-states: nenhum no arm,idle-state")
    for label in sorted(idle_labels):
        for cpath, ctext in sorted(census.items()):
            for oprops, ostatus in label_overrides(ctext, label):
                if ostatus not in (None, "disabled"):
                    errors.append(f"idle-states: override &{label} em "
                                  f"{cpath} status={ostatus!r} != disabled")
                oextra = oprops - IDLE_PROPS
                if oextra:
                    errors.append(f"idle-states: props do override "
                                  f"&{label} em {cpath} fora da "
                                  f"allowlist: {sorted(oextra)}")
    return errors


def main(root="."):
    root = Path(root)
    paths = [s[1] for s in SCHEMAS] + [s[3] for s in SCHEMAS] + [IDLE_DTS]
    files = {}
    for p in set(paths):
        f = root / p
        files[p] = f.read_text() if f.is_file() else None
    # censo completo mediatek: override/no em qualquer arquivo
    # (board incluso) mescla no DTB (lote 0446)
    dts_dir = root / "arch/arm64/boot/dts/mediatek"
    all_dts = {}
    for pat in ("*.dts", "*.dtsi", "*.dtso"):
        for f in sorted(dts_dir.rglob(pat)):
            all_dts[f.relative_to(root).as_posix()] = f.read_text()
    errors = check(files, all_dts)
    for e in errors:
        print(f"FAIL: {e}")
    if errors:
        return 1
    print("PASS: binding residual lvts/charger/opp + idle-states "
          "(schemas canonicos fechados, nos disabled, HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "."))
