#!/usr/bin/env python3
"""Checker fail-closed netfilter14. Exit 0 so no teto de desenho.

Reprova: vazio, string "false"/"true", bool no lugar de int, negativo,
authorizes/flashable != false estrito, hw != 0, presenca nao-nula,
regra/tabela alegada ou aplicada, numero de desenho inventado, chave
extra/faltante e token proibido contrabandeado (incl. eixo wireguard).
"""
import json
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from netfilter14_model import (  # noqa: E402
    COMPONENTES, CONTEXTO, DESENHO_NULOS, PRESENCA_NULA,
    PREMISSAS_PRESENCA, TETO, concluir,
)

TOP = {"schema_version", "lane", "marker", "kernel_version", "hw",
       "authorizes", "flashable", "teto", "contexto", "presenca",
       "desenho", "componentes", "acoes_agora", "regras_aplicadas",
       "tabelas_aplicadas", "cenarios_sinteticos"}
FORBIDDEN = ["regra aplicada", "regra ativa", "tabela ativa",
             "cadeia ativa", "nft add", "nft flush", "iptables -a",
             "iptables -i", "iptables -t", "netfilter presente",
             "nftables ativo", "conntrack ativo", "nat ativo",
             "masquerade aplicado", "modulo carregado",
             "trafego filtrado", "wireguard", "wg-quick",
             "fastboot", "mkfs", "dd if=", "reboot",
             "autorizo", "pode gravar", "escrita em ufs", "gpt write"]


def norm(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s.lower())
                   if not unicodedata.combining(c))


def walk(obj):
    yield obj
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from walk(k)
            yield from walk(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from walk(v)


def is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def check(m):
    e = []
    if not isinstance(m, dict) or not m:
        return ["topo vazio/nao-objeto"]
    if set(m) != TOP:
        return [f"chaves topo != schema: {sorted(set(m) ^ TOP)}"]
    for v in walk(m):
        if isinstance(v, str):
            if not v.strip():
                e.append("string vazia")
            if norm(v.strip()) in ("false", "true"):
                e.append(f"string booleana contrabandeada: {v!r}")
            for tok in FORBIDDEN:
                if tok in norm(v):
                    e.append(f"token proibido contrabandeado: {tok!r}")
        elif is_int(v) and v < 0:
            e.append(f"inteiro negativo: {v}")
    if not is_int(m["schema_version"]) or m["schema_version"] != 1:
        e.append("schema_version != int 1")
    if m["lane"] != "w14-73-netfilter14":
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
        e.append("teto promovido/alterado")
    ctx = m["contexto"]
    if not isinstance(ctx, dict) or set(ctx) != set(CONTEXTO):
        e.append("contexto fora do schema")
    else:
        if ctx["soc"] != CONTEXTO["soc"]:
            e.append("contexto.soc alterado")
        for k in ("placar_num", "placar_den"):
            if not is_int(ctx[k]) or ctx[k] != CONTEXTO[k]:
                e.append(f"contexto.{k} != int {CONTEXTO[k]}")
    pres = m["presenca"]
    if not isinstance(pres, dict) or set(pres) != set(PRESENCA_NULA):
        e.append("presenca fora do schema (null explicito obrigatorio)")
    else:
        for k in PRESENCA_NULA:
            if pres[k] is not None:
                e.append(f"presenca.{k} nao-nulo: alegacao sem evidencia")
    des = m["desenho"]
    if not isinstance(des, dict) or set(des) != {
            "modelo", "aplicado", "medido", *DESENHO_NULOS}:
        e.append("desenho fora do schema (null explicito obrigatorio)")
    else:
        if des["modelo"] != "design-only-netfilter":
            e.append("desenho.modelo promovido/alterado")
        for k in ("aplicado", "medido"):
            if des[k] is not False:
                e.append(f"desenho.{k} deve ser false exato")
        for k in DESENHO_NULOS:
            if des[k] is not None:
                e.append(f"desenho.{k} nao-nulo: numero inventado")
    comp = m["componentes"]
    if (not isinstance(comp, list)
            or [c.get("id") if isinstance(c, dict) else None
                for c in comp] != [c["id"] for c in COMPONENTES]):
        e.append("componentes != canonicos em ordem")
    else:
        for c, ref in zip(comp, COMPONENTES):
            if set(c) != {"id", "status", "depende_de", "lacuna", "faltam"}:
                e.append(f"{c['id']}: chaves fora do schema")
                continue
            if c["status"] != ref["status"]:
                e.append(f"{c['id']}: status promovido/alterado")
            if c["depende_de"] != ref["depende_de"]:
                e.append(f"{c['id']}: depende_de enfraquecido/alterado")
            if (not isinstance(c["faltam"], list) or not c["faltam"]
                    or not all(isinstance(x, str) and x.strip()
                               for x in c["faltam"])):
                e.append(f"{c['id']}: faltam vazio/invalido")
            if not isinstance(c["lacuna"], str) or not c["lacuna"].strip():
                e.append(f"{c['id']}: lacuna vazia")
    if m["acoes_agora"] != []:
        e.append("acoes_agora nao-vazio")
    if m["regras_aplicadas"] != []:
        e.append("regras_aplicadas nao-vazio: nenhuma regra nesta lane")
    if m["tabelas_aplicadas"] != []:
        e.append("tabelas_aplicadas nao-vazio: nenhuma tabela nesta lane")
    cen = m["cenarios_sinteticos"]
    if not isinstance(cen, list) or not cen:
        e.append("cenarios_sinteticos vazio")
        cen = []
    seen, ids = set(), set()
    for c in cen:
        if not isinstance(c, dict) or set(c) != {
                "id", "rotulo", "premissa_presenca", "premissa_aplicado",
                "conclusao"}:
            e.append("cenario fora do schema")
            continue
        if c["id"] in ids or not isinstance(c["id"], str) or not c["id"]:
            e.append("cenario id duplicado/vazio")
        ids.add(c["id"])
        if c["rotulo"] != "sintetico-nao-evidencia":
            e.append(f"{c['id']}: rotulo sintetico ausente")
        if c["premissa_presenca"] not in PREMISSAS_PRESENCA:
            e.append(f"{c['id']}: premissa_presenca invalida")
            continue
        seen.add(c["premissa_presenca"])
        if c["premissa_aplicado"] is not False:
            e.append(f"{c['id']}: premissa_aplicado deve ser false exato")
        if c["conclusao"] != concluir(c["premissa_presenca"]):
            e.append(f"{c['id']}: conclusao promovida/errada")
    if cen and seen != set(PREMISSAS_PRESENCA):
        e.append("cobertura de premissas de presenca incompleta")
    return e


def main(argv):
    path = Path(argv[1]) if len(argv) > 1 else (
        Path(__file__).resolve().parent / "netfilter14_matrix.json")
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
                      "netfilter_presente": None, "regras_aplicadas": []},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
