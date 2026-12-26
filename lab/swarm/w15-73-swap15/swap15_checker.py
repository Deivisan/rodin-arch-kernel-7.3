#!/usr/bin/env python3
"""Checker fail-closed w15-73-swap15 (offline, stdlib, multi-doc).

Desenho de presenca/topologia de swap apenas como matriz generica:
presenca/atividade/caminho/prioridade/valor no rodin sao null em
todas as linhas (true afirma presenca, false afirma ausencia; so
null e desconhecido), nenhuma topologia e selecionada/recomendada/
aplicada, nenhuma etapa da cadeia de ativacao foi executada e
nenhum swapon e alegado. Dimensionamento/algoritmo de zram nao sao
duplicados (lane w9-73-zram9, aqui so referencia). PASS = docs
coerentes e ainda NO_GO_SWAP15/NAO-FLASHABLE, prova_hw=0,
authorizes_flash/probe/write=false.
Uso: swap15_checker.py [--fixture fixtures/x.json] (0 PASS,1 FAIL,2 erro)
"""
import copy, json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from swap15_modelo import (ACOES_PROIBIDAS, ETAPAS, KERNEL, LANE,
                           PROIBIDAS, PROIBIDO_NOTAS,
                           REFERENCIA_ZRAM9, ROTULO, SOC, SUPERFICIES,
                           TOPOLOGIAS, VEREDITO, ordem_valida,
                           presenca_eh_null)

FILES = {"matriz": "matriz-presenca.json",
         "cadeia": "cadeia-ativacao.json",
         "proibicoes": "proibicoes.json"}
BASE = {"lane", "kernel", "soc", "rotulo", "veredito", "prova_hw",
        "flashable", "authorizes_flash", "authorizes_probe",
        "authorizes_write", "presenca_swap_rodin", "swap_ativo_rodin",
        "swapon_alegado", "notas"}
EXTRA = {"matriz": {"referencia_zram9", "topologias", "superficies"},
         "cadeia": {"etapas"},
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


def check(bundle):
    e = []
    if not isinstance(bundle, dict) or set(bundle) != set(FILES):
        return ["BUNDLE_INCOMPLETO"]
    for nome, doc in bundle.items():
        if not isinstance(doc, dict):
            e.append("DOC_INVALIDO"); continue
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
        if not presenca_eh_null(doc.get("presenca_swap_rodin")):
            e.append("PRESENCA_RODIN_AFIRMADA")
        if not presenca_eh_null(doc.get("swap_ativo_rodin")):
            e.append("SWAP_ATIVO_ALEGADO")
        if not _sf(doc.get("swapon_alegado")):
            e.append("SWAPON_ALEGADO")
        notas = doc.get("notas")
        if not isinstance(notas, str) or not notas.strip() or \
           any(p in notas for p in PROIBIDO_NOTAS):
            e.append("CONTRABANDO_TEXTO_LIVRE")

    mat, cad, pro = bundle["matriz"], bundle["cadeia"], bundle["proibicoes"]

    # --- Matriz de presenca (topologias desenhadas, presenca null) ---
    if mat.get("referencia_zram9") != REFERENCIA_ZRAM9:
        e.append("DUPLICA_ZRAM9")
    tops = mat.get("topologias") or []
    if [(t.get("codigo"), t.get("familia"))
            for t in tops if isinstance(t, dict)] != TOPOLOGIAS \
       or len(tops) != len(TOPOLOGIAS):
        e.append("TOPOLOGIAS_DIVERGENTES")
    for t in tops:
        if not isinstance(t, dict) or set(t) != {
                "codigo", "familia", "presenca_rodin", "ativo_rodin",
                "caminho_rodin", "prioridade_rodin", "fonte_presenca",
                "selecionada", "recomendada", "aplicada"}:
            e.append("TOPOLOGIA_CAMPO_INVALIDO"); continue
        if not presenca_eh_null(t["presenca_rodin"]):
            e.append("PRESENCA_RODIN_AFIRMADA")
        if not presenca_eh_null(t["ativo_rodin"]):
            e.append("SWAP_ATIVO_ALEGADO")
        if t["caminho_rodin"] is not None:
            e.append("CAMINHO_RODIN_AFIRMADO")
        if t["prioridade_rodin"] is not None:
            e.append("PRIORIDADE_RODIN_AFIRMADA")
        if t["fonte_presenca"] is not None:
            e.append("FONTE_PRESENCA_AFIRMADA")
        if not _sf(t["selecionada"]):
            e.append("TOPOLOGIA_SELECIONADA_SEM_PROVA")
        if not _sf(t["recomendada"]):
            e.append("TOPOLOGIA_RECOMENDADA")
        if not _sf(t["aplicada"]):
            e.append("TOPOLOGIA_APLICADA")

    sups = mat.get("superficies") or []
    if [s.get("codigo") for s in sups if isinstance(s, dict)] != SUPERFICIES \
       or len(sups) != len(SUPERFICIES):
        e.append("SUPERFICIES_DIVERGENTES")
    for s in sups:
        if not isinstance(s, dict) or set(s) != {
                "codigo", "presenca_rodin", "valor_rodin", "observada"}:
            e.append("SUPERFICIE_CAMPO_INVALIDO"); continue
        if not presenca_eh_null(s["presenca_rodin"]):
            e.append("PRESENCA_CONFIG_AFIRMADA")
        if s["valor_rodin"] is not None:
            e.append("VALOR_CONFIG_RODIN_AFIRMADO")
        if not _sf(s["observada"]):
            e.append("OBSERVACAO_ALEGADA_SEM_PROBE")

    # --- Cadeia de ativacao desenhada (nenhuma etapa executada) ---
    etapas = cad.get("etapas") or []
    if [(x.get("codigo"), x.get("ordem"))
            for x in etapas if isinstance(x, dict)] != ETAPAS \
       or len(etapas) != len(ETAPAS) or not ordem_valida(etapas):
        e.append("ETAPAS_DIVERGENTES")
    for x in etapas:
        if not isinstance(x, dict) or set(x) != {
                "codigo", "ordem", "executada", "evidencia",
                "gate_bloqueado"}:
            e.append("ETAPA_CAMPO_INVALIDO"); continue
        if not _sf(x["executada"]):
            e.append("ETAPA_EXECUTADA_SEM_PROVA")
        if x["evidencia"] is not None:
            e.append("EVIDENCIA_INVENTADA")
        if x["gate_bloqueado"] is not True:
            e.append("GATE_DESBLOQUEADO_SEM_PROVA")

    # --- Proibicoes ---
    proib = pro.get("proibidas") or []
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
    if tops and "AFIRMAR_PRESENCA_SWAP_RODIN" not in cod:
        e.append("CROSS_PRESENCA_SEM_PROIBICAO")
    if etapas and "SWAPON_SEM_PROVA" not in cod:
        e.append("CROSS_SWAPON_SEM_PROIBICAO")
    if sups and "EDITAR_FSTAB_SEM_PROVA" not in cod:
        e.append("CROSS_FSTAB_SEM_PROIBICAO")
    if mat.get("referencia_zram9") == REFERENCIA_ZRAM9 and \
       "DUPLICAR_ZRAM9_DIMENSIONAMENTO_ALGORITMO" not in cod:
        e.append("CROSS_ZRAM9_SEM_PROIBICAO")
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
                      "presenca_swap_rodin": None,
                      "swap_ativo_rodin": None,
                      "swapon_alegado": False, "erros": erros},
                     ensure_ascii=False))
    return 0 if not erros else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
