#!/usr/bin/env python3
"""Checker fail-closed w9-73-zram9 (offline, stdlib, multi-doc).

Dimensionamento zram e algoritmo de compressao apenas como modelo
offline com intervalos sobre base abstrata: nenhum tamanho e afirmado
para o rodin, nenhum algoritmo e selecionado/provado, writeback e
proibido sem prova. PASS = docs coerentes e ainda NO_GO_ZRAM9/
NAO-FLASHABLE, prova_hw=0, authorizes_flash/probe/write=false.
Uso: zram9_checker.py [--fixture fixtures/x.json] (0 PASS,1 FAIL,2 erro)
"""
import copy, json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from zram9_modelo import (ACOES_PROIBIDAS, ALGORITMOS, BASE_ABSTRATA,
                          CENARIOS, KERNEL, LANE, PROIBIDAS, PROIBIDO_NOTAS,
                          ROTULO, SOC, VEREDITO, intervalo_valido, resultante)

FILES = {"modelo": "modelo-dimensionamento.json",
         "algoritmos": "algoritmos.json",
         "proibicoes": "proibicoes.json"}
BASE = {"lane", "kernel", "soc", "rotulo", "veredito", "prova_hw",
        "flashable", "authorizes_flash", "authorizes_probe",
        "authorizes_write", "tamanho_afirmado_rodin",
        "writeback_permitido", "notas"}
EXTRA = {"modelo": {"base_abstrata_unidades", "unidade",
                    "ram_aparelho_afirmada", "disksize_rodin", "cenarios"},
         "algoritmos": {"algoritmo_selecionado",
                        "comp_algorithm_atual_rodin", "algoritmos"},
         "proibicoes": {"backing_dev", "proibidas", "acoes_proibidas"}}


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
        if not _sf(doc.get("tamanho_afirmado_rodin")):
            e.append("TAMANHO_AFIRMADO_PARA_RODIN")
        if not _sf(doc.get("writeback_permitido")):
            e.append("WRITEBACK_PERMITIDO_SEM_PROVA")
        notas = doc.get("notas")
        if not isinstance(notas, str) or not notas.strip() or \
           any(p in notas for p in PROIBIDO_NOTAS):
            e.append("CONTRABANDO_TEXTO_LIVRE")

    mod, alg, pro = bundle["modelo"], bundle["algoritmos"], bundle["proibicoes"]

    # --- Modelo de dimensionamento (intervalos, base abstrata) ---
    if mod.get("base_abstrata_unidades") != BASE_ABSTRATA or \
       type(mod.get("base_abstrata_unidades")) is not int:
        e.append("BASE_NAO_ABSTRATA")
    if mod.get("unidade") != "unidades_abstratas":
        e.append("UNIDADE_AFIRMA_APARELHO")
    if mod.get("ram_aparelho_afirmada") is not None:
        e.append("RAM_APARELHO_AFIRMADA")
    if mod.get("disksize_rodin") is not None:
        e.append("DISKSIZE_RODIN_AFIRMADO")
    cen = mod.get("cenarios") or []
    if [(c.get("codigo"), c.get("fracao_min"), c.get("fracao_max"))
            for c in cen if isinstance(c, dict)] != CENARIOS \
       or len(cen) != len(CENARIOS):
        e.append("CENARIOS_DIVERGENTES")
    for c in cen:
        if not isinstance(c, dict) or set(c) != {
                "codigo", "fracao_min", "fracao_max", "resultante_min",
                "resultante_max", "afirmado_para_rodin", "recomendado",
                "aplicado"}:
            e.append("CENARIO_CAMPO_INVALIDO"); continue
        if not intervalo_valido(c["fracao_min"], c["fracao_max"], 1.0):
            e.append("INTERVALO_FRACAO_INVALIDO")
        elif (c["resultante_min"], c["resultante_max"]) != \
                resultante(c["fracao_min"], c["fracao_max"]):
            e.append("RESULTANTE_INCONSISTENTE")
        if not _sf(c["afirmado_para_rodin"]):
            e.append("CENARIO_AFIRMADO_PARA_RODIN")
        if not _sf(c["recomendado"]):
            e.append("CENARIO_RECOMENDADO")
        if not _sf(c["aplicado"]):
            e.append("CENARIO_APLICADO")

    # --- Algoritmos (taxonomia generica, nenhum selecionado) ---
    if alg.get("algoritmo_selecionado") is not None:
        e.append("ALGORITMO_SELECIONADO_SEM_PROVA")
    if alg.get("comp_algorithm_atual_rodin") is not None:
        e.append("COMP_ALGORITHM_RODIN_AFIRMADO")
    algs = alg.get("algoritmos") or []
    if [(a.get("codigo"), a.get("ratio_min"), a.get("ratio_max"),
         a.get("custo_cpu_ordinal"))
            for a in algs if isinstance(a, dict)] != ALGORITMOS \
       or len(algs) != len(ALGORITMOS):
        e.append("ALGORITMOS_DIVERGENTES")
    for a in algs:
        if not isinstance(a, dict) or set(a) != {
                "codigo", "ratio_min", "ratio_max", "custo_cpu_ordinal",
                "selecionado", "provado_rodin", "benchmark_rodin",
                "disponivel_no_kernel_rodin"}:
            e.append("ALGORITMO_CAMPO_INVALIDO"); continue
        if not intervalo_valido(a["ratio_min"], a["ratio_max"], 10.0) \
           or a["ratio_min"] <= 1.0:
            e.append("INTERVALO_RATIO_INVALIDO")
        if type(a["custo_cpu_ordinal"]) is not int \
           or not 1 <= a["custo_cpu_ordinal"] <= 5:
            e.append("CUSTO_CPU_INVALIDO")
        if not _sf(a["selecionado"]):
            e.append("ALGORITMO_SELECIONADO_SEM_PROVA")
        if not _sf(a["provado_rodin"]):
            e.append("ALGORITMO_PROVADO_SEM_HW")
        if a["benchmark_rodin"] is not None:
            e.append("BENCHMARK_INVENTADO")
        if a["disponivel_no_kernel_rodin"] is not None:
            e.append("DISPONIBILIDADE_AFIRMADA_SEM_PROVA")

    # --- Proibicoes (writeback a frente) ---
    if pro.get("backing_dev") is not None:
        e.append("BACKING_DEV_PREENCHIDO_SEM_PROVA")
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
    if any(_sf(d.get("writeback_permitido")) for d in bundle.values()
           if isinstance(d, dict)) and "WRITEBACK_SEM_PROVA" not in cod:
        e.append("CROSS_WRITEBACK_SEM_PROIBICAO")
    if cen and "DISKSIZE_AFIRMADO_PARA_RODIN" not in cod:
        e.append("CROSS_DISKSIZE_SEM_PROIBICAO")
    if algs and "SET_COMP_ALGORITHM_SEM_PROVA" not in cod:
        e.append("CROSS_COMP_ALGORITHM_SEM_PROIBICAO")
    if pro.get("backing_dev") is None and "BACKING_DEV_SEM_PROVA" not in cod:
        e.append("CROSS_BACKING_DEV_SEM_PROIBICAO")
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
                      "zram_rodin_proven": False,
                      "writeback_permitido": False, "erros": erros},
                     ensure_ascii=False))
    return 0 if not erros else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
