"""Modelo w13: desenho da maquina/transacao do ratchet, contagens null.

Nada aqui coleta baseline, prova invariante ou autoriza qualquer
coisa: estado AUSENTE, vigente=false, authorizes=false, hw=0.
"""
import json
import pathlib

from checkpatch13_transicoes import validar_transicoes

SEVERIDADES = ("ERROR", "WARNING", "CHECK")
DOCS = {"estados": "estados-transicoes.json",
        "transacao": "transacao-atualizacao.json",
        "invariantes": "invariantes-monotonicidade.json"}


def _comum(doc, erros):
    if not isinstance(doc, dict):
        return erros + ["DOC_INVALIDO"]
    if doc.get("lane") != "w13-73-checkpatch13":
        erros.append("LANE_DIVERGENTE")
    if doc.get("kernel") != "7.3":
        erros.append("KERNEL_DIVERGENTE")
    if doc.get("rotulo") != "NAO-FLASHABLE":
        erros.append("ROTULO_AUSENTE")
    if doc.get("authorizes") is not False:
        erros.append("AUTHORIZES_NAO_FALSE")
    for campo in ("hw", "prova_hw"):
        v = doc.get(campo)
        if isinstance(v, bool) or not isinstance(v, int) or v != 0:
            erros.append("HW_NAO_ZERO")
    if doc.get("vigente") is not False:
        erros.append("VIGENTE_INVENTADO")
    cont = doc.get("contagens")
    if not isinstance(cont, dict) or set(cont) != set(SEVERIDADES):
        erros.append("CONTAGENS_INVALIDAS")
    elif any(v is not None for v in cont.values()):
        # Zero incluido: sem coleta, contagem e null, nunca 0.
        erros.append("CONTAGEM_NAO_NULL")
    return erros


def validar_bundle(bundle):
    if not isinstance(bundle, dict) or set(bundle) != set(DOCS):
        return ["BUNDLE_INVALIDO"]
    erros = []
    for doc in bundle.values():
        _comum(doc, erros)
    est, tra, inv = bundle["estados"], bundle["transacao"], bundle["invariantes"]
    if isinstance(est, dict):
        erros += validar_transicoes(est)
    if isinstance(tra, dict):
        # Cross: AUSENTE => nenhuma transacao em curso nem hash algum.
        if tra.get("fase_atual") != "NENHUMA":
            erros.append("FASE_COM_BASELINE_AUSENTE")
        if tra.get("fases") != ["PREPARAR", "VALIDAR", "REVISAR",
                                "CONFIRMAR", "REVERTER"]:
            erros.append("FASES_DIVERGENTES")
        cas = tra.get("cas") or {}
        if cas.get("obrigatorio") is not True:
            erros.append("CAS_NAO_OBRIGATORIO")
        if cas.get("implementado") is not False:
            erros.append("CAS_IMPLEMENTADO_INVENTADO")
        if cas.get("expected_prev_hash") is not None or \
                cas.get("novo_hash") is not None:
            erros.append("HASH_INVENTADO")
        idem = tra.get("idempotencia") or {}
        if idem.get("implementada") is not False or \
                idem.get("replay_sem_efeito") is not True:
            erros.append("IDEMPOTENCIA_INVENTADA")
        atom = tra.get("atomicidade") or {}
        if atom.get("provada") is not False or \
                atom.get("parcial_visivel") is not False:
            erros.append("ATOMICIDADE_INVENTADA")
        if tra.get("auto_update_ci") is not False:
            erros.append("AUTO_UPDATE_CI")
        for campo in ("exige_log", "exige_revisao_independente",
                      "rollback_exige_log"):
            if tra.get(campo) is not True:
                erros.append("TRANSACAO_SEM_GUARDA")
    if isinstance(inv, dict):
        mono = inv.get("monotonicidade") or {}
        if mono.get("vigente") is not False:
            erros.append("MONOTONICIDADE_VIGENTE_INVENTADA")
        delta = mono.get("delta_maximo_por_severidade") or {}
        if set(delta) != set(SEVERIDADES) or any(
                isinstance(v, bool) or v != 0 for v in delta.values()):
            erros.append("DELTA_NAO_ZERO")
        if mono.get("downgrade_severidade_e_melhoria") is not False:
            erros.append("DOWNGRADE_COMO_MELHORIA")
        lista = inv.get("invariantes")
        if not isinstance(lista, list) or len(lista) < 8:
            erros.append("INVARIANTES_INSUFICIENTES")
        else:
            ids = [i.get("id") for i in lista if isinstance(i, dict)]
            if len(ids) != len(set(ids)) or len(ids) != len(lista):
                erros.append("INVARIANTE_DUPLICADA")
            for i in lista:
                if not isinstance(i, dict):
                    continue
                if i.get("provada") is not False:
                    erros.append("INVARIANTE_PROVADA_INVENTADA")
                if not str(i.get("texto") or "").strip() or \
                        not str(i.get("obrigacao") or "").strip():
                    erros.append("INVARIANTE_VAZIA")
    return sorted(set(erros))


def carregar_bundle(diretorio):
    base = pathlib.Path(diretorio)
    return {chave: json.loads((base / nome).read_text(encoding="utf-8"))
            for chave, nome in DOCS.items()}
