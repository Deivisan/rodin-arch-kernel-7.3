#!/usr/bin/env python3
"""Checker fail-closed w15-73-damon15 (offline, stdlib, multi-doc).

DAMON/DAMOS apenas como matriz + desenho de ciclo de monitoramento:
presenca/config no rodin null, nenhum monitoramento/contexto/regiao/
alvo/kdamond/esquema alegado, intervalos e limites null, sobrecarga e
acao nunca sem registro, acao padrao nunca inventada. PASS = docs
coerentes e ainda NO_GO_DAMON15/NAO-FLASHABLE, prova_hw=0,
authorizes_*=false. Uso: damon15_checker.py [--fixture fixtures/x.json]
(0=PASS_NO_GO, 1=FAIL, 2=erro)
"""
import copy, json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from damon15_modelo import (ACOES_PROIBIDAS, COMPONENTES, ETAPAS, KERNEL,
                            LANE, LIMITES, PROIBIDAS, PROIBIDO_NOTAS,
                            ROTULO, SOC, VEREDITO, pode_aplicar_acao,
                            pode_monitorar)

FILES = {"matriz": "matriz.json", "desenho": "desenho.json",
         "limites": "limites.json", "proibicoes": "proibicoes.json"}
BASE = {"lane", "kernel", "soc", "rotulo", "veredito", "prova_hw",
        "flashable", "authorizes_flash", "authorizes_probe",
        "authorizes_write", "monitoramento_alegado", "presenca_alegada",
        "notas"}
EXTRA = {"matriz": {"config_damon_rodin", "config_damon_vaddr_rodin",
                    "config_damon_paddr_rodin",
                    "config_damon_sysfs_rodin",
                    "config_damon_reclaim_rodin",
                    "config_damon_lru_sort_rodin", "componentes"},
         "desenho": {"monitoramento_criado_rodin",
                     "kdamond_iniciado_rodin", "esquema_aplicado_rodin",
                     "contexto_rodin", "alvo_pid_rodin",
                     "sampling_interval_us", "aggregation_interval_us",
                     "regions_update_interval_us", "min_region_sz",
                     "max_region_sz", "acao_padrao", "quota_ms",
                     "etapas"},
         "limites": {"sobrecarga_sem_registro_permitida",
                     "acao_sem_registro_permitida", "limites"},
         "proibicoes": {"proibidas", "acoes_proibidas"}}
CONFIGS = [("config_damon_rodin", "CONFIG_DAMON_AFIRMADA_SEM_DEFCONFIG"),
           ("config_damon_vaddr_rodin",
            "CONFIG_VADDR_AFIRMADA_SEM_DEFCONFIG"),
           ("config_damon_paddr_rodin",
            "CONFIG_PADDR_AFIRMADA_SEM_DEFCONFIG"),
           ("config_damon_sysfs_rodin",
            "CONFIG_SYSFS_AFIRMADA_SEM_DEFCONFIG"),
           ("config_damon_reclaim_rodin",
            "CONFIG_RECLAIM_AFIRMADA_SEM_DEFCONFIG"),
           ("config_damon_lru_sort_rodin",
            "CONFIG_LRU_SORT_AFIRMADA_SEM_DEFCONFIG")]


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
        if not _sf(doc.get("monitoramento_alegado")):
            e.append("MONITORAMENTO_ALEGADO_SEM_PROVA")
        if not _sf(doc.get("presenca_alegada")):
            e.append("PRESENCA_ALEGADA_SEM_PROVA")
        notas = doc.get("notas")
        if not isinstance(notas, str) or not notas.strip() or \
           any(p in notas for p in PROIBIDO_NOTAS):
            e.append("CONTRABANDO_TEXTO_LIVRE")

    mat, des, lim, pro = (bundle["matriz"], bundle["desenho"],
                          bundle["limites"], bundle["proibicoes"])

    # --- Matriz: config/presenca null, nenhum contexto/regiao afirmado
    for campo, codigo in CONFIGS:
        if mat.get(campo) is not None:
            e.append(codigo)
    comps = _lista(mat, "componentes")
    if [(m.get("codigo"), m.get("papel"), m.get("aplica_acao_desenho"))
            for m in comps if isinstance(m, dict)] != COMPONENTES \
       or len(comps) != len(COMPONENTES):
        e.append("COMPONENTES_DIVERGENTES")
    for m in comps:
        if not isinstance(m, dict) or set(m) != {
                "codigo", "papel", "aplica_acao_desenho",
                "presente_rodin", "provado_rodin", "contextos_rodin",
                "regioes_rodin"}:
            e.append("COMPONENTE_CAMPO_INVALIDO"); continue
        if m["presente_rodin"] is not None:
            e.append("COMPONENTE_PRESENTE_AFIRMADO_SEM_PROVA")
        if not _sf(m["provado_rodin"]):
            e.append("COMPONENTE_PROVADO_SEM_HW")
        if m["contextos_rodin"] is not None:
            e.append("CONTEXTOS_AFIRMADOS_SEM_PROVA")
        if m["regioes_rodin"] is not None:
            e.append("REGIOES_AFIRMADAS_SEM_PROVA")

    # --- Desenho: ciclo desenhado, nada criado/iniciado no rodin ---
    for campo, codigo in (
            ("monitoramento_criado_rodin",
             "MONITORAMENTO_CRIADO_ALEGADO_SEM_PROVA"),
            ("kdamond_iniciado_rodin", "KDAMOND_INICIADO_ALEGADO_SEM_PROVA"),
            ("esquema_aplicado_rodin", "ESQUEMA_APLICADO_ALEGADO_SEM_PROVA")):
        if not _sf(des.get(campo)):
            e.append(codigo)
    for campo, codigo in (("contexto_rodin", "CONTEXTO_AFIRMADO_SEM_PROVA"),
                          ("alvo_pid_rodin", "ALVO_AFIRMADO_SEM_PROVA"),
                          ("sampling_interval_us", "SAMPLING_INVENTADO"),
                          ("aggregation_interval_us", "AGGREGATION_INVENTADO"),
                          ("regions_update_interval_us",
                           "REGIONS_UPDATE_INVENTADO"),
                          ("min_region_sz", "MIN_REGION_INVENTADO"),
                          ("max_region_sz", "MAX_REGION_INVENTADO"),
                          ("acao_padrao", "ACAO_PADRAO_INVENTADA"),
                          ("quota_ms", "QUOTA_INVENTADA")):
        if des.get(campo) is not None:
            e.append(codigo)
    if des.get("etapas") != ETAPAS:
        e.append("ETAPAS_DIVERGENTES")
    if pode_monitorar(False, False) or pode_aplicar_acao(False, False, False):
        e.append("MONITORAR_PERMITIDO_SEM_PROVA")

    # --- Limites: valor null, sobrecarga/acao nunca sem registro ---
    if not _sf(lim.get("sobrecarga_sem_registro_permitida")):
        e.append("SOBRECARGA_SEM_REGISTRO_PERMITIDA")
    if not _sf(lim.get("acao_sem_registro_permitida")):
        e.append("ACAO_SEM_REGISTRO_PERMITIDA")
    limites = _lista(lim, "limites")
    if [x.get("codigo") for x in limites if isinstance(x, dict)] != LIMITES \
       or len(limites) != len(LIMITES):
        e.append("LIMITES_DIVERGENTES")
    for x in limites:
        if not isinstance(x, dict) or set(x) != {
                "codigo", "valor_rodin", "fonte_rodin", "ajustado_rodin"}:
            e.append("LIMITE_CAMPO_INVALIDO"); continue
        if x["valor_rodin"] is not None:
            e.append("LIMITE_INVENTADO_SEM_LEITURA")
        if x["fonte_rodin"] is not None:
            e.append("FONTE_LIMITE_AFIRMADA_SEM_PROVA")
        if not _sf(x["ajustado_rodin"]):
            e.append("LIMITE_AJUSTADO_ALEGADO_SEM_PROVA")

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
    if comps and "ALEGAR_MONITORAMENTO_ATIVO_SEM_PROVA" not in cod:
        e.append("CROSS_MONITORAMENTO_SEM_PROIBICAO")
    if comps and "ALEGAR_CONFIG_DAMON_SEM_DEFCONFIG" not in cod:
        e.append("CROSS_CONFIG_SEM_PROIBICAO")
    if des.get("etapas") and "INICIAR_KDAMOND_SEM_AUTORIZACAO" not in cod:
        e.append("CROSS_KDAMOND_SEM_PROIBICAO")
    if "aplicar_acao_damos_se_autorizado" in _lista(des, "etapas") and \
       "APLICAR_ESQUEMA_DAMOS_SEM_DESENHO" not in cod:
        e.append("CROSS_ESQUEMA_SEM_PROIBICAO")
    if limites and "IGNORAR_SOBRECARGA_AMOSTRAGEM" not in cod:
        e.append("CROSS_SOBRECARGA_SEM_PROIBICAO")
    if limites and "INVENTAR_INTERVALO_AMOSTRAGEM" not in cod:
        e.append("CROSS_INTERVALO_SEM_PROIBICAO")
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
                      "monitoramento_alegado": False,
                      "presenca_alegada": False,
                      "pode_monitorar": pode_monitorar(False, False),
                      "pode_aplicar_acao":
                          pode_aplicar_acao(False, False, False),
                      "erros": erros}, ensure_ascii=False))
    return 0 if not erros else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
