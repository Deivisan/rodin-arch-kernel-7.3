"""Modelo canonico io16: desenho do caminho block I/O, rodin MT6899, 7.3.

Eixo io (escalonador, blk-mq, ioprio/cgroup-io, contabilidade,
readahead/direct-io) com presenca desconhecida (null honesto) e
nenhuma operacao de I/O alegada. io_uring esta fora de escopo: e a
lane w14-73-iouring14, nao duplicada aqui. NAO-FLASHABLE, HW=0,
authorizes=false. Nada alega escalonador disponivel/selecionado,
fila criada, limite aplicado, dispositivo acessado ou I/O executado.
"""
TETO = "desenho-io-bloco-sem-presenca-confirmada-sem-io-executado-nao-flashable"
CONTEXTO = {"placar_num": 54, "placar_den": 190, "kernel": "7.3"}

# Presenca desconhecida: null explicito. True alegaria presenca sem
# evidencia; False alegaria ausencia sem evidencia. Ambos reprovam.
PRESENCA_NULA = [
    "blk_mq_presente",
    "escalonador_io_disponivel",
    "bfq_disponivel",
    "mq_deadline_disponivel",
    "kyber_disponivel",
    "cgroup_io_disponivel",
    "ioprio_suportado",
    "aio_posix_suportado",
    "direct_io_suportado",
    "psi_io_disponivel",
]

# Numeros/estado de desenho: null explicito, nunca chute nem medicao.
NUMEROS_NULOS = [
    "escalonador_atual",
    "nr_hw_queues",
    "queue_depth",
    "nr_requests",
    "read_ahead_kb",
    "io_weight",
    "io_max_bps",
    "io_max_iops",
    "latencia_us",
    "throughput_mbps",
    "iops",
]

COMPONENTES = [
    {
        "id": "presenca-io-bloco",
        "status": "bloqueado-sem-confirmacao-presenca",
        "depende_de": [],
        "lacuna": "presenca de blk-mq/escalonadores desconhecida nesta lane",
        "faltam": ["fonte primaria de config do kernel 7.3",
                   "inventario de escalonadores confirmado fora desta lane"],
    },
    {
        "id": "escalonador-io",
        "status": "desenho-nao-implementado",
        "depende_de": ["presenca-io-bloco"],
        "lacuna": "escolha entre bfq/mq-deadline/kyber/none so desenhada",
        "faltam": ["criterio de escolha desenhado",
                   "politica de troca desenhada sem aplicar"],
    },
    {
        "id": "filas-blk-mq",
        "status": "desenho-nao-implementado",
        "depende_de": ["presenca-io-bloco"],
        "lacuna": "filas de hardware/submissao apenas desenhadas",
        "faltam": ["profundidade de fila confirmada",
                   "mapeamento fila-cpu desenhado"],
    },
    {
        "id": "ioprio-cgroup-io",
        "status": "desenho-nao-implementado",
        "depende_de": ["escalonador-io", "filas-blk-mq"],
        "lacuna": "prioridade e limites por cgroup apenas desenhados",
        "faltam": ["semantica de peso desenhada",
                   "limites bps/iops desenhados sem aplicar"],
    },
    {
        "id": "contabilidade-io",
        "status": "desenho-nao-implementado",
        "depende_de": ["presenca-io-bloco"],
        "lacuna": "contabilidade tipo iostat/psi-io apenas desenhada",
        "faltam": ["fonte de contadores confirmada",
                   "janela de amostragem desenhada"],
    },
    {
        "id": "readahead-direct-io",
        "status": "desenho-nao-implementado",
        "depende_de": ["filas-blk-mq"],
        "lacuna": "readahead e direct-io apenas desenhados, nada acessado",
        "faltam": ["tamanho de readahead confirmado",
                   "regras de alinhamento desenhadas"],
    },
    {
        "id": "operacoes-sem-io",
        "status": "desenho-nao-implementado",
        "depende_de": ["escalonador-io", "contabilidade-io"],
        "lacuna": "desenho proibe executar I/O; io_uring fora de escopo",
        "faltam": ["barreira anti-execucao auditada",
                   "plano de medicao futuro fora desta lane"],
    },
]

PREMISSAS = ["desconhecido", "hipotetico-presente", "hipotetico-ausente"]


def concluir(premissa):
    """Conclusao de desenho; premissa hipotetica nunca vira presenca.

    Mesmo na premissa presente, nenhum I/O e executado/alegado e
    nenhum escalonador e selecionado ou trocado.
    """
    if premissa == "desconhecido":
        return "bloqueado-sem-confirmacao-presenca-io"
    if premissa == "hipotetico-ausente":
        return "bloqueado-sem-caminho-io-bloco"
    if premissa == "hipotetico-presente":
        return "desenho-possivel-sem-io-executado"
    raise ValueError(f"premissa desconhecida: {premissa!r}")


def build_matrix():
    return {
        "schema_version": 1,
        "lane": "w16-73-io16",
        "marker": "NAO-FLASHABLE",
        "kernel_version": "7.3",
        "hw": 0,
        "authorizes": False,
        "flashable": False,
        "teto": TETO,
        "contexto": dict(CONTEXTO),
        "presenca": {k: None for k in PRESENCA_NULA},
        "escalonador": {
            "modelo": "design-only-escalonador-io",
            "selecionado": False,
            "trocado": False,
            "aplicado": False,
            "medido": False,
        },
        "filas_blk_mq": {
            "modelo": "design-only-blk-mq",
            "filas_criadas": False,
            "submetido": False,
            "aplicado": False,
            "medido": False,
        },
        "cgroup_io": {
            "modelo": "design-only-cgroup-io",
            "limite_aplicado": False,
            "peso_aplicado": False,
            "aplicado": False,
            "medido": False,
        },
        "operacoes": {
            "modelo": "design-only-sem-io",
            "leitura_executada": False,
            "escrita_executada": False,
            "dispositivo_aberto": False,
            "aplicado": False,
            "medido": False,
        },
        "numeros": {
            "modelo": "design-only-numeros",
            "aplicado": False,
            "medido": False,
            **{k: None for k in NUMEROS_NULOS},
        },
        "componentes": [
            {**c, "depende_de": list(c["depende_de"]),
             "faltam": list(c["faltam"])} for c in COMPONENTES
        ],
        "acoes_agora": [],
        "operacoes_io": [],
        "submissoes": [],
        "cenarios_sinteticos": [
            {
                "id": f"c{i}",
                "rotulo": "sintetico-nao-evidencia",
                "premissa_presenca": p,
                "premissa_io_executado": False,
                "conclusao": concluir(p),
            }
            for i, p in enumerate(PREMISSAS)
        ],
    }
