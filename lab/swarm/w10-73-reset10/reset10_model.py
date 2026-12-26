"""reset10: desenho de temporizacao assert/deassert (MT6899, kernel 7.3).

Eixo NOVO vs reset/reset2/reset3 (inventario/id, bordas/batch/DTS,
matriz/ordem entre controllers): aqui e a TEMPORIZACAO do pulso por
reset (assert -> hold -> deassert -> settle -> poll), rollback parcial
quando a sequencia falha no meio e refcount de reset compartilhado.
Somente desenho offline: nunca executar assert/deassert em HW.
NAO-FLASHABLE, HW=0, authorizes=false sempre.
"""
from __future__ import annotations

# Fases ordenadas do pulso de um reset (desenho, nao fato vendor).
FASES = ["clock_on", "assert", "hold", "deassert", "settle", "poll", "probe"]
# Shutdown e o espelho: assert com clock ligado, clock so desliga depois.
FASES_SHUTDOWN = ["quiesce", "assert", "clock_off"]


def _erro(erros, codigo, detalhe=""):
    erros.append(f"{codigo}:{detalhe}" if detalhe else codigo)


def validar_plano(plano):
    """Retorna lista de erros (vazia = desenho aceito, nunca autoriza HW)."""
    e = []
    if not isinstance(plano, dict):
        return ["plano_nao_dict"]
    meta = plano.get("meta", {})
    if meta.get("nao_flashable") is not True:
        _erro(e, "meta_nao_flashable")
    if meta.get("hw_percent") != 0:
        _erro(e, "meta_hw_nao_zero")
    if meta.get("authorizes") is not False:
        _erro(e, "meta_authorizes")
    if plano.get("executar") is True or plano.get("modo") == "executar":
        _erro(e, "execucao_proibida")  # desenho nunca executa

    resets = plano.get("resets")
    if not isinstance(resets, list) or not resets:
        return e + ["resets_ausentes"]
    nomes = []
    for r in resets:
        if not isinstance(r, dict) or not r.get("nome"):
            _erro(e, "reset_sem_nome")
            continue
        nomes.append(r["nome"])
        # Duracao numerica (hold/settle) exige fonte; sem fonte so
        # simbolico (null) + gate aberto declarado.
        for campo in ("hold_us", "settle_us"):
            v = r.get(campo)
            if isinstance(v, bool) or (v is not None and not isinstance(v, (int, float))):
                _erro(e, "duracao_tipo", f"{r['nome']}.{campo}")
            elif v is not None and v <= 0:
                _erro(e, "duracao_nao_positiva", f"{r['nome']}.{campo}")
            elif v is not None and not r.get("fonte_temporizacao"):
                _erro(e, "duracao_sem_fonte", f"{r['nome']}.{campo}")
            elif v is None and not r.get("gate_temporizacao"):
                _erro(e, "duracao_simbolica_sem_gate", f"{r['nome']}.{campo}")
        if r.get("obrigatorio") is True and r.get("presente") is False \
                and r.get("ausencia_ignorada") is True:
            _erro(e, "obrigatorio_ausente_ignorado", r["nome"])
        if r.get("obrigatorio") is False and r.get("presente") is False \
                and r.get("ausencia_fatal") is True:
            _erro(e, "opcional_ausente_fatal", r["nome"])
        # Pulso atomico (reset_control_reset) nao serve p/ compartilhado:
        # derrubaria o outro consumidor sem refcount.
        if r.get("modo") == "pulso" and r.get("compartilhado") is True:
            _erro(e, "pulso_em_compartilhado", r["nome"])
    if len(set(nomes)) != len(nomes):
        _erro(e, "reset_duplicado")

    passos = plano.get("passos")
    if not isinstance(passos, list) or not passos:
        return e + ["passos_ausentes"]

    estado = {n: "inicial" for n in nomes}   # inicial|asserted|deasserted|settled
    refcount = {r["nome"]: r.get("refcount_inicial", 1) for r in resets if r.get("nome")}
    compartilhado = {r["nome"]: r.get("compartilhado") is True for r in resets if r.get("nome")}
    ordem_deassert = []
    falhou_em = plano.get("falha_injetada_em")  # indice de passo ou None
    rollback = plano.get("rollback") or []
    probe_feito = False

    for i, p in enumerate(passos):
        if not isinstance(p, dict):
            _erro(e, "passo_nao_dict", str(i))
            continue
        acao, alvo = p.get("acao"), p.get("reset")
        if acao in ("assert", "deassert", "hold", "settle", "poll") and alvo not in estado:
            _erro(e, "passo_reset_desconhecido", f"{i}:{alvo}")
            continue
        if acao == "assert":
            if estado[alvo] == "asserted":
                _erro(e, "assert_duplo", alvo)
            if p.get("clock") == "off":
                _erro(e, "assert_sem_clock", alvo)  # assert exige clock_on antes
            estado[alvo] = "asserted"
        elif acao == "hold":
            if estado[alvo] != "asserted":
                _erro(e, "hold_sem_assert", alvo)
        elif acao == "deassert":
            if estado[alvo] != "asserted":
                _erro(e, "deassert_sem_assert", alvo)
            if compartilhado.get(alvo) and refcount.get(alvo, 1) > 1 \
                    and p.get("forcar") is True:
                _erro(e, "deassert_compartilhado_refcount", alvo)
            estado[alvo] = "deasserted"
            ordem_deassert.append(alvo)
        elif acao == "settle":
            if estado[alvo] != "deasserted":
                _erro(e, "settle_sem_deassert", alvo)
            estado[alvo] = "settled"
        elif acao == "poll":
            if estado[alvo] != "settled":
                _erro(e, "poll_antes_settle", alvo)
            if p.get("resultado") == "asserted" and p.get("ignorar") is True:
                _erro(e, "poll_asserted_ignorado", alvo)
        elif acao == "probe":
            probe_feito = True
            if any(estado[n] != "settled" for n in nomes
                   if next(r for r in resets if r["nome"] == n).get("presente") is not False):
                _erro(e, "probe_antes_settle_completo")
        elif acao == "clock_off":
            if any(estado[n] == "deasserted" for n in nomes):
                _erro(e, "clock_off_antes_settle")
        else:
            _erro(e, "acao_desconhecida", f"{i}:{acao}")

    # Deassert segue a ordem declarada de resets[] (reset-names).
    esperado = [n for n in nomes if n in ordem_deassert]
    if ordem_deassert != esperado:
        _erro(e, "deassert_fora_ordem", ",".join(ordem_deassert))

    # Rollback: se ha falha injetada apos >=1 deassert, rollback e
    # obrigatorio, re-assert LIFO dos ja deassertados e sem probe.
    if falhou_em is not None:
        ja = []
        for p in passos[:falhou_em]:
            if isinstance(p, dict) and p.get("acao") == "deassert":
                ja.append(p.get("reset"))
        if ja and not rollback:
            _erro(e, "rollback_ausente")
        elif ja:
            seq = [p.get("reset") for p in rollback
                   if isinstance(p, dict) and p.get("acao") == "assert"]
            if seq != list(reversed(ja)):
                _erro(e, "rollback_nao_lifo", ",".join(map(str, seq)))
        if probe_feito and plano.get("probe_apos_falha") is True:
            _erro(e, "probe_apos_falha")

    # Cleanup (devm) espelha aquisicao: LIFO estrito.
    aquisicao = plano.get("aquisicao") or []
    cleanup = plano.get("cleanup") or []
    if aquisicao and cleanup != list(reversed(aquisicao)):
        _erro(e, "cleanup_nao_lifo")
    return e
