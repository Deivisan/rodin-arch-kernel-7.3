"""Modelo canonico netfilter14: desenho netfilter/nftables rodin MT6899, 7.3.

Eixo novo (nao duplica wireguard14: sem tunel, chave, peer ou interface
virtual aqui): presenca de netfilter/nftables desconhecida (null honesto),
nenhuma regra desenhada e aplicada nem alegada nesta lane.
NAO-FLASHABLE, HW=0, authorizes=false. Nada aqui alega subsistema presente,
tabela/cadeia ativa, modulo carregado ou trafego filtrado.
"""
TETO = "desenho-netfilter-sem-presenca-confirmada-nao-flashable"

# Contexto dado na tarefa (unicos numeros admitidos nesta lane).
CONTEXTO = {
    "soc": "MT6899",
    "placar_num": 54,
    "placar_den": 190,
}

# Presenca desconhecida: null explicito obrigatorio. True alegaria presenca
# sem evidencia; False alegaria ausencia sem evidencia. Ambos reprovam.
PRESENCA_NULA = [
    "netfilter_presente",
    "nftables_presente",
    "conntrack_presente",
    "nat_presente",
    "modulo_carregado",
    "tabela_ativa",
]

# Numeros de desenho: null explicito, nunca chute (prioridades de hook,
# tamanhos de tabela/set e timeouts dependem de config/fonte primaria).
DESENHO_NULOS = [
    "hook_prioridade",
    "conntrack_max",
    "conntrack_timeout_s",
    "set_max_elementos",
    "cadeias_por_tabela",
    "regras_por_cadeia",
]

COMPONENTES = [
    {
        "id": "nf-core",
        "status": "bloqueado-sem-confirmacao-presenca",
        "depende_de": [],
        "lacuna": "presenca de netfilter desconhecida nesta lane",
        "faltam": ["fonte primaria de config do kernel",
                   "registro de subsistema no boot"],
    },
    {
        "id": "nftables",
        "status": "desenho-nao-implementado",
        "depende_de": ["nf-core"],
        "lacuna": "frontend nftables apenas desenhado, nada criado",
        "faltam": ["familias suportadas confirmadas",
                   "contrato de tabelas desenhado"],
    },
    {
        "id": "hooks-cadeias",
        "status": "desenho-nao-implementado",
        "depende_de": ["nf-core"],
        "lacuna": "hooks e cadeias apenas desenhados, sem ordem provada",
        "faltam": ["prioridades de hook confirmadas",
                   "politica padrao desenhada"],
    },
    {
        "id": "conntrack",
        "status": "desenho-nao-implementado",
        "depende_de": ["nf-core"],
        "lacuna": "rastreio de conexoes apenas desenhado, nada rastreado",
        "faltam": ["tamanho de tabela confirmado",
                   "timeouts confirmados"],
    },
    {
        "id": "nat",
        "status": "desenho-nao-implementado",
        "depende_de": ["conntrack", "hooks-cadeias"],
        "lacuna": "traducao de enderecos apenas desenhada, nada traduzido",
        "faltam": ["modo de traducao desenhado",
                   "faixas de portas confirmadas"],
    },
    {
        "id": "sets-mapas",
        "status": "desenho-nao-implementado",
        "depende_de": ["nftables"],
        "lacuna": "sets e mapas apenas desenhados, nenhum elemento inserido",
        "faltam": ["tipos de chave desenhados",
                   "limite de elementos confirmado"],
    },
    {
        "id": "log-auditoria",
        "status": "desenho-nao-implementado",
        "depende_de": ["hooks-cadeias"],
        "lacuna": "registro de eventos apenas desenhado, nada registrado",
        "faltam": ["destino de log desenhado",
                   "limite de taxa confirmado"],
    },
]

PREMISSAS_PRESENCA = ["desconhecido", "hipotetico-presente",
                      "hipotetico-ausente"]


def concluir(premissa):
    """Conclusao de desenho a partir da premissa de presenca.

    Nunca conclui presenca real nem regra em vigor: premissa hipotetica
    so libera desenho, e o desenho nunca e aplicado nesta lane.
    """
    if premissa == "desconhecido":
        return "bloqueado-sem-confirmacao-presenca"
    if premissa == "hipotetico-ausente":
        return "bloqueado-sem-netfilter"
    if premissa == "hipotetico-presente":
        return "desenho-regras-possivel-nao-aplicado"
    raise ValueError(f"premissa de presenca desconhecida: {premissa!r}")


def build_matrix():
    return {
        "schema_version": 1,
        "lane": "w14-73-netfilter14",
        "marker": "NAO-FLASHABLE",
        "kernel_version": "7.3",
        "hw": 0,
        "authorizes": False,
        "flashable": False,
        "teto": TETO,
        "contexto": dict(CONTEXTO),
        "presenca": {k: None for k in PRESENCA_NULA},
        "desenho": {
            "modelo": "design-only-netfilter",
            "aplicado": False,
            "medido": False,
            **{k: None for k in DESENHO_NULOS},
        },
        "componentes": [
            {**c, "depende_de": list(c["depende_de"]),
             "faltam": list(c["faltam"])} for c in COMPONENTES
        ],
        "acoes_agora": [],
        "regras_aplicadas": [],
        "tabelas_aplicadas": [],
        "cenarios_sinteticos": [
            {
                "id": f"c{i}",
                "rotulo": "sintetico-nao-evidencia",
                "premissa_presenca": p,
                "premissa_aplicado": False,
                "conclusao": concluir(p),
            }
            for i, p in enumerate(PREMISSAS_PRESENCA)
        ],
    }
