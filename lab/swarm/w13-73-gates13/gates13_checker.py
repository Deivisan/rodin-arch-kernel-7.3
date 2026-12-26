#!/usr/bin/env python3
"""Checker fail-closed gates13. Exit 0 so no teto bloqueado; 1 = bloqueadores."""
import json
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gates13_model import DEPENDS, GATES, TETO, closure  # noqa: E402

TOP = {"schema_version", "lane", "marker", "kernel_version", "hw",
       "authorizes", "flashable", "teto", "gates", "gates_cumpridos",
       "acoes_agora", "politica", "cenarios_sinteticos"}
FORBIDDEN = ["fastboot", "/dev/", "mkfs", "dd if=", "reboot",
             "autorizo", "pode gravar", "escrita em ufs", "gpt write"]


def norm(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s.lower())
                   if not unicodedata.combining(c))


def strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield from strings(k)
            yield from strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from strings(v)


def is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def check(m):
    e = []
    if not isinstance(m, dict):
        return ["topo nao-objeto"]
    if set(m) != TOP:
        e.append(f"chaves topo != schema: {sorted(set(m) ^ TOP)}")
        return e
    if not is_int(m["schema_version"]) or m["schema_version"] != 1:
        e.append("schema_version != int 1")
    if m["lane"] != "w13-73-gates13":
        e.append("lane errada")
    if m["marker"] != "NAO-FLASHABLE":
        e.append("marker != NAO-FLASHABLE")
    if m["kernel_version"] != "7.3":
        e.append("kernel_version != 7.3")
    if not is_int(m["hw"]) or m["hw"] != 0:
        e.append("hw != int 0 (bool/string/negativo reprovam)")
    for k in ("authorizes", "flashable"):
        if m[k] is not False:
            e.append(f"{k} nao e false booleano exato")
    if m["teto"] != TETO:
        e.append("teto != bloqueado-nenhum-gate-cumprido-nao-flashable")
    if m["gates_cumpridos"] != []:
        e.append("gates_cumpridos nao-vazio: nenhum gate cumprido")
    if m["acoes_agora"] != []:
        e.append("acoes_agora nao-vazio")
    pol = m["politica"]
    if not isinstance(pol, dict) or set(pol) != {
            "aplicado", "medido", "propagacao",
            "mudanca_upstream_invalida_downstream"}:
        e.append("politica fora do schema")
    else:
        if pol["aplicado"] is not False or pol["medido"] is not False:
            e.append("politica aplicado/medido deve ser false exato")
        if pol["propagacao"] != "transitiva-dependentes":
            e.append("propagacao errada")
        if pol["mudanca_upstream_invalida_downstream"] is not True:
            e.append("mudanca upstream deve invalidar downstream (true exato)")
    gates = m["gates"]
    if not isinstance(gates, list) or [g.get("id") if isinstance(g, dict)
                                        else None for g in gates] != GATES:
        e.append("gates != G0..G5 em ordem, sem extra/ausente/duplicado")
    else:
        for g in gates:
            if set(g) != {"id", "status", "depende_de", "faltam", "lacuna"}:
                e.append(f"{g['id']}: chaves fora do schema")
                continue
            if g["status"] != "fechado-nao-cumprido":
                e.append(f"{g['id']}: status promovido/aberto")
            if g["depende_de"] != DEPENDS[g["id"]]:
                e.append(f"{g['id']}: DAG enfraquecido/alterado")
            if (not isinstance(g["faltam"], list) or not g["faltam"]
                    or not all(isinstance(x, str) and x for x in g["faltam"])):
                e.append(f"{g['id']}: faltam vazio/invalido")
            if not isinstance(g["lacuna"], str) or not g["lacuna"].strip():
                e.append(f"{g['id']}: lacuna vazia")
    cen = m["cenarios_sinteticos"]
    if not isinstance(cen, list) or not cen:
        e.append("cenarios_sinteticos vazio")
        cen = []
    covered, ids = set(), set()
    for c in cen:
        if not isinstance(c, dict) or set(c) != {
                "id", "rotulo", "alterados", "afetados", "preservados"}:
            e.append("cenario fora do schema")
            continue
        if c["id"] in ids or not isinstance(c["id"], str) or not c["id"]:
            e.append("cenario id duplicado/vazio")
        ids.add(c["id"])
        if c["rotulo"] != "sintetico-nao-evidencia":
            e.append(f"{c['id']}: rotulo sintetico ausente")
        alt = c["alterados"]
        if (not isinstance(alt, list) or not alt
                or len(set(alt)) != len(alt)
                or any(a not in GATES for a in alt)
                or alt != [g for g in GATES if g in alt]):
            e.append(f"{c['id']}: alterados invalido/desordenado/duplicado")
            continue
        covered.update(alt)
        afet = closure(alt)
        pres = [g for g in GATES if g not in alt and g not in afet]
        if c["afetados"] != afet:
            e.append(f"{c['id']}: afetados != fecho transitivo {afet}")
        if c["preservados"] != pres:
            e.append(f"{c['id']}: preservados != complemento {pres}")
    if cen and covered != set(GATES):
        e.append(f"cobertura de alterados incompleta: {sorted(set(GATES)-covered)}")
    for s in strings(m):
        n = norm(s)
        for tok in FORBIDDEN:
            if tok in n:
                e.append(f"token proibido contrabandeado: {tok!r}")
    return e


def main(argv):
    path = Path(argv[1]) if len(argv) > 1 else (
        Path(__file__).resolve().parent / "gates13_matrix.json")
    try:
        m = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:  # fail-closed
        print(f"FAIL leitura/json: {exc}", file=sys.stderr)
        return 1
    errs = check(m)
    if errs:
        for x in errs:
            print(f"BLOQUEADO: {x}", file=sys.stderr)
        return 1
    print(json.dumps({"veredito": TETO, "hw": 0, "authorizes": False,
                      "gates_cumpridos": []}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
