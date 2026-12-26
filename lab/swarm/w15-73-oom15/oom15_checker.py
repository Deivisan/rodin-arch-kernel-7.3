#!/usr/bin/env python3
"""Checker fail-closed w15-73-oom15 (offline, stdlib, multi-doc).

Desenho OOM/lmkd apenas como modelo offline: presenca de cada
componente no rodin e null (desconhecida), matriz de pressao sobre
base abstrata, nenhum kill alegado/executado, nenhuma vitima/pid,
nenhum limiar/adj afirmado. PASS = docs coerentes e ainda
NO_GO_OOM15/NAO-FLASHABLE, prova_hw=0, authorizes_*=false.
Uso: oom15_checker.py [--fixture fixtures/x.json] (0 PASS,1 FAIL,2 erro)
"""
import copy, json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from oom15_modelo import (ACOES_PROIBIDAS, CENARIOS, CLASSES, COMPONENTES,
                          KERNEL, LANE, PROIBIDAS, PROIBIDO_NOTAS, ROTULO,
                          SOC, VEREDITO, contiguo, intervalo_valido)

FILES = {"presenca": "presenca.json",
         "matriz": "matriz-pressao.json",
         "proibicoes": "proibicoes.json"}
BASE = {"lane", "kernel", "soc", "rotulo", "veredito", "prova_hw",
        "flashable", "authorizes_flash", "authorizes_probe",
        "authorizes_write", "kill_alegado", "presenca_afirmada_rodin",
        "notas"}
EXTRA = {"presenca": {"componentes"},
         "matriz": {"base_abstrata_unidades", "unidade",
                    "limiar_rodin", "cenarios", "classes"},
         "proibicoes": {"vitima", "pid", "contador_oom_kill_rodin",
                        "proibidas", "acoes_proibidas"}}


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
        if not _sf(doc.get("kill_alegado")):
            e.append("KILL_ALEGADO_SEM_PROVA")
        if not _sf(doc.get("presenca_afirmada_rodin")):
            e.append("PRESENCA_AFIRMADA_SEM_PROVA")
        notas = doc.get("notas")
        if not isinstance(notas, str) or not notas.strip() or \
           any(p in notas for p in PROIBIDO_NOTAS):
            e.append("CONTRABANDO_TEXTO_LIVRE")

    pre, mat, pro = bundle["presenca"], bundle["matriz"], bundle["proibicoes"]

    # --- Presenca: tudo null (desconhecido != ausente != presente) ---
    comps = pre.get("componentes") or []
    if [(c.get("codigo"), c.get("camada"))
            for c in comps if isinstance(c, dict)] != COMPONENTES \
       or len(comps) != len(COMPONENTES):
        e.append("COMPONENTES_DIVERGENTES")
    for c in comps:
        if not isinstance(c, dict) or set(c) != {
                "codigo", "camada", "presenca_rodin", "provado_rodin",
                "fonte_rodin", "config_rodin"}:
            e.append("COMPONENTE_CAMPO_INVALIDO"); continue
        if c["presenca_rodin"] is not None:
            e.append("PRESENCA_NAO_NULL")
        if not _sf(c["provado_rodin"]):
            e.append("COMPONENTE_PROVADO_SEM_HW")
        if c["fonte_rodin"] is not None:
            e.append("FONTE_RODIN_INVENTADA")
        if c["config_rodin"] is not None:
            e.append("CONFIG_RODIN_AFIRMADA")

    # --- Matriz de pressao abstrata + classes genericas ---
    if mat.get("base_abstrata_unidades") != 100 or \
       type(mat.get("base_abstrata_unidades")) is not int:
        e.append("BASE_NAO_ABSTRATA")
    if mat.get("unidade") != "unidades_abstratas_pressao":
        e.append("UNIDADE_AFIRMA_APARELHO")
    if mat.get("limiar_rodin") is not None:
        e.append("LIMIAR_RODIN_AFIRMADO")
    cen = mat.get("cenarios") or []
    if [(c.get("codigo"), c.get("pressao_min"), c.get("pressao_max"),
         c.get("acao_modelada_ordinal"))
            for c in cen if isinstance(c, dict)] != CENARIOS \
       or len(cen) != len(CENARIOS):
        e.append("CENARIOS_DIVERGENTES")
    if cen and all(isinstance(c, dict) for c in cen) and not contiguo(
            [(c.get("codigo"), c.get("pressao_min"), c.get("pressao_max"))
             for c in cen]):
        e.append("MATRIZ_NAO_CONTIGUA")
    for c in cen:
        if not isinstance(c, dict) or set(c) != {
                "codigo", "pressao_min", "pressao_max",
                "acao_modelada_ordinal", "kill_alegado",
                "kill_executado", "vitima", "afirmado_para_rodin",
                "recomendado"}:
            e.append("CENARIO_CAMPO_INVALIDO"); continue
        if not intervalo_valido(c["pressao_min"], c["pressao_max"]):
            e.append("INTERVALO_PRESSAO_INVALIDO")
        if type(c["acao_modelada_ordinal"]) is not int \
           or not 0 <= c["acao_modelada_ordinal"] <= 3:
            e.append("ACAO_ORDINAL_INVALIDA")
        if not _sf(c["kill_alegado"]):
            e.append("KILL_ALEGADO_SEM_PROVA")
        if c["kill_executado"] is not None:
            e.append("KILL_EXECUTADO_ALEGADO")
        if c["vitima"] is not None:
            e.append("VITIMA_NOMEADA")
        if not _sf(c["afirmado_para_rodin"]):
            e.append("CENARIO_AFIRMADO_PARA_RODIN")
        if not _sf(c["recomendado"]):
            e.append("CENARIO_RECOMENDADO")
    cls = mat.get("classes") or []
    if [(c.get("codigo"), c.get("prioridade_ordinal"))
            for c in cls if isinstance(c, dict)] != CLASSES \
       or len(cls) != len(CLASSES):
        e.append("CLASSES_DIVERGENTES")
    for c in cls:
        if not isinstance(c, dict) or set(c) != {
                "codigo", "prioridade_ordinal", "adj_rodin",
                "provado_rodin"}:
            e.append("CLASSE_CAMPO_INVALIDO"); continue
        if c["adj_rodin"] is not None:
            e.append("ADJ_RODIN_AFIRMADO")
        if not _sf(c["provado_rodin"]):
            e.append("CLASSE_PROVADA_SEM_HW")

    # --- Proibicoes (kill alegado a frente) ---
    if pro.get("vitima") is not None:
        e.append("VITIMA_NOMEADA")
    if pro.get("pid") is not None:
        e.append("PID_NOMEADO")
    if pro.get("contador_oom_kill_rodin") is not None:
        e.append("CONTADOR_OOM_KILL_INVENTADO")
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
    if cen and "KILL_ALEGADO_SEM_PROVA" not in cod:
        e.append("CROSS_KILL_SEM_PROIBICAO")
    if comps and "PRESENCA_LMKD_AFIRMADA" not in cod:
        e.append("CROSS_PRESENCA_LMKD_SEM_PROIBICAO")
    if comps and "PRESENCA_OOM_AFIRMADA" not in cod:
        e.append("CROSS_PRESENCA_OOM_SEM_PROIBICAO")
    if cls and "ADJ_AFIRMADO_RODIN" not in cod:
        e.append("CROSS_ADJ_SEM_PROIBICAO")
    if mat.get("limiar_rodin") is None and \
       "LIMIAR_PRESSAO_AFIRMADO_RODIN" not in cod:
        e.append("CROSS_LIMIAR_SEM_PROIBICAO")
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
                      "oom_lmkd_rodin_proven": False,
                      "kill_alegado": False, "erros": erros},
                     ensure_ascii=False))
    return 0 if not erros else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
