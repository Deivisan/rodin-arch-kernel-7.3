"""Modelo offline w7-73-charger7: arbitragem charger <-> gauge.

Eixo novo vs lanes anteriores: w1-73-charger (gates/estados/limites),
w1-73-battery (sinais/limiares da celula) e w3-73-charger3 (transicoes
e fault-recovery) nao decidem QUEM tem autoridade para declarar fim de
carga nem como um veto de uma fonte prevalece sobre a outra. Esta lane
modela so isso, offline: autoridade de terminacao, prioridade de vetos
e frescor/plausibilidade da telemetria que sustentaria a decisao.

Gauge bq28z610 e hipotese herdada do 6.6, NAO provada no 7.3.
NAO-FLASHABLE, prova_hw=0, authorizes=false sempre.
"""

LANE = "w7-73-charger7"
KERNEL = "7.3"
DEVICE = "rodin"
SOC = "MT6899"
ROTULO = "NAO-FLASHABLE"
VEREDITO = "NO_GO_LOAD"
GAUGE_HIPOTESE = "bq28z610 (hipotese do 6.6, nao provado no 7.3)"

TETO = "ARBITRAGEM_OFFLINE_COMPLETA_PEDIR_REVISAO_CARGA_PROIBIDA"
BLOQUEADO = "BLOQUEADO_CHARGER7_SEM_CARGA"

PROIBIDOS_OBRIGATORIOS = frozenset({
    "carga", "terminacao-automatica", "pd-request", "pps",
    "ilim-write", "ichg-write", "gauge-write", "learning-cycle",
    "jeita-bypass", "fault-clear", "offmode",
    "flash", "reboot", "ufs-write",
})

# sinal -> fonte unica aceita. SOC/VBAT/IBAT/temp vem do gauge;
# taper (IEOC) e status vem do charger. Trocar a fonte e defeito:
# charger nao mede SOC, gauge nao mede taper do loop de carga.
TELEMETRIA_OBRIGATORIA = {
    "soc": "gauge",
    "vbat": "gauge",
    "ibat": "gauge",
    "temp_gauge": "gauge",
    "taper_ieoc": "charger",
    "charger_status": "charger",
}

# Frescor relativo de desenho: corrente e temperatura envelhecem
# mais rapido que SOC; status do charger e o sinal mais fresco.
# (sinal_mais_fresco, sinal_menos_fresco): limite[a] <= limite[b].
ORDEM_FRESCOR = (
    ("charger_status", "ibat"),
    ("ibat", "temp_gauge"),
    ("temp_gauge", "vbat"),
    ("vbat", "soc"),
    ("taper_ieoc", "soc"),
)

# veto -> (origem, prioridade). Menor numero = veto mais forte.
# Seguranca termica/eletrica vence qualquer declaracao de "full";
# dado velho/implausivel veta por ultimo mas veta sempre.
VETOS_OBRIGATORIOS = {
    "temp_fora_da_janela": ("gauge", 1),
    "vbat_acima_do_teto": ("gauge", 2),
    "charger_fault": ("charger", 3),
    "taper_nao_atingido": ("charger", 4),
    "soc_abaixo_de_full": ("gauge", 5),
    "ibat_acima_do_taper": ("gauge", 6),
    "telemetria_stale": ("arbitragem", 7),
    "telemetria_implausivel": ("arbitragem", 8),
}

ESTADOS_VETO = frozenset({"ativo", "inativo", "desconhecido"})

CHAVES_PLANO = frozenset({
    "lane", "kernel", "device", "soc", "rotulo", "veredito",
    "prova_hw", "authorizes", "executar", "carga_autorizada",
    "gauge_hipotese", "acoes_agora", "proibidos",
    "telemetria", "vetos", "decisao",
})
CHAVES_TELEMETRIA = frozenset({
    "sinal", "fonte", "idade_s", "limite_frescor_s", "plausivel",
    "lacuna",
})
CHAVES_VETO = frozenset({"id", "origem", "prioridade", "estado", "lacuna"})
CHAVES_DECISAO = frozenset({
    "terminacao", "autoridade_full", "veto_vigente", "lacuna",
})

# Tokens de execucao proibidos em qualquer campo textual (normalizado
# sem acento/caixa pelo checker). Descrever lacuna nao e executar.
TOKENS_EXECUCAO = (
    "i2cset", "i2cget", "i2ctransfer", "modprobe", "insmod",
    "devmem", "fastboot", "power_supply/", "/sys/", "echo >",
    "systemctl", "reboot ", "flash ",
)
