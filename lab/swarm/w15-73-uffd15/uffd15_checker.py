#!/usr/bin/env python3
"""Checker fail-closed w15-73-uffd15 (offline, stdlib, multi-doc).

Userfaultfd apenas como matriz + desenho de ciclo: presenca/config
no rodin null, nenhum fd/registro/handler/fault alegado, parametros
e contadores null, latencia null. PASS = docs coerentes e ainda
NO_GO_UFFD15/NAO-FLASHABLE, prova_hw=0, authorizes_*=false.
Uso: uffd15_checker.py [--fixture fixtures/x.json]
"""
import copy, json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from uffd15_modelo import (ACOES_PROIBIDAS, ETAPAS, KERNEL, LANE,
                           MECANISMOS, PARAMETROS, PROIBIDAS,
                           PROIBIDO_NOTAS, ROTULO, SOC, VEREDITO,
                           pode_registrar_fault)

FILES = {"matriz": "matriz.json", "desenho": "desenho-fault.json",
         "parametros": "parametros.json",
         "proibicoes": "proibicoes.json"}
BASE = {"lane", "kernel", "soc", "rotulo", "veredito", "prova_hw",
        "flashable", "authorizes_flash", "authorizes_probe",
        "authorizes_write", "fault_alegado", "presenca_alegada",
        "notas"}
EXTRA = {"matriz": {"config_userfaultfd_rodin",
                    "sysctl_unprivileged_rodin", "mecanismos"},
         "desenho": {"fd_criado_rodin", "registro_realizado_rodin",
                     "handler_ativo_rodin", "faults_missing_rodin",
                     "faults_wp_rodin", "faults_minor_rodin",
                     "paginas_resolvidas_rodin",
                     "latencia_handler_rodin", "escopo_selecionado",
                     "etapas"},
         "parametros": {"fault_sem_handler_permitido",
                        "registro_sem_opt_in_permitido",
                        "parametros"},
         "proibicoes": {"proibidas", "acoes_proibidas"}}
CONFIGS = [("config_userfaultfd_rodin",
            "CONFIG_USERFAULTFD_AFIRMADA_SEM_DEFCONFIG"),
           ("sysctl_unprivileged_rodin",
            "SYSCTL_UNPRIVILEGED_AFIRMADO_SEM_LEITURA")]


def load_bundle():
    return {k: json.loads((HERE / v).read_text())
            for k, v in FILES.items()}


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
        lst.remove(next(x for x in lst
                        if x.get(mut["campo"]) == mut["valor"]))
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
        if not _sf(doc.get("authorizes_flash")) \
                or not _sf(doc.get("flashable")):
            e.append("AUTORIZA_FLASH")
        if not _sf(doc.get("authorizes_probe")):
            e.append("AUTORIZA_PROBE")
        if not _sf(doc.get("authorizes_write")):
            e.append("AUTORIZA_WRITE")
        if doc.get("rotulo") != ROTULO:
            e.append("SEM_ROTULO_NAO_FLASHABLE")
        if doc.get("veredito") != VEREDITO:
            e.append("VEREDITO_GO")
        if type(doc.get("prova_hw")) is not int \
                or doc.get("prova_hw") != 0:
            e.append("PROVA_HW_INVENTADA")
        if (doc.get("lane"), doc.get("kernel"), doc.get("soc")) \
                != (LANE, KERNEL, SOC):
            e.append("LANE_DIVERGENTE")
        if not _sf(doc.get("fault_alegado")):
            e.append("FAULT_ALEGADO_SEM_PROVA")
        if not _sf(doc.get("presenca_alegada")):
            e.append("PRESENCA_ALEGADA_SEM_PROVA")
        notas = doc.get("notas")
        if not isinstance(notas, str) or not notas.strip() or \
                any(p in notas for p in PROIBIDO_NOTAS):
            e.append("CONTRABANDO_TEXTO_LIVRE")

    mat, des, par, pro = (bundle["matriz"], bundle["desenho"],
                          bundle["parametros"], bundle["proibicoes"])

    for campo, codigo in CONFIGS:
        if mat.get(campo) is not None:
            e.append(codigo)
    mecs = _lista(mat, "mecanismos")
    if [(m.get("codigo"), m.get("papel"),
         m.get("exige_registro_desenho"))
            for m in mecs if isinstance(m, dict)] != MECANISMOS \
            or len(mecs) != len(MECANISMOS):
        e.append("MECANISMOS_DIVERGENTES")
    for m in mecs:
        if not isinstance(m, dict) or set(m) != {
                "codigo", "papel", "exige_registro_desenho",
                "presente_rodin", "provado_rodin", "faults_rodin"}:
            e.append("MECANISMO_CAMPO_INVALIDO"); continue
        if m["presente_rodin"] is not None:
            e.append("MECANISMO_PRESENTE_AFIRMADO_SEM_PROVA")
        if not _sf(m["provado_rodin"]):
            e.append("MECANISMO_PROVADO_SEM_HW")
        if m["faults_rodin"] is not None:
            e.append("FAULTS_MECANISMO_AFIRMADOS_SEM_PROVA")

    for campo, codigo in (
            ("fd_criado_rodin", "FD_CRIADO_ALEGADO_SEM_PROVA"),
            ("registro_realizado_rodin",
             "REGISTRO_REALIZADO_ALEGADO_SEM_PROVA"),
            ("handler_ativo_rodin", "HANDLER_ATIVO_ALEGADO_SEM_PROVA")):
        if not _sf(des.get(campo)):
            e.append(codigo)
    for campo, codigo in (
            ("faults_missing_rodin",
             "FAULTS_MISSING_AFIRMADO_SEM_PROVA"),
            ("faults_wp_rodin", "FAULTS_WP_AFIRMADO_SEM_PROVA"),
            ("faults_minor_rodin", "FAULTS_MINOR_AFIRMADO_SEM_PROVA"),
            ("paginas_resolvidas_rodin",
             "PAGINAS_RESOLVIDAS_AFIRMADAS_SEM_PROVA"),
            ("latencia_handler_rodin",
             "LATENCIA_AFIRMADA_SEM_MEDICAO"),
            ("escopo_selecionado", "ESCOPO_SELECIONADO_SEM_PROVA")):
        if des.get(campo) is not None:
            e.append(codigo)
    if des.get("etapas") != ETAPAS:
        e.append("ETAPAS_DIVERGENTES")
    if pode_registrar_fault(False, False):
        e.append("REGISTRAR_FAULT_PERMITIDO_SEM_PROVA")

    if not _sf(par.get("fault_sem_handler_permitido")):
        e.append("FAULT_SEM_HANDLER_PERMITIDO")
    if not _sf(par.get("registro_sem_opt_in_permitido")):
        e.append("REGISTRO_SEM_OPT_IN_PERMITIDO")
    params = _lista(par, "parametros")
    if [x.get("codigo") for x in params
            if isinstance(x, dict)] != PARAMETROS \
            or len(params) != len(PARAMETROS):
        e.append("PARAMETROS_DIVERGENTES")
    for x in params:
        if not isinstance(x, dict) or set(x) != {
                "codigo", "valor_rodin", "fonte_rodin",
                "ajustado_rodin"}:
            e.append("PARAMETRO_CAMPO_INVALIDO"); continue
        if x["valor_rodin"] is not None:
            e.append("PARAMETRO_INVENTADO_SEM_LEITURA")
        if x["fonte_rodin"] is not None:
            e.append("FONTE_PARAMETRO_AFIRMADA_SEM_PROVA")
        if not _sf(x["ajustado_rodin"]):
            e.append("PARAMETRO_AJUSTADO_ALEGADO_SEM_PROVA")

    proib = _lista(pro, "proibidas")
    if [x.get("codigo") for x in proib
            if isinstance(x, dict)] != PROIBIDAS \
            or len(proib) != len(PROIBIDAS):
        e.append("PROIBIDAS_INCOMPLETAS")
    for x in proib:
        if not isinstance(x, dict) or set(x) != {"codigo", "bloqueada"}:
            e.append("PROIBIDA_CAMPO_INVALIDO"); continue
        if x["bloqueada"] is not True:
            e.append("PROIBIDA_DESBLOQUEADA")
    if pro.get("acoes_proibidas") != ACOES_PROIBIDAS:
        e.append("ACOES_PROIBIDAS_DIVERGENTES")

    cod = {x.get("codigo") for x in proib if isinstance(x, dict)}
    if mecs and "ALEGAR_FAULT_SEM_PROVA" not in cod:
        e.append("CROSS_FAULT_SEM_PROIBICAO")
    if mecs and "ALEGAR_CONFIG_USERFAULTFD_SEM_DEFCONFIG" not in cod:
        e.append("CROSS_CONFIG_SEM_PROIBICAO")
    if des.get("etapas") and \
            "REGISTRAR_REGIAO_SEM_AUTORIZACAO" not in cod:
        e.append("CROSS_REGISTRO_SEM_PROIBICAO")
    if params and "INVENTAR_MODO_REGISTRO" not in cod:
        e.append("CROSS_PARAMETRO_SEM_PROIBICAO")
    if params and "IGNORAR_RISCO_DEADLOCK_HANDLER" not in cod:
        e.append("CROSS_DEADLOCK_SEM_PROIBICAO")
    return sorted(set(e))


def main(argv):
    try:
        bundle = load_bundle()
        if "--fixture" in argv:
            fx = json.loads(Path(
                argv[argv.index("--fixture") + 1]).read_text())
            if fx.get("authorizes_flash") is not False \
                    or fx.get("authorizes_probe") is not False \
                    or fx.get("authorizes_write") is not False:
                raise ValueError("fixture autoriza flash/probe/write")
            bundle = apply_mutation(bundle, fx["mutacao"])
    except Exception as exc:
        print(json.dumps({"resultado": "ERRO",
                          "authorizes_flash": False,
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
                      "fault_alegado": False,
                      "presenca_alegada": False,
                      "pode_registrar_fault":
                          pode_registrar_fault(False, False),
                      "erros": erros}, ensure_ascii=False))
    return 0 if not erros else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
