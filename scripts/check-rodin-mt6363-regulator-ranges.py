#!/usr/bin/env python3
# Fail closed: ranges dos rails MT6363 no fragmento DTS.
# Adjacente (dedupe): min<=max ja e coberto por
# check-rodin-mt6363-regulator-binding.py e pelo checker SPMI;
# este gate adiciona o que eles nao provam:
#   1. paridade: min e max sempre juntos (nunca um so);
#   2. step > 0 e alinhamento: min, max e (max-min) multiplos
#      de STEP_UV;
#   3. censo exacto: 36 rails, 35 com faixa, unico sem faixa
#      mt6363_isink_load (vendor sem min/max, nada inventado);
#   4. prop unica: regulator-name/min/max duplicados reprovam
#      (first-match escondia a 2a ocorrencia, mesmo invertida/
#      desalinhada) e comentario // nao conta como prop real;
#   5. nenhuma prop regulator-* fora de rail parseado: o NODE
#      so casa label mt6363_*, entao um rail extra com outro
#      label (faixa ate invertida) era invisivel e o censo de
#      36 seguia PASS -- total de props no texto tem de bater
#      com o total parseado (name=rails, min=max=com faixa).
# STEP_UV=1250 e a granularidade observada dos endpoints vendor
# ja pinados no DTS (ex.: 1193750 = 955*1250; todos os 70
# endpoints sao multiplos de 1250). NAO e step de seletor HW
# provado -- nenhum step de registrador e afirmado; o gate so
# reprova typo/drift que quebre o alinhamento existente.
# NAO-FLASHABLE, HW=0: nada aqui energiza rail nem autoriza
# flip de status/CONFIG.
#
# Usage: check-rodin-mt6363-regulator-ranges.py [fragment.dtsi|-]
# Default: arch/arm64/boot/dts/mediatek/mt6899-mt6363.dtsi
# in-tree, relativo a este script (scripts/). "-" le stdin.
import pathlib
import re
import sys

STEP_UV = 1250
EXPECTED_RAILS = 36
EXPECTED_RANGED = 35
UNRANGED = {"mt6363_isink_load"}

NODE = re.compile(r"(mt6363_\w+):\s*[\w-]+\s*\{(.*?)\};", re.S)


def _props(body, name):
    return [int(v) for v in
            re.findall(name + r"\s*=\s*<(\d+)>", body)]


def _strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def parse_rails(text):
    text = _strip_comments(text)
    rails = []
    for label, body in NODE.findall(text):
        names = re.findall(r'regulator-name\s*=\s*"([^"]+)"', body)
        mins = _props(body, "regulator-min-microvolt")
        maxs = _props(body, "regulator-max-microvolt")
        rails.append({
            "label": label,
            "name": names[0] if names else None,
            "min_uv": mins[0] if mins else None,
            "max_uv": maxs[0] if maxs else None,
            "dup_props": [p for p, vals in (
                ("regulator-name", names),
                ("regulator-min-microvolt", mins),
                ("regulator-max-microvolt", maxs)) if len(vals) > 1],
        })
    return rails


def validate_ranges(rails, step_uv=STEP_UV):
    """Pure: lista de fails (vazia = PASS)."""
    fails = []
    if not isinstance(step_uv, int) or step_uv <= 0:
        return [f"step_uv invalido (tem de ser > 0): {step_uv!r}"]
    seen = set()
    for rail in rails:
        name = rail.get("name") or rail.get("label") or "?"
        if name in seen:
            fails.append(f"{name}: rail duplicado")
        seen.add(name)
        if rail.get("name") != rail.get("label"):
            fails.append(f"{name}: regulator-name != label "
                         f"{rail.get('label')!r}")
        for prop in rail.get("dup_props") or []:
            fails.append(f"{name}: prop duplicada {prop} "
                         "(2a ocorrencia escondida por first-match)")
        lo, hi = rail.get("min_uv"), rail.get("max_uv")
        if (lo is None) != (hi is None):
            fails.append(f"{name}: min/max desemparelhados "
                         f"(min={lo} max={hi})")
            continue
        if lo is None:
            if name not in UNRANGED:
                fails.append(f"{name}: sem faixa fora da excecao "
                             f"vendor {sorted(UNRANGED)}")
            continue
        if name in UNRANGED:
            fails.append(f"{name}: faixa inventada p/ rail vendor "
                         f"sem min/max ({lo}..{hi})")
        if lo <= 0:
            fails.append(f"{name}: min {lo} <= 0")
        if lo > hi:
            fails.append(f"{name}: min {lo} > max {hi}")
        for tag, val in (("min", lo), ("max", hi),
                         ("span", hi - lo)):
            if val % step_uv:
                fails.append(f"{name}: {tag} {val} nao alinhado "
                             f"ao step {step_uv} uV")
    return fails


def check_text(text):
    rails = parse_rails(text)
    fails = validate_ranges(rails)
    ranged = sum(1 for r in rails if r["min_uv"] is not None)
    if len(rails) != EXPECTED_RAILS:
        fails.append(f"censo: {len(rails)} rails != "
                     f"{EXPECTED_RAILS} esperados")
    if ranged != EXPECTED_RANGED:
        fails.append(f"censo: {ranged} rails com faixa != "
                     f"{EXPECTED_RANGED} esperados")
    stripped = _strip_comments(text)
    for prop, parsed in (("regulator-name", len(rails)),
                         ("regulator-min-microvolt", ranged),
                         ("regulator-max-microvolt", ranged)):
        total = len(re.findall(prop + r"\s*=", stripped))
        if total != parsed:
            fails.append(f"{prop}: {total} ocorrencias no texto "
                         f"!= {parsed} parseadas (prop fora de "
                         "rail mt6363_* ou duplicada escondida)")
    return rails, fails


def main(argv):
    if len(argv) > 2:
        print("usage: check-rodin-mt6363-regulator-ranges.py "
              "[fragment.dtsi|-]", file=sys.stderr)
        return 2
    if len(argv) == 2 and argv[1] == "-":
        text = sys.stdin.read()
    else:
        path = (pathlib.Path(argv[1]) if len(argv) == 2 else
                pathlib.Path(__file__).resolve().parent.parent /
                "arch/arm64/boot/dts/mediatek/mt6899-mt6363.dtsi")
        if not path.is_file():
            print(f"FAIL: fragmento ausente: {path}")
            return 1
        text = path.read_text()
    rails, fails = check_text(text)
    if fails:
        for fail in fails:
            print(f"FAIL: {fail}")
        return 1
    print(f"PASS: mt6363 regulator ranges: {len(rails)} rails, "
          f"{EXPECTED_RANGED} com faixa min<=max alinhada ao "
          f"step {STEP_UV} uV, isink_load sem faixa vendor")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
