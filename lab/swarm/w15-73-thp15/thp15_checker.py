#!/usr/bin/env python3
"""Checker fail-closed w15-73-thp15 (offline, stdlib, multi-doc).

Desenho THP generico com presenca null: nenhuma hugepage, modo,
tamanho, contagem ou presenca (nem ausencia) e alegada para o rodin.
PASS = docs coerentes e ainda NO_GO_THP15/NAO-FLASHABLE, prova_hw=0,
authorizes_flash/probe/write=false.
Uso: thp15_checker.py [--fixture fixtures/x.json] (0 PASS,1 FAIL,2 erro)
"""
import copy, json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from thp15_modelo import (ACOES_PROIBIDAS, KERNEL, LANE, MATRIZ,
                          ORDENS_ABSTRATAS, PROIBIDAS, PROIBIDO_NOTAS,
                          ROTULO, SINAIS, SOC, VEREDITO, multiplicador)

FILES = {"desenho": "desenho.json", "presenca": "presenca.json",
         "proibicoes": "proibicoes.json"}
BASE = {"lane", "kernel", "soc", "rotulo", "veredito", "prova_hw",
        "flashable", "authorizes_flash", "authorizes_probe",
        "authorizes_write", "hugepage_alegada_rodin", "notas"}
EXTRA = {"desenho": {"modo_selecionado", "modo_atual_rodin", "matriz",
                     "ordens_abstratas"},
         "presenca": {"config_thp_presenca", "sysfs_thp_presenca",
                      "khugepaged_presenca", "hugepage_ativa_rodin",
                      "tamanho_hugepage_rodin",
                      "contagem_hugepages_rodin", "sinais"},
         "proibicoes": {"alvo_sysfs", "proibidas", "acoes_proibidas"}}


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
        if not _sf(doc.get("hugepage_alegada_rodin")):
            e.append("HUGEPAGE_ALEGADA")
        notas = doc.get("notas")
        if not isinstance(notas, str) or not notas.strip() or \
           any(p in notas for p in PROIBIDO_NOTAS):
            e.append("CONTRABANDO_TEXTO_LIVRE")

    des, pre, pro = bundle["desenho"], bundle["presenca"], bundle["proibicoes"]

    # --- Desenho (matriz generica, presenca null por linha) ---
    if des.get("modo_selecionado") is not None:
        e.append("MODO_SELECIONADO_SEM_PROVA")
    if des.get("modo_atual_rodin") is not None:
        e.append("MODO_ATUAL_RODIN_AFIRMADO")
    matriz = des.get("matriz") or []
    if [(m.get("codigo"), m.get("categoria"), m.get("opcoes"))
            for m in matriz if isinstance(m, dict)] != MATRIZ \
       or len(matriz) != len(MATRIZ):
        e.append("MATRIZ_DIVERGENTE")
    for m in matriz:
        if not isinstance(m, dict) or set(m) != {
                "codigo", "categoria", "opcoes", "presenca_rodin",
                "ativo_rodin", "selecionado", "recomendado", "aplicado"}:
            e.append("MATRIZ_CAMPO_INVALIDO"); continue
        if m["presenca_rodin"] is not None:
            e.append("PRESENCA_MATRIZ_AFIRMADA")
        if m["ativo_rodin"] is not None:
            e.append("ATIVO_MATRIZ_AFIRMADO")
        if not _sf(m["selecionado"]):
            e.append("OPCAO_SELECIONADA_SEM_PROVA")
        if not _sf(m["recomendado"]):
            e.append("OPCAO_RECOMENDADA")
        if not _sf(m["aplicado"]):
            e.append("OPCAO_APLICADA")
    ordens = des.get("ordens_abstratas") or []
    if [o.get("ordem") for o in ordens if isinstance(o, dict)] != ORDENS_ABSTRATAS \
       or len(ordens) != len(ORDENS_ABSTRATAS):
        e.append("ORDENS_DIVERGENTES")
    for o in ordens:
        if not isinstance(o, dict) or set(o) != {
                "ordem", "multiplicador", "afirmada_para_rodin"}:
            e.append("ORDEM_CAMPO_INVALIDO"); continue
        if type(o["ordem"]) is not int \
           or o["multiplicador"] != multiplicador(o["ordem"]) \
           or type(o["multiplicador"]) is not int:
            e.append("MULTIPLICADOR_INCONSISTENTE")
        if not _sf(o["afirmada_para_rodin"]):
            e.append("ORDEM_AFIRMADA_PARA_RODIN")

    # --- Presenca (tudo null: nem presente nem ausente afirmado) ---
    for campo in ("config_thp_presenca", "sysfs_thp_presenca",
                  "khugepaged_presenca"):
        if pre.get(campo) is not None:
            e.append("PRESENCA_THP_AFIRMADA")
    if pre.get("hugepage_ativa_rodin") is not None:
        e.append("HUGEPAGE_ATIVA_AFIRMADA")
    if pre.get("tamanho_hugepage_rodin") is not None:
        e.append("TAMANHO_HUGEPAGE_AFIRMADO")
    if pre.get("contagem_hugepages_rodin") is not None:
        e.append("CONTAGEM_HUGEPAGES_INVENTADA")
    sinais = pre.get("sinais") or []
    if [s.get("codigo") for s in sinais if isinstance(s, dict)] != SINAIS \
       or len(sinais) != len(SINAIS):
        e.append("SINAIS_DIVERGENTES")
    for s in sinais:
        if not isinstance(s, dict) or set(s) != {
                "codigo", "presenca_rodin", "valor_rodin", "fonte",
                "provado"}:
            e.append("SINAL_CAMPO_INVALIDO"); continue
        if s["presenca_rodin"] is not None:
            e.append("SINAL_PRESENCA_AFIRMADA")
        if s["valor_rodin"] is not None:
            e.append("SINAL_VALOR_AFIRMADO")
        if s["fonte"] is not None:
            e.append("SINAL_FONTE_INVENTADA")
        if not _sf(s["provado"]):
            e.append("SINAL_PROVADO_SEM_HW")

    # --- Proibicoes ---
    if pro.get("alvo_sysfs") is not None:
        e.append("ALVO_SYSFS_PREENCHIDO_SEM_PROVA")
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
    if any(_sf(d.get("hugepage_alegada_rodin")) for d in bundle.values()
           if isinstance(d, dict)) \
       and "HUGEPAGE_ALEGADA_SEM_PROVA" not in cod:
        e.append("CROSS_HUGEPAGE_SEM_PROIBICAO")
    if pre.get("config_thp_presenca") is None \
       and "PRESENCA_THP_AFIRMADA_SEM_FONTE" not in cod:
        e.append("CROSS_PRESENCA_SEM_PROIBICAO")
    if matriz and "APLICAR_DESENHO_NO_APARELHO" not in cod:
        e.append("CROSS_APLICAR_SEM_PROIBICAO")
    if pre.get("tamanho_hugepage_rodin") is None \
       and "TAMANHO_HUGEPAGE_AFIRMADO_PARA_RODIN" not in cod:
        e.append("CROSS_TAMANHO_SEM_PROIBICAO")
    if sinais and "ESCREVER_SYSFS_THP" not in cod:
        e.append("CROSS_SYSFS_SEM_PROIBICAO")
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
                      "thp_rodin_proven": False,
                      "hugepage_alegada_rodin": False,
                      "presenca_thp_rodin": None, "erros": erros},
                     ensure_ascii=False))
    return 0 if not erros else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
