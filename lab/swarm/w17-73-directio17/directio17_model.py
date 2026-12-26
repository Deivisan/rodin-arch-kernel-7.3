"""Modelo canonico directio17: desenho de direct IO, rodin MT6899, 7.3.

Eixo direct IO (O_DIRECT, alinhamento de buffer/offset/tamanho,
bypass de page cache, caminho iomap/dio, fallback buffered, lock de
inode) com presenca desconhecida (null honesto) e nenhuma operacao
de I/O alegada. Fora de escopo, nao duplicado aqui: block I/O
generico/escalonador/blk-mq (lane w16-73-io16) e io_uring (lane
w14-73-iouring14). NAO-FLASHABLE, HW=0, authorizes=false. Nada alega
O_DIRECT suportado, arquivo aberto, alinhamento validado em aparelho,
fallback observado ou leitura/escrita direta executada.
"""
TETO = "desenho-direct-io-sem-presenca-confirmada-sem-io-executado-nao-flashable"
CONTEXTO = {"placar_num": 54, "placar_den": 190, "kernel": "7.3"}

# Presenca desconhecida: null explicito. True alegaria presenca sem
# evidencia; False alegaria ausencia sem evidencia. Ambos reprovam.
PRESENCA_NULA = [
    "o_direct_suportado",
    "iomap_dio_presente",
    "dio_generico_presente",
    "fs_ext4_dio_suportado",
    "fs_f2fs_dio_suportado",
    "fs_erofs_dio_suportado",
    "bypass_pagecache_disponivel",
    "fallback_buffered_disponivel",
    "dio_lock_suportado",
    "dma_alinhamento_conhecido",
]

# Numeros/estado de desenho: null explicito, nunca chute nem medicao.
NUMEROS_NULOS = [
    "alinhamento_buffer_bytes",
    "alinhamento_offset_bytes",
    "alinhamento_tamanho_bytes",
    "tamanho_bloco_logico_bytes",
    "tamanho_minimo_dio_bytes",
    "dma_alignment_bytes",
    "latencia_us",
    "throughput_mbps",
    "iops",
]

COMPONENTES = [
    {
        "id": "presenca-direct-io",
        "status": "bloqueado-sem-confirmacao-presenca",
        "depende_de": [],
        "lacuna": "suporte a O_DIRECT/iomap-dio desconhecido nesta lane",
        "faltam": ["fonte primaria de config do kernel 7.3",
                   "inventario de fs com dio confirmado fora desta lane"],
    },
    {
        "id": "abertura-o-direct",
        "status": "desenho-nao-implementado",
        "depende_de": ["presenca-direct-io"],
        "lacuna": "abertura com flag O_DIRECT apenas desenhada",
        "faltam": ["semantica de erro na abertura desenhada",
                   "combinacao com outras flags desenhada sem abrir"],
    },
    {
        "id": "alinhamento-dio",
        "status": "desenho-nao-implementado",
        "depende_de": ["presenca-direct-io"],
        "lacuna": "regras de alinhamento buffer/offset/tamanho desenhadas",
        "faltam": ["multiplo exigido confirmado fora desta lane",
                   "tratamento de desalinhamento desenhado sem executar"],
    },
    {
        "id": "caminho-iomap-dio",
        "status": "desenho-nao-implementado",
        "depende_de": ["abertura-o-direct", "alinhamento-dio"],
        "lacuna": "caminho iomap/dio e bypass de cache apenas desenhados",
        "faltam": ["interacao com writeback desenhada",
                   "semantica de conclusao desenhada sem submeter"],
    },
    {
        "id": "fallback-buffered",
        "status": "desenho-nao-implementado",
        "depende_de": ["caminho-iomap-dio"],
        "lacuna": "fallback para buffered apenas desenhado, nao observado",
        "faltam": ["condicoes de fallback desenhadas",
                   "politica de erro versus fallback desenhada"],
    },
    {
        "id": "concorrencia-lock-dio",
        "status": "desenho-nao-implementado",
        "depende_de": ["caminho-iomap-dio"],
        "lacuna": "lock de inode e truncamento concorrente so desenhados",
        "faltam": ["regras de exclusao mutua desenhadas",
                   "interacao com mmap desenhada sem mapear"],
    },
    {
        "id": "operacoes-sem-io",
        "status": "desenho-nao-implementado",
        "depende_de": ["fallback-buffered", "concorrencia-lock-dio"],
        "lacuna": "desenho proibe executar I/O; io_uring fora de escopo",
        "faltam": ["barreira anti-execucao auditada",
                   "plano de medicao futuro fora desta lane"],
    },
]

PREMISSAS = ["desconhecido", "hipotetico-presente", "hipotetico-ausente"]


def concluir(premissa):
    """Conclusao de desenho; premissa hipotetica nunca vira presenca.

    Mesmo na premissa presente, nenhum I/O e executado/alegado e
    nenhum arquivo e aberto com O_DIRECT.
    """
    if premissa == "desconhecido":
        return "bloqueado-sem-confirmacao-presenca-direct-io"
    if premissa == "hipotetico-ausente":
        return "bloqueado-sem-caminho-direct-io"
    if premissa == "hipotetico-presente":
        return "desenho-possivel-sem-io-executado"
    raise ValueError(f"premissa desconhecida: {premissa!r}")


def build_matrix():
    return {
        "schema_version": 1,
        "lane": "w17-73-directio17",
        "marker": "NAO-FLASHABLE",
        "kernel_version": "7.3",
        "hw": 0,
        "authorizes": False,
        "flashable": False,
        "teto": TETO,
        "contexto": dict(CONTEXTO),
        "presenca": {k: None for k in PRESENCA_NULA},
        "abertura": {
            "modelo": "design-only-o-direct",
            "arquivo_aberto": False,
            "flag_aplicada": False,
            "aplicado": False,
            "medido": False,
        },
        "alinhamento": {
            "modelo": "design-only-alinhamento-dio",
            "buffer_alocado": False,
            "validado": False,
            "aplicado": False,
            "medido": False,
        },
        "caminho_dio": {
            "modelo": "design-only-iomap-dio",
            "submetido": False,
            "fallback_observado": False,
            "aplicado": False,
            "medido": False,
        },
        "operacoes": {
            "modelo": "design-only-sem-io",
            "leitura_direta_executada": False,
            "escrita_direta_executada": False,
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
