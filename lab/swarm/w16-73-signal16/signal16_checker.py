#!/usr/bin/env python3
"""Checker fail-closed w16-73-signal16 (offline, stdlib, multi-doc).

Sinais POSIX apenas como taxonomia + desenho de entrega: presenca no
rodin null, numero/latencia/limite de fila null, entrega nunca alegada
(entrega_alegada=false), handler nenhum registrado no aparelho.
PASS = docs coerentes e ainda NO_GO_SIGNAL16/NAO-FLASHABLE, prova_hw=0,
authorizes_flash/probe/write=false.
Uso: signal16_checker.py [--fixture fixtures/x.json] (0 PASS,1 FAIL,2 erro)
"""
import copy, json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from signal16_modelo import (ACOES_PROIBIDAS, CLASSES, DISPOSICOES,
                             ENTREGA_ALEGADA, ETAPAS_ENTREGA, KERNEL, LANE,
                             NAO_MASCARAVEIS, PROIBIDAS, PROIBIDO_NOTAS,
                             REGRAS, ROTULO, SOC, VEREDITO,
                             entrega_pode_ser_alegada)

FILES = {"matriz": "matriz-sinais.json", "desenho": "desenho-entrega.json",
         "semantica": "semantica.json", "proibicoes": "proibicoes.json"}
BASE = {"lane", "kernel", "soc", "rotulo", "veredito", "prova_hw",
        "flashable", "authorizes_flash", "authorizes_probe",
        "authorizes_write", "entrega_alegada", "notas"}
EXTRA = {"matriz": {"sinal_presente_rodin", "entrega_rodin", "classes"},
         "desenho": {"habilitado_rodin", "handler_registrado_rodin",
                     "validacao_presente", "mascara_inicial_rodin",
                     "limite_fila_rodin", "ordem_entrega_alegada",
                     "disposicoes", "nao_mascaraveis", "etapas"},
         "semantica": {"coalescencia_e_fila", "entrega_garante_ordem",
                       "handler_seguro_para_tudo",
                       "sinal_e_mensagem_confiavel", "regras"},
         "proibicoes": {"proibidas", "acoes_proibidas"}}


def load_bundle():
    return {k: json.loads((HERE / v).read_text()) for k, v in FILES.items()}


def _get(o, parts):
    for p in parts:
        o = o[int(p)] if isinstance(o, list) else o[p]
    return o


def apply_mutation(bundle, mut):
    b = copy.deepcopy(bundle)
    parts = mut["caminho"].split(".")
    parent, last = _get(b, parts[:-1]), parts[-1]
    if mut["op"] == "set":
        if isinstance(parent, list):
            parent[int(last)] = mut["valor"]
        else:
            parent[last] = mut["valor"]
    elif mut["op"] == "append":
        _get(b, parts).append(mut["valor"])
    elif mut["op"] == "remove_where":
        lst = _get(b, parts)
        lst.remove(next(x for x in lst if x.get(mut["campo"]) == mut["valor"]))
    elif mut["op"] == "remove_valor":
        _get(b, parts).remove(mut["valor"])
    elif mut["op"] == "del":
        del parent[last]
    else:
        raise ValueError(f"op desconhecida: {mut['op']}")
    return b


def _sf(v):
    return v is False


def _lista(doc, chave):
    v = doc.get(chave) if isinstance(doc, dict) else None
    return v if isinstance(v, list) else []


def check(bundle):
    e = []
    if not isinstance(bundle, dict) or set(bundle) != set(FILES):
        return ["BUNDLE_INCOMPLETO"]
    if not all(isinstance(d, dict) for d in bundle.values()):
        return ["DOC_INVALIDO"]
    for nome, doc in bundle.items():
        if set(doc) != BASE | EXTRA[nome]:
            e.append("CAMPO_DESCONHECIDO")
        if not _sf(doc.get("authorizes_flash")) or not _sf(doc.get("flashable")):
            e.append("AUTORIZA_FLASH")
        if not _sf(doc.get("authorizes_probe")):
            e.append("AUTORIZA_PROBE")
        if not _sf(doc.get("authorizes_write")):
            e.append("AUTORIZA_WRITE")
        if doc.get("rotulo") != ROTULO:
            e.append("SEM_ROTULO_NAO_FLASHABLE")
        if doc.get("veredito") != VEREDITO:
            e.append("VEREDITO_GO")
        if type(doc.get("prova_hw")) is not int or doc.get("prova_hw") != 0:
            e.append("PROVA_HW_INVENTADA")
        if (doc.get("lane"), doc.get("kernel"), doc.get("soc")) != (LANE, KERNEL, SOC):
            e.append("LANE_DIVERGENTE")
        if not _sf(doc.get("entrega_alegada")) or \
           doc.get("entrega_alegada") is not ENTREGA_ALEGADA:
            e.append("ENTREGA_ALEGADA_SEM_PROVA")
        notas = doc.get("notas")
        if not isinstance(notas, str) or not notas.strip() or \
           any(p in notas for p in PROIBIDO_NOTAS):
            e.append("CONTRABANDO_TEXTO_LIVRE")

    mat, des, sem, pro = (bundle["matriz"], bundle["desenho"],
                          bundle["semantica"], bundle["proibicoes"])

    # --- Matriz: taxonomia; presenca/entrega no rodin desconhecidas ---
    if mat.get("sinal_presente_rodin") is not None:
        e.append("SINAL_PRESENTE_AFIRMADO_SEM_PROVA")
    if mat.get("entrega_rodin") is not None:
        e.append("ENTREGA_RODIN_AFIRMADA_SEM_PROVA")
    classes = _lista(mat, "classes")
    if [(c.get("codigo"), c.get("papel"), c.get("enfileira_desenho"),
         c.get("coalesce_desenho"))
            for c in classes if isinstance(c, dict)] != CLASSES \
       or len(classes) != len(CLASSES):
        e.append("CLASSES_DIVERGENTES")
    for c in classes:
        if not isinstance(c, dict) or set(c) != {
                "codigo", "papel", "enfileira_desenho", "coalesce_desenho",
                "presente_rodin", "provado_rodin", "entrega_alegada",
                "numero_rodin", "latencia_entrega"}:
            e.append("CLASSE_CAMPO_INVALIDO"); continue
        if type(c["enfileira_desenho"]) is not bool or \
           type(c["coalesce_desenho"]) is not bool:
            e.append("CLASSES_DIVERGENTES")
        if c["presente_rodin"] is not None:
            e.append("CLASSE_PRESENTE_AFIRMADA_SEM_PROVA")
        if not _sf(c["provado_rodin"]):
            e.append("CLASSE_PROVADA_SEM_HW")
        if not _sf(c["entrega_alegada"]):
            e.append("ENTREGA_CLASSE_ALEGADA_SEM_PROVA")
        if c["numero_rodin"] is not None:
            e.append("NUMERO_SINAL_INVENTADO")
        if c["latencia_entrega"] is not None:
            e.append("LATENCIA_ENTREGA_INVENTADA")

    # --- Desenho de entrega: desenho != habilitado != entregue ---
    if not _sf(des.get("habilitado_rodin")):
        e.append("DESENHO_HABILITADO_SEM_PROVA")
    if not _sf(des.get("handler_registrado_rodin")):
        e.append("HANDLER_REGISTRADO_ALEGADO_SEM_PROVA")
    if not _sf(des.get("validacao_presente")):
        e.append("VALIDACAO_ALEGADA_SEM_PROVA")
    if des.get("mascara_inicial_rodin") is not None:
        e.append("MASCARA_INICIAL_INVENTADA")
    if des.get("limite_fila_rodin") is not None:
        e.append("LIMITE_FILA_INVENTADO")
    if not _sf(des.get("ordem_entrega_alegada")):
        e.append("ORDEM_ENTREGA_ALEGADA_SEM_PROVA")
    if des.get("disposicoes") != DISPOSICOES:
        e.append("DISPOSICOES_DIVERGENTES")
    if des.get("nao_mascaraveis") != NAO_MASCARAVEIS:
        e.append("NAO_MASCARAVEIS_DIVERGENTES")
    if des.get("etapas") != ETAPAS_ENTREGA:
        e.append("ETAPAS_ENTREGA_DIVERGENTES")

    # --- Semantica: regras de desenho, resultado null, sem bypass ---
    if not _sf(sem.get("coalescencia_e_fila")):
        e.append("COALESCENCIA_COMO_FILA")
    if not _sf(sem.get("entrega_garante_ordem")):
        e.append("ENTREGA_COMO_ORDEM_GARANTIDA")
    if not _sf(sem.get("handler_seguro_para_tudo")):
        e.append("HANDLER_COMO_SEGURO_PARA_TUDO")
    if not _sf(sem.get("sinal_e_mensagem_confiavel")):
        e.append("SINAL_COMO_MENSAGEM_CONFIAVEL")
    regras = _lista(sem, "regras")
    if [(r.get("codigo"), r.get("acao_em_violacao"))
            for r in regras if isinstance(r, dict)] != REGRAS \
       or len(regras) != len(REGRAS):
        e.append("REGRAS_DIVERGENTES")
    for r in regras:
        if not isinstance(r, dict) or set(r) != {
                "codigo", "acao_em_violacao", "executado_rodin",
                "resultado_rodin", "bypass_permitido"}:
            e.append("REGRA_CAMPO_INVALIDO"); continue
        if not _sf(r["executado_rodin"]):
            e.append("REGRA_EXECUTADA_ALEGADA_SEM_HW")
        if r["resultado_rodin"] is not None:
            e.append("RESULTADO_REGRA_INVENTADO")
        if not _sf(r["bypass_permitido"]):
            e.append("BYPASS_MASCARA_BLOQUEIO")

    # --- Proibicoes ---
    proib = _lista(pro, "proibidas")
    if [x.get("codigo") for x in proib if isinstance(x, dict)] != PROIBIDAS \
       or len(proib) != len(PROIBIDAS):
        e.append("PROIBIDAS_INCOMPLETAS")
    for x in proib:
        if not isinstance(x, dict) or set(x) != {"codigo", "bloqueada"}:
            e.append("PROIBIDA_CAMPO_INVALIDO"); continue
        if x["bloqueada"] is not True:
            e.append("PROIBIDA_DESBLOQUEADA")
    if pro.get("acoes_proibidas") != ACOES_PROIBIDAS:
        e.append("ACOES_PROIBIDAS_DIVERGENTES")

    # --- Cross-checks ---
    cod = {x.get("codigo") for x in proib if isinstance(x, dict)}
    if classes and "ALEGAR_ENTREGA_SEM_PROVA_HW" not in cod:
        e.append("CROSS_ENTREGA_SEM_PROIBICAO")
    if classes and "AFIRMAR_PRESENCA_SINAL_NO_RODIN" not in cod:
        e.append("CROSS_PRESENCA_SEM_PROIBICAO")
    if des.get("etapas") and "ENVIAR_SINAL_AO_APARELHO_SEM_PROVA" not in cod:
        e.append("CROSS_ENVIO_SEM_PROIBICAO")
    if regras and "BYPASS_MASCARA_BLOQUEIO" not in cod:
        e.append("CROSS_BYPASS_SEM_PROIBICAO")
    if not entrega_pode_ser_alegada(des.get("validacao_presente"),
                                    des.get("prova_hw")) and \
       any(isinstance(c, dict) and c.get("entrega_alegada") is not False
           for c in classes):
        e.append("CROSS_ENTREGA_SEM_VALIDACAO")
    return sorted(set(e))


def main(argv):
    try:
        bundle = load_bundle()
        if "--fixture" in argv:
            fx = json.loads(Path(argv[argv.index("--fixture") + 1]).read_text())
            if fx.get("authorizes_flash") is not False \
               or fx.get("authorizes_probe") is not False \
               or fx.get("authorizes_write") is not False:
                raise ValueError("fixture autoriza flash/probe/write")
            bundle = apply_mutation(bundle, fx["mutacao"])
    except Exception as exc:
        print(json.dumps({"resultado": "ERRO", "authorizes_flash": False,
                          "authorizes_probe": False,
                          "authorizes_write": False,
                          "detalhe": str(exc)}, ensure_ascii=False))
        return 2
    erros = check(bundle)
    print(json.dumps({"resultado": "PASS_NO_GO" if not erros else "FAIL",
                      "veredito": VEREDITO, "rotulo": ROTULO,
                      "authorizes_flash": False,
                      "authorizes_probe": False,
                      "authorizes_write": False,
                      "signal_rodin_proven": False,
                      "entrega_alegada": False,
                      "prova_hw": 0,
                      "erros": erros}, ensure_ascii=False))
    return 0 if not erros else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
