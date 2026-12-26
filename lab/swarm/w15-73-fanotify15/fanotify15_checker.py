#!/usr/bin/env python3
"""Checker fail-closed w15-73-fanotify15 (offline, stdlib, multi-doc).

fanotify/inotify apenas como matriz + desenho de ciclo de watcher:
presenca/config no rodin null, nenhum watcher/mark/grupo/instancia/fd
alegado, limites sysctl null, overflow nunca silencioso, resposta de
permissao padrao nunca inventada. PASS = docs coerentes e ainda
NO_GO_FANOTIFY15/NAO-FLASHABLE, prova_hw=0, authorizes_*=false.
Uso: fanotify15_checker.py [--fixture fixtures/x.json] (0/1/2)
"""
import copy, json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from fanotify15_modelo import (ACOES_PROIBIDAS, ETAPAS, KERNEL, LANE,
                               LIMITES, MECANISMOS, PROIBIDAS,
                               PROIBIDO_NOTAS, ROTULO, SOC, VEREDITO,
                               pode_criar_watcher)

FILES = {"matriz": "matriz.json", "desenho": "desenho-watcher.json",
         "limites": "limites.json", "proibicoes": "proibicoes.json"}
BASE = {"lane", "kernel", "soc", "rotulo", "veredito", "prova_hw",
        "flashable", "authorizes_flash", "authorizes_probe",
        "authorizes_write", "watcher_alegado", "presenca_alegada",
        "notas"}
EXTRA = {"matriz": {"config_fanotify_rodin", "config_inotify_user_rodin",
                    "config_dnotify_rodin",
                    "config_fanotify_access_permissions_rodin",
                    "mecanismos"},
         "desenho": {"watcher_criado_rodin", "marks_adicionados_rodin",
                     "grupo_fanotify_rodin", "instancia_inotify_rodin",
                     "fd_rodin", "escopo_selecionado",
                     "eventos_selecionados", "resposta_permissao_padrao",
                     "timeout_permissao_ms", "etapas"},
         "limites": {"overflow_silencioso_permitido",
                     "perda_evento_sem_registro_permitida", "limites"},
         "proibicoes": {"proibidas", "acoes_proibidas"}}
CONFIGS = [("config_fanotify_rodin", "CONFIG_FANOTIFY_AFIRMADA_SEM_DEFCONFIG"),
           ("config_inotify_user_rodin",
            "CONFIG_INOTIFY_AFIRMADA_SEM_DEFCONFIG"),
           ("config_dnotify_rodin", "CONFIG_DNOTIFY_AFIRMADA_SEM_DEFCONFIG"),
           ("config_fanotify_access_permissions_rodin",
            "CONFIG_PERMISSOES_AFIRMADA_SEM_DEFCONFIG")]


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
        if not _sf(doc.get("watcher_alegado")):
            e.append("WATCHER_ALEGADO_SEM_PROVA")
        if not _sf(doc.get("presenca_alegada")):
            e.append("PRESENCA_ALEGADA_SEM_PROVA")
        notas = doc.get("notas")
        if not isinstance(notas, str) or not notas.strip() or \
           any(p in notas for p in PROIBIDO_NOTAS):
            e.append("CONTRABANDO_TEXTO_LIVRE")

    mat, des, lim, pro = (bundle["matriz"], bundle["desenho"],
                          bundle["limites"], bundle["proibicoes"])

    # --- Matriz: config/presenca null, nenhum watcher/mark afirmado ---
    for campo, codigo in CONFIGS:
        if mat.get(campo) is not None:
            e.append(codigo)
    mecs = _lista(mat, "mecanismos")
    if [(m.get("codigo"), m.get("papel"), m.get("suporta_permissao_desenho"))
            for m in mecs if isinstance(m, dict)] != MECANISMOS \
       or len(mecs) != len(MECANISMOS):
        e.append("MECANISMOS_DIVERGENTES")
    for m in mecs:
        if not isinstance(m, dict) or set(m) != {
                "codigo", "papel", "suporta_permissao_desenho",
                "presente_rodin", "provado_rodin", "watchers_rodin",
                "marks_rodin"}:
            e.append("MECANISMO_CAMPO_INVALIDO"); continue
        if m["presente_rodin"] is not None:
            e.append("MECANISMO_PRESENTE_AFIRMADO_SEM_PROVA")
        if not _sf(m["provado_rodin"]):
            e.append("MECANISMO_PROVADO_SEM_HW")
        if m["watchers_rodin"] is not None:
            e.append("WATCHERS_AFIRMADOS_SEM_PROVA")
        if m["marks_rodin"] is not None:
            e.append("MARKS_AFIRMADOS_SEM_PROVA")

    # --- Desenho: ciclo desenhado, nada criado/adicionado no rodin ---
    if not _sf(des.get("watcher_criado_rodin")):
        e.append("WATCHER_CRIADO_ALEGADO_SEM_PROVA")
    if not _sf(des.get("marks_adicionados_rodin")):
        e.append("MARKS_ADICIONADOS_ALEGADO_SEM_PROVA")
    for campo, codigo in (("grupo_fanotify_rodin", "GRUPO_AFIRMADO_SEM_PROVA"),
                          ("instancia_inotify_rodin",
                           "INSTANCIA_AFIRMADA_SEM_PROVA"),
                          ("fd_rodin", "FD_AFIRMADO_SEM_PROVA"),
                          ("escopo_selecionado",
                           "ESCOPO_SELECIONADO_SEM_PROVA"),
                          ("eventos_selecionados",
                           "EVENTOS_SELECIONADOS_SEM_PROVA"),
                          ("resposta_permissao_padrao",
                           "RESPOSTA_PERMISSAO_PADRAO_INVENTADA"),
                          ("timeout_permissao_ms",
                           "TIMEOUT_PERMISSAO_INVENTADO")):
        if des.get(campo) is not None:
            e.append(codigo)
    if des.get("etapas") != ETAPAS:
        e.append("ETAPAS_DIVERGENTES")
    if pode_criar_watcher(False, False):
        e.append("CRIAR_WATCHER_PERMITIDO_SEM_PROVA")

    # --- Limites: valor null, overflow/perda nunca silenciosos ---
    if not _sf(lim.get("overflow_silencioso_permitido")):
        e.append("OVERFLOW_SILENCIOSO_PERMITIDO")
    if not _sf(lim.get("perda_evento_sem_registro_permitida")):
        e.append("PERDA_EVENTO_SEM_REGISTRO")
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
    if mecs and "ALEGAR_WATCHER_ATIVO_SEM_PROVA" not in cod:
        e.append("CROSS_WATCHER_SEM_PROIBICAO")
    if mecs and "ALEGAR_CONFIG_NOTIFY_SEM_DEFCONFIG" not in cod:
        e.append("CROSS_CONFIG_SEM_PROIBICAO")
    if des.get("etapas") and \
       "CRIAR_WATCHER_NO_APARELHO_SEM_AUTORIZACAO" not in cod:
        e.append("CROSS_CRIAR_WATCHER_SEM_PROIBICAO")
    if limites and "IGNORAR_OVERFLOW_FILA" not in cod:
        e.append("CROSS_OVERFLOW_SEM_PROIBICAO")
    if limites and "INVENTAR_LIMITE_SYSCTL" not in cod:
        e.append("CROSS_LIMITE_SEM_PROIBICAO")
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
                      "watcher_alegado": False,
                      "presenca_alegada": False,
                      "pode_criar_watcher": pode_criar_watcher(False, False),
                      "erros": erros}, ensure_ascii=False))
    return 0 if not erros else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
