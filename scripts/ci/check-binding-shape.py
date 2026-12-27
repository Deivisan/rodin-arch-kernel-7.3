#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""dt-binding fase A: auditoria estrita de forma dos bindings rodin.

NAO-FLASHABLE, HW=0. Isto NAO e dt_binding_check/dtbs_check upstream
(dtschema): a arvore mini nao recebe Documentation/ no overlay e nao ha
dtschema pinado ainda (fase B, ver scripts/ci/DT-BINDING-FASE-A.md).
O que este gate prova, fail-closed, sobre os YAML versionados:
  - conjunto exato de bindings == dt-binding-expected.txt (novo/removido
    sem atualizar a lista = FAIL consciente, nunca skip silencioso);
  - $id == caminho, $schema core, maintainers, title, required
    contendo compatible, compatible com const/enum, compatible
    primario unico entre bindings (fallback generico tipo syscon
    pode repetir; primario duplicado = dois schemas reivindicando
    o mesmo no, dt-mk-schema reprova), examples com compatible e
    sem status okay/ok em qualquer espacamento (example nao
    habilita no);
  - fechamento: unevaluatedProperties:false, ou
    additionalProperties:false SOMENTE com excecao nomeada e nao
    vencida em dt-binding-exceptions.txt; aberto/ausente = FAIL;
    excecao obsoleta (binding ja forte ou inexistente) = FAIL;
  - inventario de $ref (nao resolvidos na fase A) e cobertura
    compatibles schema x DTS, publicados p/ nao inflar o verde.
"""
import argparse
import datetime
import pathlib
import re
import sys

import yaml

CORE_SCHEMA = "http://devicetree.org/meta-schemas/core.yaml#"


def load_list(path):
    lines = []
    for raw in pathlib.Path(path).read_text().splitlines():
        line = raw.strip()
        if line and not line.startswith("#"):
            lines.append(line)
    return lines


def load_exceptions(path, today):
    exc = {}
    problems = []
    for line in load_list(path):
        parts = [p.strip() for p in line.split("\t")]
        if len(parts) != 3 or not parts[2].startswith("expira:"):
            problems.append(f"excecao malformada: {line!r}")
            continue
        rel, motivo, expira = parts[0], parts[1], parts[2][7:]
        if not motivo:
            problems.append(f"excecao sem motivo: {rel}")
        try:
            deadline = datetime.date.fromisoformat(expira)
        except ValueError:
            problems.append(f"excecao com data invalida: {rel} {expira}")
            continue
        if deadline < today:
            problems.append(f"excecao VENCIDA {expira}: {rel} ({motivo})")
        if rel in exc:
            problems.append(f"excecao duplicada: {rel}")
        exc[rel] = motivo
    return exc, problems


def collect_compatibles(node, vals):
    if isinstance(node, dict):
        if "const" in node:
            vals.append(str(node["const"]))
        if "enum" in node:
            vals.extend(str(v) for v in node["enum"])
        for v in node.values():
            collect_compatibles(v, vals)
    elif isinstance(node, list):
        for v in node:
            collect_compatibles(v, vals)


def primary_compatibles(node):
    """Compatible(s) de 1a posicao: const/enum direto, 1o item de
    items, ou o primario de cada ramo oneOf/anyOf/allOf. Fallbacks
    (2a posicao, ex. syscon) ficam fora: repetir fallback e legitimo,
    repetir primario e dois bindings p/ o mesmo no."""
    if not isinstance(node, dict):
        return []
    if "const" in node:
        return [str(node["const"])]
    if "enum" in node:
        return [str(v) for v in node["enum"]]
    vals = []
    for key in ("oneOf", "anyOf", "allOf"):
        for branch in node.get(key) or []:
            vals.extend(primary_compatibles(branch))
    if vals:
        return vals
    items = node.get("items")
    if isinstance(items, list) and items:
        return primary_compatibles(items[0])
    if isinstance(items, dict):
        return primary_compatibles(items)
    return []


def collect_refs(node, refs):
    if isinstance(node, dict):
        for k, v in node.items():
            if k == "$ref":
                refs.append(str(v))
            collect_refs(v, refs)
    elif isinstance(node, list):
        for v in node:
            collect_refs(v, refs)


def check_binding(rel, data, exceptions):
    issues = []
    if not isinstance(data, dict):
        return ["nao-dict"], [], [], []
    if not str(data.get("$id", "")).rstrip("#").endswith(rel):
        issues.append(f"$id != caminho ({data.get('$id')!r})")
    if data.get("$schema") != CORE_SCHEMA:
        issues.append(f"$schema={data.get('$schema')!r}")
    if not data.get("maintainers"):
        issues.append("sem maintainers")
    if not data.get("title"):
        issues.append("sem title")
    if not data.get("required"):
        issues.append("sem required")
    elif "compatible" not in data["required"]:
        # required so com reg etc. deixa no sem compatible passar no
        # schema: o binding nao reivindica no nenhum (fail-open).
        issues.append("required sem compatible")
    comp = (data.get("properties") or {}).get("compatible") or {}
    vals = []
    collect_compatibles(comp, vals)
    if not vals:
        issues.append("compatible sem const/enum")
    ex = data.get("examples")
    if not ex:
        issues.append("sem examples")
    else:
        if isinstance(ex, str):
            txt = ex
        elif isinstance(ex, list):
            txt = "\n".join(item if isinstance(item, str)
                              else yaml.safe_dump(item) for item in ex)
        else:
            txt = yaml.safe_dump(ex)
        if "compatible" not in txt:
            issues.append("example sem compatible")
        if re.search(r'status\s*=\s*"(?:okay|ok)"', txt) or \
                re.search(r"status:\s*(?:okay|ok)\b", txt):
            issues.append("example com status okay")
    uneval = data.get("unevaluatedProperties")
    addl = data.get("additionalProperties")
    if uneval is False:
        if rel in exceptions:
            issues.append("excecao obsoleta: ja unevaluatedProperties:false")
    elif addl is False and uneval is not True:
        if rel not in exceptions:
            issues.append("additionalProperties:false(fraco) sem excecao nomeada")
    else:
        issues.append(f"fechamento aberto/ausente addl={addl!r} uneval={uneval!r}")
    refs = []
    collect_refs(data, refs)
    return issues, vals, refs, primary_compatibles(comp)


def dts_first_compatibles(dts_dir):
    found = []
    if not dts_dir:
        return found
    # So o DTB alvo (rodin.dts + mt6899*.dtsi): *-shape.dts ficam fora,
    # senao a cobertura credita no que nao entra no mt6899-rodin.dtb.
    files = sorted(pathlib.Path(dts_dir).glob("mt6899*.dtsi"))
    rodin = pathlib.Path(dts_dir) / "mt6899-rodin.dts"
    if rodin.is_file():
        files.append(rodin)
    for f in files:
        for m in re.finditer(r'(?<![-\w])compatible\s*=\s*"([^"]+)"', f.read_text(errors="strict")):
            found.append(m.group(1))
    return found


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--bindings-dir", required=True)
    ap.add_argument("--expected", required=True)
    ap.add_argument("--exceptions", required=True)
    ap.add_argument("--dts-dir")
    ap.add_argument("--coverage-out")
    ap.add_argument("--today", help="YYYY-MM-DD (teste); padrao: hoje UTC")
    args = ap.parse_args(argv)
    today = (datetime.date.fromisoformat(args.today) if args.today
             else datetime.datetime.now(datetime.timezone.utc).date())

    root = pathlib.Path(args.bindings_dir)
    if not root.is_dir():
        print(f"FAIL bindings-dir ausente: {root}", file=sys.stderr)
        return 1
    expected = load_list(args.expected)
    if not expected or len(expected) != len(set(expected)):
        print("FAIL expected vazio/duplicado", file=sys.stderr)
        return 1
    exceptions, problems = load_exceptions(args.exceptions, today)
    actual = sorted(str(p.relative_to(root)) for p in root.rglob("*.yaml"))
    for rel in sorted(set(expected) - set(actual)):
        problems.append(f"binding esperado ausente: {rel}")
    for rel in sorted(set(actual) - set(expected)):
        problems.append(f"binding novo fora da lista esperada: {rel}")
    for rel in sorted(set(exceptions) - set(actual)):
        problems.append(f"excecao p/ binding inexistente: {rel}")

    schema_compats = {}
    primary_owner = {}
    all_refs = []
    for rel in actual:
        try:
            data = yaml.safe_load((root / rel).read_text())
        except Exception as e:  # parse quebrado = FAIL nomeado
            problems.append(f"{rel}: parse YAML: {e}")
            continue
        issues, vals, refs, primaries = check_binding(rel, data, exceptions)
        for v in vals:
            schema_compats.setdefault(v, rel)
        for v in primaries:
            if v in primary_owner and primary_owner[v] != rel:
                issues.append(
                    f"compatible primario duplicado {v!r} "
                    f"(ja em {primary_owner[v]})")
            else:
                primary_owner[v] = rel
        all_refs.extend(f"{rel} -> {r}" for r in refs)
        status = "OK" if not issues else "ACHADOS: " + "; ".join(issues)
        print(f"{rel} | compat={';'.join(vals) or '-'} | {status}")
        problems.extend(f"{rel}: {i}" for i in issues)

    dts_compats = dts_first_compatibles(args.dts_dir)
    matched = sorted(set(dts_compats) & set(schema_compats))
    unmatched = sorted(set(dts_compats) - set(schema_compats))
    coverage = [
        f"bindings: {len(actual)} (esperados {len(expected)}, "
        f"excecoes fracas nomeadas {len(exceptions)})",
        f"compatibles nos schemas: {len(schema_compats)}",
        f"compatibles 1a posicao no DTS: {len(set(dts_compats))} unicos",
        f"casados schema rodin: {len(matched)}",
        f"sem schema rodin (passam em silencio no dtbs_check futuro): "
        f"{len(unmatched)}",
        "casados: " + (", ".join(matched) or "-"),
        "sem-schema: " + (", ".join(unmatched) or "-"),
        f"$ref nao resolvidos (fase A): {len(all_refs)}",
        *("ref: " + r for r in sorted(all_refs)),
    ]
    print("\n".join(coverage))
    if args.coverage_out:
        out = pathlib.Path(args.coverage_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text("\n".join(coverage) + "\n")

    if problems:
        for p in problems:
            print(f"FAIL {p}", file=sys.stderr)
        print(f"dt-binding fase A: FAIL ({len(problems)} problemas)",
              file=sys.stderr)
        return 1
    print("dt-binding fase A: OK (forma+conjunto+excecoes; "
          "dt_binding_check/dtbs_check upstream = fase B)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
