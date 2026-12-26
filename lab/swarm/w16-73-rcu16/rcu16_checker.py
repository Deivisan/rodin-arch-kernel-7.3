#!/usr/bin/env python3
"""Checker fail-closed w16-73-rcu16 (offline, stdlib, multi-doc).

RCU apenas como matriz + desenho de ciclo de grace period:
presenca/config/flavor no rodin null, nenhum grace period medido,
callback executado, sincronizacao ou stall alegado, latencias e
limites null, callback nunca antes do grace period e medicao nunca
sem registro. PASS = docs coerentes e ainda NO_GO_RCU16/
NAO-FLASHABLE, prova_hw=0, authorizes_*=false.
Uso: rcu16_checker.py [--fixture fixtures/x.json]
(0=PASS_NO_GO, 1=FAIL, 2=erro)
"""
import copy, json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from rcu16_modelo import (ACOES_PROIBIDAS, COMPONENTES, ETAPAS, KERNEL,
                          LANE, LIMITES, PROIBIDAS, PROIBIDO_NOTAS,
                          ROTULO, SOC, VEREDITO,
                          pode_liberar_apos_grace_period,
                          pode_medir_grace_period)

FILES = {"matriz": "matriz.json", "desenho": "desenho.json",
         "limites": "limites.json", "proibicoes": "proibicoes.json"}
BASE = {"lane", "kernel", "soc", "rotulo", "veredito", "prova_hw",
        "flashable", "authorizes_flash", "authorizes_probe",
        "authorizes_write", "grace_period_medido_alegado",
        "presenca_alegada", "notas"}
EXTRA = {"matriz": {"config_tree_rcu_rodin", "config_srcu_rodin",
                    "config_rcu_nocb_cpu_rodin",
                    "config_rcu_expedited_default_rodin",
                    "config_tasks_rcu_rodin",
                    "config_rcu_cpu_stall_timeout_rodin", "componentes"},
         "desenho": {"grace_period_medido_rodin",
                     "callback_executado_rodin",
                     "sincronizacao_executada_rodin",
                     "stall_observado_rodin", "flavor_padrao",
                     "grace_period_ns", "latencia_callback_ns",
                     "callbacks_pendentes_rodin", "cpus_participantes",
                     "timeout_stall_s", "expedited_padrao", "nocb_cpus",
                     "etapas"},
         "limites": {"grace_period_sem_registro_permitido",
                     "callback_sem_grace_period_permitido", "limites"},
         "proibicoes": {"proibidas", "acoes_proibidas"}}
CONFIGS = [("config_tree_rcu_rodin", "CONFIG_TREE_RCU_AFIRMADA_SEM_DEFCONFIG"),
           ("config_srcu_rodin", "CONFIG_SRCU_AFIRMADA_SEM_DEFCONFIG"),
           ("config_rcu_nocb_cpu_rodin",
            "CONFIG_NOCB_AFIRMADA_SEM_DEFCONFIG"),
           ("config_rcu_expedited_default_rodin",
            "CONFIG_EXPEDITED_AFIRMADA_SEM_DEFCONFIG"),
           ("config_tasks_rcu_rodin",
            "CONFIG_TASKS_RCU_AFIRMADA_SEM_DEFCONFIG"),
           ("config_rcu_cpu_stall_timeout_rodin",
            "CONFIG_STALL_TIMEOUT_AFIRMADA_SEM_DEFCONFIG")]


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
        if not _sf(doc.get("grace_period_medido_alegado")):
            e.append("GRACE_PERIOD_MEDIDO_ALEGADO_SEM_PROVA")
        if not _sf(doc.get("presenca_alegada")):
            e.append("PRESENCA_ALEGADA_SEM_PROVA")
        notas = doc.get("notas")
        if not isinstance(notas, str) or not notas.strip() or \
           any(p in notas for p in PROIBIDO_NOTAS):
            e.append("CONTRABANDO_TEXTO_LIVRE")

    mat, des, lim, pro = (bundle["matriz"], bundle["desenho"],
                          bundle["limites"], bundle["proibicoes"])

    # --- Matriz: config/presenca null, nenhum flavor afirmado ---
    for campo, codigo in CONFIGS:
        if mat.get(campo) is not None:
            e.append(codigo)
    comps = _lista(mat, "componentes")
    if [(m.get("codigo"), m.get("papel"), m.get("exige_grace_period_desenho"))
            for m in comps if isinstance(m, dict)] != COMPONENTES \
       or len(comps) != len(COMPONENTES):
        e.append("COMPONENTES_DIVERGENTES")
    for m in comps:
        if not isinstance(m, dict) or set(m) != {
                "codigo", "papel", "exige_grace_period_desenho",
                "presente_rodin", "provado_rodin", "flavor_ativo_rodin",
                "callbacks_rodin"}:
            e.append("COMPONENTE_CAMPO_INVALIDO"); continue
        if m["presente_rodin"] is not None:
            e.append("COMPONENTE_PRESENTE_AFIRMADO_SEM_PROVA")
        if not _sf(m["provado_rodin"]):
            e.append("COMPONENTE_PROVADO_SEM_HW")
        if m["flavor_ativo_rodin"] is not None:
            e.append("FLAVOR_ATIVO_AFIRMADO_SEM_PROVA")
        if m["callbacks_rodin"] is not None:
            e.append("CALLBACKS_AFIRMADOS_SEM_PROVA")

    # --- Desenho: ciclo desenhado, nada medido/executado no rodin ---
    for campo, codigo in (
            ("grace_period_medido_rodin",
             "GRACE_PERIOD_MEDIDO_ALEGADO_SEM_PROVA"),
            ("callback_executado_rodin",
             "CALLBACK_EXECUTADO_ALEGADO_SEM_PROVA"),
            ("sincronizacao_executada_rodin",
             "SINCRONIZACAO_EXECUTADA_ALEGADA_SEM_PROVA"),
            ("stall_observado_rodin", "STALL_OBSERVADO_ALEGADO_SEM_PROVA")):
        if not _sf(des.get(campo)):
            e.append(codigo)
    for campo, codigo in (("flavor_padrao", "FLAVOR_PADRAO_INVENTADO"),
                          ("grace_period_ns", "GRACE_PERIOD_NS_INVENTADO"),
                          ("latencia_callback_ns",
                           "LATENCIA_CALLBACK_INVENTADA"),
                          ("callbacks_pendentes_rodin",
                           "CALLBACKS_PENDENTES_AFIRMADOS_SEM_PROVA"),
                          ("cpus_participantes",
                           "CPUS_PARTICIPANTES_AFIRMADAS_SEM_PROVA"),
                          ("timeout_stall_s", "TIMEOUT_STALL_INVENTADO"),
                          ("expedited_padrao", "EXPEDITED_PADRAO_INVENTADO"),
                          ("nocb_cpus", "NOCB_CPUS_AFIRMADAS_SEM_PROVA")):
        if des.get(campo) is not None:
            e.append(codigo)
    if des.get("etapas") != ETAPAS:
        e.append("ETAPAS_DIVERGENTES")
    if pode_medir_grace_period(False, False) or \
       pode_liberar_apos_grace_period(False, False, False):
        e.append("MEDIR_OU_LIBERAR_PERMITIDO_SEM_PROVA")

    # --- Limites: valor null, GP/callback nunca sem registro ---
    if not _sf(lim.get("grace_period_sem_registro_permitido")):
        e.append("GRACE_PERIOD_SEM_REGISTRO_PERMITIDO")
    if not _sf(lim.get("callback_sem_grace_period_permitido")):
        e.append("CALLBACK_SEM_GRACE_PERIOD_PERMITIDO")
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
    if comps and "ALEGAR_GRACE_PERIOD_MEDIDO_SEM_PROVA" not in cod:
        e.append("CROSS_GRACE_PERIOD_SEM_PROIBICAO")
    if comps and "ALEGAR_CONFIG_RCU_SEM_DEFCONFIG" not in cod:
        e.append("CROSS_CONFIG_SEM_PROIBICAO")
    if des.get("etapas") and \
       "EXECUTAR_CALLBACK_ANTES_DO_GRACE_PERIOD" not in cod:
        e.append("CROSS_CALLBACK_SEM_PROIBICAO")
    if "medir_latencia_se_autorizado" in _lista(des, "etapas") and \
       "INVENTAR_LATENCIA_GRACE_PERIOD" not in cod:
        e.append("CROSS_LATENCIA_SEM_PROIBICAO")
    if limites and "IGNORAR_STALL_SEM_REGISTRO" not in cod:
        e.append("CROSS_STALL_SEM_PROIBICAO")
    if limites and "INVENTAR_TIMEOUT_STALL" not in cod:
        e.append("CROSS_TIMEOUT_SEM_PROIBICAO")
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
                      "grace_period_medido_alegado": False,
                      "presenca_alegada": False,
                      "pode_medir_grace_period":
                          pode_medir_grace_period(False, False),
                      "pode_liberar_apos_grace_period":
                          pode_liberar_apos_grace_period(False, False, False),
                      "erros": erros}, ensure_ascii=False))
    return 0 if not erros else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
