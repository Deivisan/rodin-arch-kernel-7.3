"""counter10: desenho do Counter subsystem (MT6899, kernel 7.3).

Eixo NOVO: nao ha lane counter/encoder anterior no repo (encoder do
vpu e codec de video; contadores do net sao estatistica). Aqui e o
Counter subsystem generico (drivers/counter): sinal -> sinapse ->
count, funcao de contagem (pulso/direcao/quadratura), teto/piso,
eventos e pareamento enable/disable. Presenca no MT6899 = null
(desconhecida): nenhum compatible/bloco/GPIO/valor de leitura e
afirmado. Somente desenho offline. NAO-FLASHABLE, HW=0,
authorizes=false sempre.
"""
from __future__ import annotations

TIPOS_SINAL = {"quadrature_a", "quadrature_b", "pulse", "direction", "index"}
FUNCOES = {"increase", "decrease", "pulse_direction",
           "quadrature_x1", "quadrature_x2", "quadrature_x4"}
ACOES_SINAPSE = {"none", "rising_edge", "falling_edge", "both_edges"}
DIRECOES = {"forward", "backward"}
ACOES_LIMITE = {"wrap", "saturate", "stop"}
TIPOS_EVENTO = {"overflow", "underflow", "threshold", "index"}
CAMPOS_TOPO = {"meta", "modo", "executar", "presenca", "compatible",
               "bloco", "sinais", "contadores", "passos",
               "aquisicao", "cleanup"}


def _e(erros, codigo, detalhe=""):
    erros.append(f"{codigo}:{detalhe}" if detalhe else codigo)


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def validar_plano(plano):
    """Lista de erros (vazia = desenho aceito, nunca autoriza HW)."""
    e = []
    if not isinstance(plano, dict):
        return ["plano_nao_dict"]
    for k in plano:
        if k not in CAMPOS_TOPO:
            _e(e, "campo_desconhecido", k)
    meta = plano.get("meta", {})
    if not isinstance(meta, dict) or meta.get("nao_flashable") is not True:
        _e(e, "meta_nao_flashable")
    if not isinstance(meta, dict) or meta.get("hw_percent") != 0:
        _e(e, "meta_hw_nao_zero")
    if not isinstance(meta, dict) or meta.get("authorizes") is not False:
        _e(e, "meta_authorizes")
    if plano.get("executar") is True or plano.get("modo") == "executar":
        _e(e, "execucao_proibida")
    # Presenca null: afirmar presenca/ausencia/compatible/bloco sem
    # fonte no MT6899 e invencao, nos dois sentidos.
    if plano.get("presenca") is not None:
        _e(e, "presenca_nao_null", repr(plano.get("presenca")))
    for campo in ("compatible", "bloco"):
        if plano.get(campo) is not None:
            _e(e, f"{campo}_inventado", repr(plano.get(campo)))

    sinais = plano.get("sinais")
    if not isinstance(sinais, list) or not sinais:
        return e + ["sinais_ausentes"]
    tipo_sinal, nomes_s = {}, []
    for s in sinais:
        if not isinstance(s, dict) or not s.get("nome"):
            _e(e, "sinal_sem_nome"); continue
        nomes_s.append(s["nome"]); tipo_sinal[s["nome"]] = s.get("tipo")
        if s.get("tipo") not in TIPOS_SINAL:
            _e(e, "tipo_sinal_desconhecido", f"{s['nome']}:{s.get('tipo')}")
        if s.get("gpio") is not None:
            _e(e, "gpio_inventado", s["nome"])  # presenca null: sem pino
    if len(set(nomes_s)) != len(nomes_s):
        _e(e, "sinal_duplicado")

    contadores = plano.get("contadores")
    if not isinstance(contadores, list) or not contadores:
        return e + ["contadores_ausentes"]
    nomes_c, canais, por_nome = [], [], {}
    for c in contadores:
        if not isinstance(c, dict) or not c.get("nome"):
            _e(e, "contador_sem_nome"); continue
        nome = c["nome"]; nomes_c.append(nome); por_nome[nome] = c
        canal = c.get("canal")
        if isinstance(canal, bool) or not isinstance(canal, int) or canal < 0:
            _e(e, "canal_invalido", nome)
        else:
            canais.append(canal)
        funcao = c.get("funcao")
        if funcao not in FUNCOES:
            _e(e, "funcao_desconhecida", f"{nome}:{funcao}")
        if c.get("direcao") not in DIRECOES:
            _e(e, "direcao_desconhecida", f"{nome}:{c.get('direcao')}")
        for campo in ("acao_teto", "acao_piso"):
            if c.get(campo) not in ACOES_LIMITE:
                _e(e, "acao_limite_desconhecida", f"{nome}.{campo}")
        # Limites numericos exigem fonte; sem fonte so null + gate.
        for campo in ("floor", "ceiling"):
            v = c.get(campo)
            if v is not None and not _num(v):
                _e(e, "limite_tipo", f"{nome}.{campo}")
            elif v is not None and not c.get("fonte_limites"):
                _e(e, "limite_sem_fonte", f"{nome}.{campo}")
            elif v is None and not c.get("gate_limites"):
                _e(e, "limite_simbolico_sem_gate", f"{nome}.{campo}")
        fl, ce = c.get("floor"), c.get("ceiling")
        if _num(fl) and _num(ce) and ce <= fl:
            _e(e, "ceiling_nao_maior_floor", nome)
        ini = c.get("valor_inicial")
        if ini is not None and not _num(ini):
            _e(e, "valor_inicial_tipo", nome)
        elif _num(ini) and _num(fl) and _num(ce) and not fl <= ini <= ce:
            _e(e, "valor_inicial_fora_limites", nome)
        # Sinapses: ligacao sinal->count com acao de borda.
        sinapses = c.get("sinapses")
        if not isinstance(sinapses, list) or not sinapses:
            _e(e, "sinapses_ausentes", nome); sinapses = []
        tipos_ligados = []
        for sn in sinapses:
            if not isinstance(sn, dict) or sn.get("sinal") not in tipo_sinal:
                _e(e, "sinapse_sinal_desconhecido",
                   f"{nome}:{sn.get('sinal') if isinstance(sn, dict) else sn}")
                continue
            tipos_ligados.append(tipo_sinal[sn["sinal"]])
            if sn.get("acao") not in ACOES_SINAPSE:
                _e(e, "acao_sinapse_desconhecida", f"{nome}:{sn.get('acao')}")
            if sn.get("acao") == "none" and funcao in FUNCOES:
                _e(e, "sinapse_none_com_funcao", f"{nome}:{sn['sinal']}")
        if isinstance(funcao, str) and funcao.startswith("quadrature"):
            # Quadratura exige par A+B distintos ligados ao count.
            if "quadrature_a" not in tipos_ligados or \
                    "quadrature_b" not in tipos_ligados:
                _e(e, "quadratura_sem_par_ab", nome)
        if funcao == "pulse_direction":
            if "pulse" not in tipos_ligados or "direction" not in tipos_ligados:
                _e(e, "pulse_direction_sem_sinais", nome)
        if funcao in ("increase", "decrease") and "pulse" not in tipos_ligados:
            _e(e, "pulso_sem_sinal_pulse", nome)
        # Preset: gatilho index exige sinal index; valor exige fonte
        # e tem de caber nos limites numericos, se existirem.
        preset = c.get("preset")
        if preset is not None:
            if not isinstance(preset, dict):
                _e(e, "preset_tipo", nome)
            else:
                if preset.get("gatilho") == "index" and \
                        "index" not in tipos_ligados:
                    _e(e, "preset_index_sem_sinal_index", nome)
                if preset.get("gatilho") not in ("index", "manual"):
                    _e(e, "preset_gatilho_desconhecido", nome)
                v = preset.get("valor")
                if v is not None and not c.get("fonte_preset"):
                    _e(e, "preset_sem_fonte", nome)
                if _num(v) and _num(fl) and _num(ce) and not fl <= v <= ce:
                    _e(e, "preset_fora_limites", nome)
        # Eventos: tipo conhecido, sem duplicar, limiar nos limites,
        # overflow/underflow nunca ignorados em silencio.
        eventos = c.get("eventos") or []
        if not isinstance(eventos, list):
            _e(e, "eventos_tipo", nome); eventos = []
        tipos_ev = []
        for ev in eventos:
            if not isinstance(ev, dict) or ev.get("tipo") not in TIPOS_EVENTO:
                _e(e, "evento_desconhecido", nome); continue
            tipos_ev.append(ev["tipo"])
            if ev["tipo"] in ("overflow", "underflow") and \
                    ev.get("ignorar") is True:
                _e(e, "evento_limite_ignorado", f"{nome}:{ev['tipo']}")
            lim = ev.get("limiar")
            if ev["tipo"] == "threshold" and lim is None and \
                    not ev.get("gate_limiar"):
                _e(e, "threshold_sem_limiar_nem_gate", nome)
            if _num(lim) and _num(fl) and _num(ce) and not fl <= lim <= ce:
                _e(e, "limiar_fora_limites", nome)
        if len(set(tipos_ev)) != len(tipos_ev):
            _e(e, "evento_duplicado", nome)
    if len(set(nomes_c)) != len(nomes_c):
        _e(e, "contador_duplicado")
    if len(set(canais)) != len(canais):
        _e(e, "canal_duplicado")

    passos = plano.get("passos")
    if not isinstance(passos, list) or not passos:
        return e + ["passos_ausentes"]
    sig_on, cnt_on, ev_on = set(), set(), set()
    for i, p in enumerate(passos):
        if not isinstance(p, dict):
            _e(e, "passo_nao_dict", str(i)); continue
        acao = p.get("acao")
        if acao in ("signal_enable", "signal_disable"):
            alvo = p.get("sinal")
            if alvo not in tipo_sinal:
                _e(e, "passo_sinal_desconhecido", f"{i}:{alvo}"); continue
            if acao == "signal_enable":
                if alvo in sig_on:
                    _e(e, "signal_enable_duplo", alvo)
                sig_on.add(alvo)
            else:
                if alvo not in sig_on:
                    _e(e, "signal_disable_sem_enable", alvo)
                # Nao desligar sinal com count ligado que o usa.
                for cn in cnt_on:
                    usados = [s.get("sinal") for s in
                              por_nome[cn].get("sinapses") or []
                              if isinstance(s, dict)]
                    if alvo in usados:
                        _e(e, "signal_disable_com_count_on", f"{alvo}:{cn}")
                sig_on.discard(alvo)
        elif acao in ("count_enable", "count_disable", "read",
                      "event_enable", "event_disable"):
            alvo = p.get("contador")
            if alvo not in por_nome:
                _e(e, "passo_contador_desconhecido", f"{i}:{alvo}"); continue
            if acao == "count_enable":
                if alvo in cnt_on:
                    _e(e, "count_enable_duplo", alvo)
                usados = [s.get("sinal") for s in
                          por_nome[alvo].get("sinapses") or []
                          if isinstance(s, dict)]
                if any(u not in sig_on for u in usados):
                    _e(e, "count_enable_antes_sinal", alvo)
                cnt_on.add(alvo)
            elif acao == "count_disable":
                if alvo not in cnt_on:
                    _e(e, "count_disable_sem_enable", alvo)
                if alvo in ev_on:
                    _e(e, "count_disable_com_evento_on", alvo)
                cnt_on.discard(alvo)
            elif acao == "read":
                if alvo not in cnt_on:
                    _e(e, "read_sem_count_enable", alvo)
                if p.get("resultado") is not None:
                    _e(e, "leitura_inventada", alvo)  # presenca null
            elif acao == "event_enable":
                if alvo not in cnt_on:
                    _e(e, "event_enable_sem_count", alvo)
                if alvo in ev_on:
                    _e(e, "event_enable_duplo", alvo)
                ev_on.add(alvo)
            else:
                if alvo not in ev_on:
                    _e(e, "event_disable_sem_enable", alvo)
                ev_on.discard(alvo)
        else:
            _e(e, "acao_desconhecida", f"{i}:{acao}")

    aquisicao = plano.get("aquisicao") or []
    cleanup = plano.get("cleanup") or []
    if aquisicao and cleanup != list(reversed(aquisicao)):
        _e(e, "cleanup_nao_lifo")
    return e
