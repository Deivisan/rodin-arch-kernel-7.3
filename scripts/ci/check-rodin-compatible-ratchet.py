#!/usr/bin/env python3
# Ratchet de cobertura de compatibles (fase B prep) - NAO-FLASHABLE, HW=0.
# Baseline exata dos compatibles em 1a posicao no DTB alvo sem schema
# local (scripts/ci/rodin-compatible-sem-schema.tsv, base 251dd3b+faseB
# 62 bindings (backlog-2309 lane08: +arm/xiaomi,rodin +
# cpuidle/mediatek,mt6899-idle-states; xiaomi,rodin, mediatek,mt6899
# e arm,idle-state sairam da baseline); 90 casados de 118 em 1a posicao).
# Cobertura so sobe: compatible novo sem schema = FAIL; cobrir/remover
# um da baseline sem apagar a linha = FAIL (obsoleta); piso de casados
# no cabecalho tem de igualar o medido (subir cobertura exige subir o
# piso no mesmo commit; baixar piso nao esconde nada, baseline e exata).
# Parser com fronteira de palavra: regulator-compatible NAO e compatible
# (a regex antiga inflava sem-schema de 73 p/ 125 com os VA* do mt6363).
import argparse
import pathlib
import re
import sys

import yaml

CATEGORIAS = {"upstream", "generico", "rodin-novo"}
FECHAMENTOS_FORTES = {"unevaluatedProperties:false",
                      "additionalProperties:false",
                      "additionalProperties:false+unevaluatedProperties:false"}
COMPAT_RE = re.compile(r'(?<![-\w])compatible\s*=\s*"([^"]+)"')
COMPAT_ALL_RE = re.compile(r'(?<![-\w])compatible\s*=\s*([^;]+);')
# L9 G1: o censo de 1a posicao em mt6899*.dtsi+rodin.dts nao via
# (a) fallback em 2a+ posicao (o kernel casa qualquer posicao) nem
# (b) arquivo fora do glob (rodin-*.dtsi, mt6899-*.dts shape/novo).
# Pin exato medido no HEAD 7ad134b: 6 fallbacks genericos no DTB
# alvo + 3 compatibles so nos *-shape.dts. Conjunto exato: novo
# fora dele = FAIL; pin que some = FAIL (atualizar consciente).
PINNED_EXTRA = {
    "arm,mali-valhall-csf", "mediatek,mt6589-wdt", "mediatek,mtu3",
    "mediatek,xsphy", "simple-mfd", "syscon",
    "mediatek,mt6899-disp-mutex", "mediatek,mt6899-disp-ovl",
    "xiaomi,rodin-o10-42-02-0a", "mediatek,mt8196-pcie",
}


def dts_all_positions(root):
    dts = root / "arch/arm64/boot/dts/mediatek"
    files = sorted(dts.glob("*.dts")) + sorted(dts.glob("*.dtsi"))
    if not files:
        raise SystemExit(f"FAIL ratchet: nenhum DTS/DTSI em {dts}")
    found = set()
    for f in files:
        code = re.sub(r"/\*.*?\*/", "",
                      f.read_text(errors="strict"), flags=re.S)
        for m in COMPAT_ALL_RE.finditer(code):
            found.update(re.findall(r'"([^"]+)"', m.group(1)))
    return found


def dts_first(root):
    dts = root / "arch/arm64/boot/dts/mediatek"
    files = sorted(dts.glob("mt6899*.dtsi")) + [dts / "mt6899-rodin.dts"]
    found = []
    for f in files:
        if not f.is_file():
            raise SystemExit(f"FAIL ratchet: ausente {f}")
        found += COMPAT_RE.findall(f.read_text(errors="strict"))
    return set(found)


def collect(node, vals):
    # Qualquer chave compatible aninhada (filhos: mt6375-chg, gpio...).
    if isinstance(node, dict):
        if "compatible" in node:
            sub = []
            _const_enum(node["compatible"], sub)
            vals += sub
        for v in node.values():
            collect(v, vals)
    elif isinstance(node, list):
        for v in node:
            collect(v, vals)


def _const_enum(node, vals):
    if isinstance(node, dict):
        if isinstance(node.get("const"), str):
            vals.append(node["const"])
        vals += [v for v in node.get("enum", []) if isinstance(v, str)]
        for v in node.values():
            _const_enum(v, vals)
    elif isinstance(node, list):
        for v in node:
            _const_enum(v, vals)


def schema_compats(root):
    bind = root / "Documentation/devicetree/bindings"
    vals = set()
    for f in sorted(bind.rglob("*.yaml")):
        data = yaml.safe_load(f.read_text())
        if isinstance(data, dict):
            got = []
            collect({k: v for k, v in data.items() if k != "examples"}, got)
            vals.update(got)
    return vals


def load_baseline(path):
    piso, rows, problems = None, {}, []
    for raw in pathlib.Path(path).read_text().splitlines():
        line = raw.strip()
        if line.startswith("# cobertura-minima-casados:"):
            piso = int(line.split(":", 1)[1])
        elif line and not line.startswith("#"):
            parts = line.split("\t")
            if len(parts) != 3 or parts[1] not in CATEGORIAS:
                problems.append(f"baseline malformada: {raw!r}")
            elif parts[0] in rows:
                problems.append(f"baseline duplicada: {parts[0]}")
            else:
                rows[parts[0]] = (parts[1], parts[2])
    if piso is None:
        problems.append("baseline sem piso cobertura-minima-casados")
    return piso, rows, problems


def load_upstream(path):
    # Fechamento via schema da arvore upstream pinada (fase B).
    # Fail-closed: TSV ausente/malformado/fraco nao fecha nada.
    rows, problems = {}, []
    if not pathlib.Path(path).is_file():
        return rows, [f"upstream-schema ausente: {path} "
                      "(fechamento upstream nao some em silencio)"]
    for raw in pathlib.Path(path).read_text().splitlines():
        line = raw.strip()
        if line and not line.startswith("#"):
            parts = line.split("\t")
            if len(parts) != 3 or parts[2] not in FECHAMENTOS_FORTES \
                    or not parts[1].endswith(".yaml") \
                    or parts[1].startswith(("/", ".")):
                problems.append(f"upstream malformado/fraco: {raw!r}")
            elif parts[0] in rows:
                problems.append(f"upstream duplicado: {parts[0]}")
            else:
                rows[parts[0]] = (parts[1], parts[2])
    return rows, problems


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--baseline",
                    default="scripts/ci/rodin-compatible-sem-schema.tsv")
    ap.add_argument("--upstream",
                    default="scripts/ci/rodin-compatible-upstream-schema.tsv")
    args = ap.parse_args(argv)
    root = pathlib.Path(args.root)
    base = pathlib.Path(args.baseline)
    if not base.is_absolute():
        base = root / base
    up = pathlib.Path(args.upstream)
    if not up.is_absolute():
        up = root / up
    piso, rows, problems = load_baseline(base)
    upstream, up_problems = load_upstream(up)
    problems += up_problems
    first, covered_local = dts_first(root), schema_compats(root)
    extra = dts_all_positions(root) - first
    for c in sorted(extra - PINNED_EXTRA):
        problems.append(
            f"compatible fora do censo 1a-posicao (fallback 2a+ ou "
            f"arquivo fora do glob) sem pin: {c} (schema, baseline "
            f"ou pin L9 consciente)")
    # Sem FAIL de pin obsoleto: fixtures sinteticas dos testes do
    # ratchet nao tem os 9; pin e allowlist exata, nao censo.
    for c in sorted(set(upstream) & covered_local):
        problems.append(f"upstream duplicado local (colide no overlay): {c}")
    for c in sorted(set(upstream) & set(rows)):
        problems.append(f"upstream tambem na baseline sem-schema "
                        f"(apagar a linha): {c}")
    for c in sorted(set(upstream) - first):
        problems.append(f"upstream obsoleto (fora do DT, apagar linha): {c}")
    covered = covered_local | set(upstream)
    sem, casados = first - covered, first & covered
    for c in sorted(sem - set(rows)):
        problems.append(f"novo compatible sem schema fora da baseline: {c} "
                        "(escrever schema ou declarar na baseline c/ categoria)")
    for c in sorted(set(rows) - sem):
        problems.append(f"baseline obsoleta (coberto/removido, apagar linha): {c}")
    if piso is not None and len(casados) != piso:
        problems.append(f"piso casados {piso} != medido {len(casados)} "
                        "(cobertura subiu: subir piso; caiu: regressao)")
    print(f"ratchet compatibles: 1a-posicao={len(first)} casados={len(casados)} "
          f"sem-schema={len(sem)} baseline={len(rows)} "
          f"upstream={len(upstream)}")
    if problems:
        for p in problems:
            print(f"FAIL {p}", file=sys.stderr)
        return 1
    print("ratchet compatibles OK (cobertura nao caiu, baseline exata)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
