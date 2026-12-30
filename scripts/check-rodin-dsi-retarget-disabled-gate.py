#!/usr/bin/env python3
"""Gate cross-file: nos DSI/panel/backlight/MIPI-TX retargetados do rodin
(mt6899) seguem status = "disabled" em TODOS os DTS/DTSI rodin/mt6899,
nao so nos nos pinados pelos checkers existentes
(check-rodin-display-panel-disabled.py / check-rodin-dsi-0121-retarget.py,
que fixam arquivo e nos especificos).

Pega o que aqueles nao pegam:
  1. panel/DSI/backlight NOVO em outro arquivo, habilitado ou sem status
     (sem status = implicitamente "okay" no DT);
  2. override por label (&dsi0 { status = "okay"; }) em qualquer arquivo,
     inclusive label arbitrario de no gated definido em qualquer arquivo
     varrido (registry cross-file, nao so labels com nome conhecido);
  3. status duplicado ou diferente de "disabled" num no gated;
  4. override por caminho (&{/soc/dsi@...} { status = "okay"; }) e
     fragment/__overlay__ com target/target-path em no gated,
     inclusive target = <&{/soc/dsi@...}> (referencia por caminho);
  5. /delete-property/ status; em no/override gated (apagar o disabled
     reabilita implicitamente) e status nao-literal (macro) em gated;
  6. compatible duplicado (vale o ultimo no dtc): todas as declaracoes
     diretas de compatible contam para classificar o no.

Definicao de no gated: exige exatamente um status direto = "disabled".
Override &label/&{caminho}/__overlay__ gated: se declarar status, tem que
ser "disabled" (amendment sem status nao habilita nada e e permitido,
mas /delete-property/ status; nunca e permitido).
Zero nos gated encontrados = fail-closed (exit 2), scan quebrado nao passa.

Nao autoriza nada: sem flip, sem flash/reboot/UFS. HW 0/190 NAO-FLASHABLE.
Uso: check-dsi-retarget-disabled-gate.py [arquivo.dts ...]
     sem args: varre arch/arm64/boot/dts/mediatek/{mt6899,*-rodin}*.{dts,dtsi}
     do checkout local do repo ($RODIN_REPO ou diretório atual).
Exit 0 PASS, 1 violacao, 2 ilegivel/sem nos gated.
"""
import os
import re
import sys
from pathlib import Path

NAME_RE = re.compile(
    r"^(dsi.*|panel.*|backlight.*|.*-backlight|mipi-tx.*|dsiphy.*)$")
COMPAT_RE = re.compile(
    r"((?:^|[-,])dsi(?:[\"-])|,lcm\"|rodin-o10|mipi-tx|mipi-dphy|"
    r"panel|backlight)")
LABEL_RE = re.compile(
    r"^(dsi\d+|panel\d*|rodin_.*_dsc_vdo|dsiphy\d+|mipi_tx_config\d+|"
    r".*backlight.*)$")
HEADER_RE = re.compile(
    r"(?:(?P<label>[A-Za-z_][\w]*)\s*:\s*)?"
    r"(?P<name>[A-Za-z_][\w.-]*(?:@[0-9a-fA-F]+)?)\s*\{"
    r"|&(?P<ref>[A-Za-z_][\w]*)\s*\{"
    r"|&\{(?P<pathref>[^}]*)\}\s*\{")


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/",
                  lambda m: "\n" * m.group(0).count("\n"), text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def direct_props(block):
    """Props no nivel direto do bloco (depth 0).

    Retorna (status, compatible, apaga_status, target, target_path).
    status nao-literal (macro/expressao) vira sentinela != "disabled":
    num override gated ele nao pode passar como "sem status".
    compatible junta TODAS as declaracoes: duplicado vale o ultimo no
    dtc, entao olhar so a primeira deixava esconder o compatible gated.
    """
    block = re.sub(r"&\{\s*([^}]*?)\s*\}",
                   lambda m: "&\x01" + m.group(1).strip() + "\x02", block)
    status, depth, buf = [], 0, ""
    for ch in block:
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
        elif depth == 0:
            buf += ch
    for m in re.finditer(r'(?<![\w,-])status\s*=\s*([^;]*);', buf):
        v = m.group(1).strip()
        q = re.fullmatch(r'"([^"]*)"', v)
        status.append(q.group(1) if q else f"<nao-literal:{v}>")
    compat = " ".join(re.findall(
        r'(?<![\w,-])compatible\s*=\s*([^;]*);', buf))
    delete_status = bool(re.search(r"/delete-property/\s*status\s*;", buf))
    m = re.search(r'(?<![\w,-])target\s*=\s*<\s*&([A-Za-z_][\w]*)\s*>\s*;', buf)
    target = m.group(1) if m else None
    m = re.search(r'(?<![\w,-])target-path\s*=\s*"([^"]*)"', buf)
    target_path = m.group(1) if m else None
    if target_path is None:
        # target = <&{/soc/dsi@...}> (mascarado acima) e referencia
        # por caminho, mesma semantica de target-path; sem isto o
        # fragment/__overlay__ escapava mesmo habilitando o no gated.
        m = re.search(
            r'(?<![\w,-])target\s*=\s*<\s*&\x01([^\x02]*)\x02\s*>\s*;', buf)
        if m:
            target_path = m.group(1).strip()
    return status, compat, delete_status, target, target_path


def brace_block(text, open_idx):
    """Indice do '}' que fecha o '{' em open_idx, ou None."""
    depth, i = 0, open_idx
    while i < len(text):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return None


def parse_file(path):
    """Retorna (entradas, violacoes_de_parse)."""
    text = strip_comments(path.read_text())
    entries, violations = [], []
    for m in HEADER_RE.finditer(text):
        start = m.end() - 1
        end = brace_block(text, start)
        if end is None:
            violations.append(f"{path.name}: bloco sem fechar em "
                              f"offset {start}")
            continue
        block = text[start + 1:end]
        status, compat, delete_status, target, target_path = \
            direct_props(block)
        entries.append({
            "path": path, "line": text.count("\n", 0, m.start()) + 1,
            "start": m.start(), "end": end, "block": block,
            "label": m.group("label"), "name": m.group("name"),
            "ref": m.group("ref"),
            "pathref": (m.group("pathref") or "").strip() or None,
            "status": status, "compat": compat,
            "delete_status": delete_status,
            "target": target, "target_path": target_path,
        })
    return entries, violations


def is_gated_node(entry):
    if not entry["name"]:
        return False
    name = entry["name"].split("@")[0]
    return bool(NAME_RE.match(name) or COMPAT_RE.search(entry["compat"]))


def full_paths(entries):
    """Caminho DT de cada no nomeado, pela contencao dos blocos."""
    nodes = [e for e in entries if e["name"]]
    paths = {}
    for e in nodes:
        ancestors = [a for a in nodes
                     if a is not e and a["start"] < e["start"]
                     and a["end"] > e["end"]]
        ancestors.sort(key=lambda a: a["start"])
        paths[id(e)] = "/" + "/".join(
            [a["name"] for a in ancestors] + [e["name"]])
    return paths


def path_is_gated(ref_path, gated_paths, gated_labels):
    if not ref_path:
        return False
    if ref_path in gated_paths or ref_path in gated_labels:
        return True
    if LABEL_RE.match(ref_path):
        return True
    last = ref_path.rstrip("/").rsplit("/", 1)[-1].split("@")[0]
    return bool(NAME_RE.match(last))


def check_override(entry, where, violations):
    """Override gated: status declarado tem que ser disabled e apagar
    o status (delete-property) reabilita implicitamente: proibido."""
    if entry["delete_status"]:
        violations.append(
            f"{where} /delete-property/ status "
            f"(apaga o disabled; gate: disabled)")
    for s in entry["status"]:
        if s != "disabled":
            violations.append(
                f'{where} status="{s}" (gate: disabled)')


def check_files(files):
    """Retorna (violacoes, gated_por_arquivo)."""
    parsed, violations = {}, []
    for f in files:
        entries, v = parse_file(f)
        parsed[f] = entries
        violations += v
    # Registry cross-file: label/caminho de TODO no gated varrido, para
    # override com label arbitrario nao escapar so por nao casar LABEL_RE.
    gated_labels, gated_paths = set(), set()
    for entries in parsed.values():
        paths = full_paths(entries)
        for e in entries:
            if is_gated_node(e):
                if e["label"]:
                    gated_labels.add(e["label"])
                gated_paths.add(paths[id(e)])
    gated_per_file = {}
    for f in files:
        gated = 0
        for e in parsed[f]:
            where = f"{f.name}:{e['line']}"
            if e["ref"]:
                if not (LABEL_RE.match(e["ref"])
                        or e["ref"] in gated_labels):
                    continue
                gated += 1
                check_override(e, f"{where} override &{e['ref']}",
                               violations)
                continue
            if e["pathref"]:
                if not path_is_gated(e["pathref"], gated_paths,
                                     gated_labels):
                    continue
                gated += 1
                check_override(e, f"{where} override &{{{e['pathref']}}}",
                               violations)
                continue
            if e["name"].split("@")[0] == "fragment" and (
                    (e["target"] and (LABEL_RE.match(e["target"])
                                      or e["target"] in gated_labels))
                    or path_is_gated(e["target_path"], gated_paths,
                                     gated_labels)):
                m = re.search(r"__overlay__\s*\{", e["block"])
                if not m:
                    continue
                end = brace_block(e["block"], m.end() - 1)
                if end is None:
                    violations.append(
                        f"{where} __overlay__ sem fechar")
                    continue
                status, _, delete_status, _, _ = direct_props(
                    e["block"][m.end():end])
                gated += 1
                check_override(
                    {"status": status, "delete_status": delete_status},
                    f"{where} fragment/__overlay__ target="
                    f"{e['target'] or e['target_path']}", violations)
                continue
            if not is_gated_node(e):
                continue
            gated += 1
            where = f"{where} {e['name']}"
            if e["delete_status"]:
                violations.append(
                    f"{where} /delete-property/ status "
                    f"(apaga o disabled; gate: disabled)")
            if not e["status"]:
                violations.append(
                    f"{where} sem status (implicito okay; "
                    f"gate: disabled)")
            elif e["status"] != ["disabled"]:
                violations.append(
                    f"{where} status={e['status']} "
                    f"(gate: exatamente [disabled])")
        gated_per_file[f] = gated
    return violations, gated_per_file


def default_files():
    repo = Path(os.environ.get(
        "RODIN_REPO", Path(__file__).resolve().parents[1]))
    d = repo / "arch/arm64/boot/dts/mediatek"
    files = sorted(set(d.glob("mt6899*.dts")) | set(d.glob("mt6899*.dtsi"))
                   | set(d.glob("*rodin*.dts")) | set(d.glob("*rodin*.dtsi")))
    return files


def main(argv):
    files = [Path(a) for a in argv] or default_files()
    if not files:
        print("FAIL-CLOSED: nenhum DTS encontrado")
        return 2
    try:
        all_v, gated_per_file = check_files(files)
    except OSError as e:
        print(f"FAIL-CLOSED: {e}")
        return 2
    total_gated = 0
    for f in files:
        total_gated += gated_per_file[f]
        print(f"{f.name}: nos gated={gated_per_file[f]}")
    print(f"arquivos={len(files)} nos_gated={total_gated}")
    if total_gated == 0:
        print("FAIL-CLOSED: zero nos gated (scan quebrado nao passa)")
        return 2
    if all_v:
        for v in all_v:
            print(f"VIOLACAO: {v}")
        print(f"FAIL: {len(all_v)} violacao(oes) do gate disabled")
        return 1
    print("PASS: todo no DSI/panel/backlight/MIPI-TX retargetado "
          "status=disabled, nenhum override habilita")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
