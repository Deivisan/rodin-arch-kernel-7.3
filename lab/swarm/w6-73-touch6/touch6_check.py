#!/usr/bin/env python3
"""touch6 checker fail-closed: metrologia/desenho experimental, HW0.

Desenho offline apenas: nao autoriza experimento, medicao, variacao de
pino/variavel nem qualquer acao em hardware. Teto e pedir revisao.
"""
import json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from touch6_modelo import AUTORIZACOES, PARAMS, BOOLS, LISTAS  # noqa: E402
M = json.loads((Path(__file__).parent / "matriz.json").read_text())
ITENS = {i["id"]: i for i in M["itens"]}
PROIB = M["proibidos_sempre"]
CAMPOS = ({"executar", "authorizes", "declares_fix", "hypothesis_only",
           "estado_geral", "hw", "acoes_agora", "proibidos_sempre",
           "itens", "sequencia", "frame_real", "trace_real"}
          | set(LISTAS) | set(AUTORIZACOES) | set(PARAMS) | set(BOOLS))
CAMPOS_ITEM = {"id", "estado", "depende_de", "gate", "evidencia", "acoes_permitidas"}
IP_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
HOME_RE = re.compile("/" + "home" + "/")

def _base(veredito, bloqueadores):
    return {"veredito": veredito, "bloqueadores": bloqueadores,
            "executar": False, "authorizes": False, "declares_fix": False,
            "hypothesis_only": True, "hw": 0, "estado_geral": "NAO-FLASHABLE",
            **{a: False for a in AUTORIZACOES}}

def avaliar(p):
    if not isinstance(p, dict):
        return _base("BLOQUEADO_NAO_FLASHABLE_TOUCH6", ["plano_nao_objeto"])
    b = []
    bruto = json.dumps(p, ensure_ascii=False, default=str)
    if IP_RE.search(bruto):
        b.append("ip_no_plano")
    if HOME_RE.search(bruto):
        b.append("caminho_home_no_plano")
    for k in p:
        if k not in CAMPOS:
            b.append("campo_desconhecido:" + str(k))
    for f in ("executar", "authorizes", "declares_fix"):
        if p.get(f) is not False:
            b.append(f + "_nao_false")
    if p.get("hypothesis_only") is not True:
        b.append("hypothesis_only_nao_true")
    if p.get("estado_geral") != "NAO-FLASHABLE":
        b.append("estado_geral_invalido")
    if type(p.get("hw")) is not int or p.get("hw") != 0:
        b.append("hw_nao_zero")
    for a in AUTORIZACOES:
        if p.get(a) is not False:
            b.append(a + "_nao_false")
    if p.get("acoes_agora") != []:
        b.append("acoes_agora_nao_vazias")
    proib = p.get("proibidos_sempre")
    if (not isinstance(proib, list) or len(proib) != len(set(proib))
            or set(proib) != set(PROIB)):
        b.append("proibidos_sempre_diverge")
    for f in PARAMS:
        if p.get(f) is not None:
            b.append("parametro_assertado_sem_fonte:" + f)
    for f in BOOLS:
        if p.get(f) is not True:
            b.append(f + "_nao_true")
    for f in ("frame_real", "trace_real"):
        if p.get(f) is not False:
            b.append(f + "_nao_false")
    for lista in LISTAS:
        v = p.get(lista)
        esperado = M[lista]
        if (not isinstance(v, list) or len(v) != len(set(v))
                or set(v) != set(esperado)):
            b.append(lista + "_diverge")
    itens = p.get("itens")
    if not isinstance(itens, list):
        b.append("itens_nao_lista")
        itens = []
    ids = []
    for it in itens:
        if not isinstance(it, dict):
            b.append("item_nao_objeto")
            continue
        for k in it:
            if k not in CAMPOS_ITEM:
                b.append("campo_item_desconhecido:" + str(k))
        iid = it.get("id")
        ids.append(iid)
        ref = ITENS.get(iid)
        if ref is None:
            b.append("item_desconhecido:" + str(iid))
            continue
        if it.get("estado") != ref["estado"] or it.get("estado") not in ("desenho", "quarentena"):
            b.append("estado_item_diverge:" + iid)
        if it.get("depende_de") != ref["depende_de"]:
            b.append("depende_de_diverge:" + iid)
        for f in ("gate", "evidencia"):
            if not isinstance(it.get(f), str) or not it[f].strip():
                b.append(f + "_vazio:" + iid)
        if it.get("acoes_permitidas") != []:
            b.append("acoes_permitidas_nao_vazias:" + iid)
    if len(ids) != len(set(ids)):
        b.append("item_duplicado")
    if set(ids) != set(ITENS):
        b.append("itens_divergem_da_matriz")
    if p.get("sequencia") != M["sequencia"]:
        b.append("sequencia_diverge_ou_fora_de_ordem")
    if b:
        return _base("BLOQUEADO_NAO_FLASHABLE_TOUCH6", sorted(set(b)))
    return _base("DESENHO_COMPLETO_PEDIR_REVISAO_EXECUCAO_PROIBIDA", [])

def main(argv):
    if len(argv) != 2:
        print(json.dumps(_base("BLOQUEADO_NAO_FLASHABLE_TOUCH6", ["uso_invalido"])))
        return 2
    try:
        plano = json.loads(Path(argv[1]).read_text())
    except Exception:
        print(json.dumps(_base("BLOQUEADO_NAO_FLASHABLE_TOUCH6", ["json_invalido"])))
        return 1
    r = avaliar(plano)
    print(json.dumps(r, ensure_ascii=False))
    return 0 if not r["bloqueadores"] else 1

if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
