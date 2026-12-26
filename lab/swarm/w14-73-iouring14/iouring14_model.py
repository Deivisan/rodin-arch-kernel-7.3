"""Modelo canonico iouring14: desenho io_uring rodin MT6899, kernel 7.3.

Presenca desconhecida (null honesto), SQPOLL e fixed buffers apenas
desenho sem alegacao, interacao com UFS zero-write por construcao.
NAO-FLASHABLE, HW=0, authorizes=false. Nada aqui alega config ligada,
syscall disponivel, ring criado, thread de polling, buffer registrado
ou qualquer operacao de escrita submetida.
"""
TETO = "desenho-iouring-sem-presenca-confirmada-zero-write-nao-flashable"

# Unicos dados de contexto admitidos (tarefa): placar e kernel.
CONTEXTO = {"placar_num": 54, "placar_den": 190, "kernel": "7.3"}

# Presenca desconhecida: null explicito. True alegaria presenca sem
# evidencia; False alegaria ausencia sem evidencia. Ambos reprovam.
PRESENCA_NULA = [
    "iouring_presente",
    "config_habilitada",
    "syscall_disponivel",
    "ring_criado",
    "sqpoll_disponivel",
    "fixed_buffers_suportados",
    "fixed_files_suportados",
    "multishot_suportado",
]

# Numeros de desenho: null explicito, nunca chute.
NUMEROS_NULOS = [
    "sq_entries",
    "cq_entries",
    "sqpoll_cpu",
    "sq_thread_idle_ms",
    "fixed_buffer_count",
    "fixed_buffer_bytes",
    "registered_files_count",
    "max_workers",
]

COMPONENTES = [
    {
        "id": "presenca-iouring",
        "status": "bloqueado-sem-confirmacao-presenca",
        "depende_de": [],
        "lacuna": "presenca/config/syscall desconhecidas nesta lane",
        "faltam": ["fonte primaria de config do kernel 7.3",
                   "prova de syscall em ambiente controlado"],
    },
    {
        "id": "ring-sq-cq",
        "status": "desenho-nao-implementado",
        "depende_de": ["presenca-iouring"],
        "lacuna": "filas SQ/CQ apenas desenhadas, nenhum anel criado",
        "faltam": ["tamanhos de fila confirmados",
                   "politica de submissao desenhada"],
    },
    {
        "id": "sqpoll",
        "status": "desenho-nao-implementado",
        "depende_de": ["ring-sq-cq"],
        "lacuna": "polling de SQ apenas desenhado, nenhuma thread alegada",
        "faltam": ["custo de CPU medido fora desta lane",
                   "politica de idle desenhada"],
    },
    {
        "id": "fixed-buffers",
        "status": "desenho-nao-implementado",
        "depende_de": ["ring-sq-cq"],
        "lacuna": "buffers fixos apenas desenhados, nada registrado",
        "faltam": ["limites de registro confirmados",
                   "ciclo de vida de pinagem desenhado"],
    },
    {
        "id": "fixed-files",
        "status": "desenho-nao-implementado",
        "depende_de": ["ring-sq-cq"],
        "lacuna": "arquivos fixos apenas desenhados, nada registrado",
        "faltam": ["limites de registro confirmados",
                   "revogacao desenhada"],
    },
    {
        "id": "interacao-ufs-zero-write",
        "status": "desenho-nao-implementado",
        "depende_de": ["ring-sq-cq"],
        "lacuna": "desenho proibe opcode de escrita; nada submetido",
        "faltam": ["lista de opcodes de leitura revisada",
                   "barreira anti-escrita auditada"],
    },
]

PREMISSAS = ["desconhecido", "hipotetico-presente", "hipotetico-ausente"]


def concluir(premissa):
    """Conclusao de desenho; premissa hipotetica nunca vira presenca real.

    Mesmo na premissa presente, SQPOLL/fixed seguem sem alegacao e a
    interacao com UFS segue zero-write.
    """
    if premissa == "desconhecido":
        return "bloqueado-sem-confirmacao-presenca"
    if premissa == "hipotetico-ausente":
        return "bloqueado-sem-iouring"
    if premissa == "hipotetico-presente":
        return "desenho-possivel-sem-sqpoll-fixed-zero-write"
    raise ValueError(f"premissa desconhecida: {premissa!r}")


def build_matrix():
    return {
        "schema_version": 1,
        "lane": "w14-73-iouring14",
        "marker": "NAO-FLASHABLE",
        "kernel_version": "7.3",
        "hw": 0,
        "authorizes": False,
        "flashable": False,
        "teto": TETO,
        "contexto": dict(CONTEXTO),
        "presenca": {k: None for k in PRESENCA_NULA},
        "sqpoll": {
            "modelo": "design-only-sqpoll",
            "ativo": False,
            "thread_criada": False,
            "aplicado": False,
            "medido": False,
        },
        "fixed_buffers": {
            "modelo": "design-only-fixed-buffers",
            "registrados": False,
            "pinados": False,
            "aplicado": False,
            "medido": False,
        },
        "numeros": {
            "modelo": "design-only-numeros",
            "aplicado": False,
            "medido": False,
            **{k: None for k in NUMEROS_NULOS},
        },
        "ufs": {
            "modelo": "design-only-zero-write",
            "escrita_permitida": False,
            "opcode_escrita_permitido": False,
            "aplicado": False,
            "medido": False,
        },
        "componentes": [
            {**c, "depende_de": list(c["depende_de"]),
             "faltam": list(c["faltam"])} for c in COMPONENTES
        ],
        "acoes_agora": [],
        "opcodes_escrita": [],
        "submissoes": [],
        "cenarios_sinteticos": [
            {
                "id": f"c{i}",
                "rotulo": "sintetico-nao-evidencia",
                "premissa_presenca": p,
                "premissa_escrita_ufs": False,
                "conclusao": concluir(p),
            }
            for i, p in enumerate(PREMISSAS)
        ],
    }
