"""Modelo canonico aio17: desenho AIO nativo (kaio) rodin MT6899, 7.3.

Eixo distinto de iouring14: aqui e o AIO classico do kernel
(io_setup/io_submit/io_getevents/io_destroy/io_cancel, iocb, O_DIRECT,
eventfd via IOCB_FLAG_RESFD), sem nenhum conceito da outra lane.
Presenca desconhecida (null honesto), nenhuma submissao alegada,
interacao com UFS zero-write por construcao.
NAO-FLASHABLE, HW=0, authorizes=false. Nada aqui alega config ligada,
syscall disponivel, contexto criado, iocb enfileirado, evento recebido,
cancelamento confirmado ou qualquer operacao de I/O executada.
"""
TETO = "desenho-aio-sem-presenca-confirmada-sem-submissao-zero-write-nao-flashable"

# Unicos dados de contexto admitidos (tarefa): placar e kernel.
CONTEXTO = {"placar_num": 54, "placar_den": 190, "kernel": "7.3"}

# Presenca desconhecida: null explicito. True alegaria presenca sem
# evidencia; False alegaria ausencia sem evidencia. Ambos reprovam.
PRESENCA_NULA = [
    "aio_presente",
    "config_aio_habilitada",
    "syscall_io_setup_disponivel",
    "syscall_io_submit_disponivel",
    "syscall_io_getevents_disponivel",
    "syscall_io_cancel_disponivel",
    "contexto_aio_criado",
    "odirect_suportado_no_alvo",
    "eventfd_resfd_suportado",
]

# Numeros de desenho: null explicito, nunca chute. Inclui limites
# classicos do kaio (aio-max-nr/aio-nr) e alinhamento O_DIRECT.
NUMEROS_NULOS = [
    "aio_max_nr",
    "aio_nr",
    "maxevents_contexto",
    "nr_iocb_por_submissao",
    "min_nr_getevents",
    "timeout_getevents_ms",
    "alinhamento_odirect_bytes",
    "profundidade_fila",
]

COMPONENTES = [
    {
        "id": "presenca-aio",
        "status": "bloqueado-sem-confirmacao-presenca",
        "depende_de": [],
        "lacuna": "presenca/config/syscalls desconhecidas nesta lane",
        "faltam": ["fonte primaria de config do kernel 7.3",
                   "prova de syscall em ambiente controlado"],
    },
    {
        "id": "contexto-io-setup",
        "status": "desenho-nao-implementado",
        "depende_de": ["presenca-aio"],
        "lacuna": "ciclo io_setup/io_destroy apenas desenhado",
        "faltam": ["maxevents confirmado em fonte primaria",
                   "limites aio-max-nr confirmados"],
    },
    {
        "id": "submissao-iocb",
        "status": "desenho-nao-implementado",
        "depende_de": ["contexto-io-setup"],
        "lacuna": "io_submit com iocb apenas desenhado, nada enfileirado",
        "faltam": ["comandos iocb de leitura revisados",
                   "politica de erro parcial desenhada"],
    },
    {
        "id": "conclusao-io-getevents-eventfd",
        "status": "desenho-nao-implementado",
        "depende_de": ["submissao-iocb"],
        "lacuna": "io_getevents/eventfd apenas desenhados, sem conclusao",
        "faltam": ["min_nr e timeout desenhados",
                   "sinalizacao eventfd revisada"],
    },
    {
        "id": "cancelamento-io-cancel",
        "status": "desenho-nao-implementado",
        "depende_de": ["submissao-iocb"],
        "lacuna": "io_cancel apenas desenhado; sucesso nao e garantido",
        "faltam": ["semantica de cancelamento revisada",
                   "corrida conclusao/cancelamento desenhada"],
    },
    {
        "id": "odirect-alinhamento",
        "status": "desenho-nao-implementado",
        "depende_de": ["presenca-aio"],
        "lacuna": "requisito O_DIRECT/alinhamento apenas desenhado",
        "faltam": ["alinhamento do alvo confirmado",
                   "fallback sem O_DIRECT desenhado"],
    },
    {
        "id": "interacao-ufs-zero-write",
        "status": "desenho-nao-implementado",
        "depende_de": ["submissao-iocb"],
        "lacuna": "desenho proibe comando de escrita; nada enfileirado",
        "faltam": ["lista de comandos de leitura revisada",
                   "barreira anti-escrita auditada"],
    },
]

PREMISSAS = ["desconhecido", "hipotetico-presente", "hipotetico-ausente"]


def concluir(premissa):
    """Conclusao de desenho; premissa hipotetica nunca vira presenca real.

    Mesmo na premissa presente, nenhuma submissao e alegada e a
    interacao com UFS segue zero-write.
    """
    if premissa == "desconhecido":
        return "bloqueado-sem-confirmacao-presenca"
    if premissa == "hipotetico-ausente":
        return "bloqueado-sem-aio"
    if premissa == "hipotetico-presente":
        return "desenho-possivel-sem-submissao-zero-write"
    raise ValueError(f"premissa desconhecida: {premissa!r}")


def build_matrix():
    return {
        "schema_version": 1,
        "lane": "w17-73-aio17",
        "marker": "NAO-FLASHABLE",
        "kernel_version": "7.3",
        "hw": 0,
        "authorizes": False,
        "flashable": False,
        "teto": TETO,
        "contexto": dict(CONTEXTO),
        "presenca": {k: None for k in PRESENCA_NULA},
        "contexto_aio": {
            "modelo": "design-only-io-setup",
            "criado": False,
            "destruido": False,
            "aplicado": False,
            "medido": False,
        },
        "submissao": {
            "modelo": "design-only-io-submit",
            "submetido": False,
            "iocb_enfileirado": False,
            "aplicado": False,
            "medido": False,
        },
        "conclusao": {
            "modelo": "design-only-io-getevents-eventfd",
            "evento_recebido": False,
            "eventfd_sinalizado": False,
            "aplicado": False,
            "medido": False,
        },
        "cancelamento": {
            "modelo": "design-only-io-cancel",
            "cancelado": False,
            "confirmado": False,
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
            "comando_escrita_permitido": False,
            "aplicado": False,
            "medido": False,
        },
        "componentes": [
            {**c, "depende_de": list(c["depende_de"]),
             "faltam": list(c["faltam"])} for c in COMPONENTES
        ],
        "acoes_agora": [],
        "comandos_escrita": [],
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
