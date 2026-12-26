#!/usr/bin/env python3
"""Checker fail-closed w15-73-hugetlb15 (offline, stdlib, multi-doc).

Desenho hugetlb apenas como matriz de perguntas com presenca null:
nenhuma pagina (tamanho/quantidade) e alegada para o rodin, nenhuma
presenca/config/montagem/pool e afirmada, THP nao e confundido com
hugetlb e nenhuma reserva/mount/escrita e permitida. PASS = docs
coerentes e ainda NO_GO_HUGETLB15/NAO-FLASHABLE, prova_hw=0,
authorizes_flash/probe/write=false.
Uso: hugetlb15_checker.py [--fixture fixtures/x.json] (0 PASS,1 FAIL,2 erro)
"""
import copy, json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from hugetlb15_modelo import (ACOES_PROIBIDAS, INTERFACES, KERNEL, LANE,
                              MATRIZ, PROIBIDAS, PROIBIDO_NOTAS, ROTULO,
                              SOC, VEREDITO, pagina_alegada_valida,
                              presenca_valida)

FILES = {"matriz": "matriz-presenca.json",
         "interfaces": "interfaces-desenho.json",
         "proibicoes": "proibicoes.json"}
BASE = {"lane", "kernel", "soc", "rotulo", "veredito", "prova_hw",
        "flashable", "authorizes_flash", "authorizes_probe",
        "authorizes_write", "pagina_alegada", "presenca_afirmada_rodin",
        "notas"}
EXTRA = {"matriz": {"presenca_hugetlb_rodin", "tamanho_pagina_rodin",
                    "tamanhos_suportados_rodin", "nr_hugepages_rodin",
                    "matriz"},
         "interfaces": {"interface_selecionada", "montagem_rodin",
                        "interfaces"},
         "proibicoes": {"pool_rodin", "proibidas", "acoes_proibidas"}}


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
        if not pagina_alegada_valida(doc.get("pagina_alegada")):
            e.append("PAGINA_ALEGADA_PARA_RODIN")
        if not _sf(doc.get("presenca_afirmada_rodin")):
            e.append("PRESENCA_AFIRMADA_PARA_RODIN")
        notas = doc.get("notas")
        if not isinstance(notas, str) or not notas.strip() or \
           any(p in notas for p in PROIBIDO_NOTAS):
            e.append("CONTRABANDO_TEXTO_LIVRE")

    mat, itf, pro = bundle["matriz"], bundle["interfaces"], bundle["proibicoes"]

    # --- Matriz de presenca: tudo null, nenhuma pagina alegada ---
    for campo, codigo in (("presenca_hugetlb_rodin", "PRESENCA_HUGETLB_AFIRMADA"),
                          ("tamanho_pagina_rodin", "TAMANHO_PAGINA_AFIRMADO"),
                          ("tamanhos_suportados_rodin", "TAMANHOS_SUPORTADOS_AFIRMADOS"),
                          ("nr_hugepages_rodin", "NR_HUGEPAGES_AFIRMADO")):
        if not presenca_valida(mat.get(campo)):
            e.append(codigo)
    linhas = mat.get("matriz") or []
    if [(x.get("codigo"), x.get("eixo")) for x in linhas
            if isinstance(x, dict)] != MATRIZ or len(linhas) != len(MATRIZ):
        e.append("MATRIZ_DIVERGENTE")
    for x in linhas:
        if not isinstance(x, dict) or set(x) != {
                "codigo", "eixo", "presenca_rodin", "evidencia", "fonte",
                "tamanho_pagina", "quantidade_paginas", "pagina_alegada",
                "provado_rodin"}:
            e.append("MATRIZ_CAMPO_INVALIDO"); continue
        if not presenca_valida(x["presenca_rodin"]):
            e.append("PRESENCA_LINHA_AFIRMADA")
        if x["evidencia"] is not None or x["fonte"] is not None:
            e.append("EVIDENCIA_INVENTADA")
        if x["tamanho_pagina"] is not None:
            e.append("TAMANHO_PAGINA_AFIRMADO")
        if x["quantidade_paginas"] is not None:
            e.append("QUANTIDADE_PAGINAS_AFIRMADA")
        if not pagina_alegada_valida(x["pagina_alegada"]):
            e.append("PAGINA_ALEGADA_PARA_RODIN")
        if not _sf(x["provado_rodin"]):
            e.append("PROVADO_SEM_HW")

    # --- Interfaces de desenho: taxonomia generica, presenca null ---
    if itf.get("interface_selecionada") is not None:
        e.append("INTERFACE_SELECIONADA_SEM_PROVA")
    if itf.get("montagem_rodin") is not None:
        e.append("MONTAGEM_RODIN_AFIRMADA")
    ifaces = itf.get("interfaces") or []
    if [(x.get("codigo"), x.get("tipo")) for x in ifaces
            if isinstance(x, dict)] != INTERFACES or len(ifaces) != len(INTERFACES):
        e.append("INTERFACES_DIVERGENTES")
    for x in ifaces:
        if not isinstance(x, dict) or set(x) != {
                "codigo", "tipo", "presenca_rodin",
                "caminho_observado_rodin", "leitura_feita",
                "escrita_permitida", "provado_rodin"}:
            e.append("INTERFACE_CAMPO_INVALIDO"); continue
        if not presenca_valida(x["presenca_rodin"]):
            e.append("PRESENCA_INTERFACE_AFIRMADA")
        if x["caminho_observado_rodin"] is not None:
            e.append("CAMINHO_OBSERVADO_INVENTADO")
        if not _sf(x["leitura_feita"]):
            e.append("LEITURA_SEM_AUTORIZACAO")
        if not _sf(x["escrita_permitida"]):
            e.append("ESCRITA_INTERFACE_PERMITIDA")
        if not _sf(x["provado_rodin"]):
            e.append("PROVADO_SEM_HW")

    # --- Proibicoes ---
    if pro.get("pool_rodin") is not None:
        e.append("POOL_RODIN_AFIRMADO")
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
    if linhas and "AFIRMAR_PRESENCA_SEM_PROVA" not in cod:
        e.append("CROSS_PRESENCA_SEM_PROIBICAO")
    if mat.get("tamanho_pagina_rodin") is None and \
            "AFIRMAR_TAMANHO_PAGINA_SEM_PROVA" not in cod:
        e.append("CROSS_TAMANHO_SEM_PROIBICAO")
    if mat.get("nr_hugepages_rodin") is None and \
            "ESCREVER_NR_HUGEPAGES" not in cod:
        e.append("CROSS_NR_HUGEPAGES_SEM_PROIBICAO")
    if ifaces and "MONTAR_HUGETLBFS_SEM_PROVA" not in cod:
        e.append("CROSS_MOUNT_SEM_PROIBICAO")
    if any(isinstance(x, dict) and x.get("codigo") == "thp_distinto"
           for x in linhas) and "CONFUNDIR_THP_COM_HUGETLB" not in cod:
        e.append("CROSS_THP_SEM_PROIBICAO")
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
                      "hugetlb_rodin_proven": False,
                      "pagina_alegada": False, "erros": erros},
                     ensure_ascii=False))
    return 0 if not erros else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
