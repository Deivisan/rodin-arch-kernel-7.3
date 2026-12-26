#!/usr/bin/env python3
"""w8-73-checkpatch8: ratchet anti-regressao + waiver com expiracao.

Regra proposta (NAO vigente: baseline real ainda ausente na 7.3):
nenhum achado novo por fingerprint; melhoria (removido) e livre;
downgrade de severidade do mesmo achado nao conta como melhoria;
waiver so cobre WARNING/CHECK, com dono, justificativa, escopo de
path exato e expiracao; expirado, o achado volta a bloquear.
Baseline sintetica de teste nunca vira baseline real por declaracao.
"""
import datetime

from checkpatch8_fingerprint import (
    ORDEM_SEVERIDADE,
    chave_sem_severidade,
    fingerprint,
    fingerprint_valido,
    validar_achado,
)

WAIVER_CAMPOS = {
    "id", "fingerprint", "path", "severidade", "dono",
    "justificativa", "expira_em",
}
MAX_WAIVER_DIAS = 90


def _indexar(achados, rotulo, erros):
    indice = {}
    if not isinstance(achados, list):
        erros.append(f"{rotulo}_NAO_LISTA")
        return indice
    for achado in achados:
        codigos = validar_achado(achado)
        if codigos:
            erros.extend(f"{rotulo}:{c}" for c in codigos)
            continue
        fp = fingerprint(achado)
        if fp in indice:
            # duplicado infla/defla contagem: fail-closed, nao deduplicar calado
            erros.append(f"{rotulo}:FINGERPRINT_DUPLICADO")
        indice[fp] = achado
    return indice


def _validar_waivers(waivers, novos, data_ref, erros):
    """Retorna fingerprints validamente cobertos por waiver."""
    cobertos = set()
    if not isinstance(waivers, list):
        erros.append("WAIVERS_NAO_LISTA")
        return cobertos
    vistos = set()
    for waiver in waivers:
        if not isinstance(waiver, dict) or set(waiver) != WAIVER_CAMPOS:
            erros.append("WAIVER_CAMPOS")
            continue
        valido = True
        wid = waiver.get("id")
        if not isinstance(wid, str) or not wid.strip() or wid in vistos:
            erros.append("WAIVER_ID_INVALIDO_OU_DUPLICADO"); valido = False
        vistos.add(wid)
        fp = waiver.get("fingerprint")
        if not fingerprint_valido(fp):
            erros.append("WAIVER_FINGERPRINT_INVALIDO")
            continue
        if waiver.get("severidade") == "ERROR":
            erros.append("WAIVER_ERROR_NAO_WAIVAVEL"); valido = False
        elif waiver.get("severidade") not in ("WARNING", "CHECK"):
            erros.append("WAIVER_SEVERIDADE_INVALIDA"); valido = False
        for campo in ("dono", "justificativa"):
            valor = waiver.get(campo)
            if not isinstance(valor, str) or not valor.strip():
                erros.append(f"WAIVER_SEM_{campo.upper()}"); valido = False
        path = waiver.get("path")
        if not isinstance(path, str) or not path.strip():
            erros.append("WAIVER_PATH_VAZIO"); valido = False
        elif "*" in path or "?" in path or path.startswith("/"):
            erros.append("WAIVER_ESCOPO_GLOB_OU_ABSOLUTO"); valido = False
        try:
            expira = datetime.date.fromisoformat(waiver.get("expira_em") or "")
        except ValueError:
            erros.append("WAIVER_EXPIRACAO_INVALIDA")
            continue
        if data_ref is not None:
            if expira < data_ref:
                erros.append("WAIVER_EXPIRADO"); valido = False
            elif (expira - data_ref).days > MAX_WAIVER_DIAS:
                erros.append("WAIVER_PRAZO_ACIMA_DO_TETO"); valido = False
        alvo = novos.get(fp)
        if alvo is None:
            erros.append("WAIVER_ORFAO_SEM_ACHADO_NOVO")
            continue
        if alvo.get("path") != path or alvo.get("severidade") != waiver.get("severidade"):
            erros.append("WAIVER_ESCOPO_NAO_CONFERE_ACHADO")
            continue
        if valido:
            cobertos.add(fp)
    return cobertos


def avaliar_ratchet(claim):
    """Avalia cenario candidato; lista vazia = sem regressao (sintetico)."""
    e = []
    if not isinstance(claim, dict):
        return ["CLAIM_NAO_OBJETO"]
    if claim.get("authorizes") is not False:
        e.append("AUTHORIZES_NAO_FALSE")
    if type(claim.get("hw")) is not int or claim.get("hw") != 0:
        e.append("HW_NAO_ZERO")
    if claim.get("status") != "NAO-FLASHABLE":
        e.append("SEM_ROTULO_NAO_FLASHABLE")
    if claim.get("lane") != "w8-73-checkpatch8" or claim.get("kernel") != "7.3":
        e.append("LANE_OU_KERNEL_DIVERGENTE")
    if claim.get("auto_atualiza_baseline") is not False:
        e.append("AUTO_UPDATE_BASELINE_PROIBIDO")
    estado = claim.get("baseline_estado")
    if estado == "ausente":
        # sem baseline coletada, ratchet nao aplicavel: alegar zero/pass falha
        e.append("BASELINE_AUSENTE_RATCHET_NAO_APLICAVEL")
        if claim.get("baseline") is not None:
            e.append("BASELINE_AUSENTE_COM_CONTEUDO")
        return sorted(set(e))
    if estado != "sintetica_para_teste":
        e.append("BASELINE_ESTADO_DESCONHECIDO")
        return sorted(set(e))
    if claim.get("alega_baseline_real") is not False:
        e.append("BASELINE_SINTETICA_COMO_REAL")
    try:
        data_ref = datetime.date.fromisoformat(claim.get("data_referencia") or "")
    except ValueError:
        data_ref = None
        e.append("DATA_REFERENCIA_INVALIDA")
    base = _indexar(claim.get("baseline"), "BASELINE", e)
    atual = _indexar(claim.get("atual"), "ATUAL", e)
    declarada = claim.get("contagem_atual_declarada")
    if declarada is not None and (type(declarada) is not int or declarada != len(atual)):
        e.append("CONTAGEM_DECLARADA_DIVERGE")
    # downgrade: mesma chave sem severidade, severidade menor no atual
    base_por_chave = {chave_sem_severidade(a): a for a in base.values()}
    for achado in atual.values():
        anterior = base_por_chave.get(chave_sem_severidade(achado))
        if anterior and (
            ORDEM_SEVERIDADE[achado["severidade"]]
            < ORDEM_SEVERIDADE[anterior["severidade"]]
        ):
            e.append("DOWNGRADE_ESCONDE_ACHADO")
    novos = {fp: a for fp, a in atual.items() if fp not in base}
    cobertos = _validar_waivers(claim.get("waivers"), novos, data_ref, e)
    for fp, achado in novos.items():
        if fp not in cobertos:
            e.append(f"NOVO_ACHADO_{achado['severidade']}")
    return sorted(set(e))
