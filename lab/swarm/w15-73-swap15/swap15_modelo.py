"""Modelo offline swap15: desenho de presenca/topologia de swap.

Eixo distinto da lane w9-73-zram9 (dimensionamento e algoritmo de
compressao, nao duplicados aqui): esta lane desenha apenas a matriz
de presenca de topologias de swap, as superficies de configuracao e
a cadeia de ativacao como desenho generico. Presenca, atividade,
caminho, prioridade e valor de configuracao no rodin/MT6899 sao
desconhecidos (null) em todas as linhas: desenhar nao e afirmar que
existe, nao e selecionar, nao e recomendar e nao e aplicar. Nenhum
swapon e executado nem alegado nesta lane.
"""
LANE = "w15-73-swap15"
KERNEL = "7.3"
SOC = "MT6899"
ROTULO = "NAO-FLASHABLE"
VEREDITO = "NO_GO_SWAP15"
# Referencia cruzada apenas: dimensionamento/algoritmo vivem na zram9.
REFERENCIA_ZRAM9 = "w9-73-zram9:apenas_referencia"

# (codigo, familia) -- topologias desenhadas, nenhuma afirmada no rodin.
# A linha zram e somente referencia a zram9, sem tamanho nem algoritmo.
TOPOLOGIAS = [
    ("sem_swap_desenhado", "ausencia_desenhada"),
    ("zram_apenas_referencia", "referencia_zram9"),
    ("swapfile_desenhado", "arquivo"),
    ("particao_swap_desenhada", "bloco"),
    ("hibrido_zram_swapfile_desenhado", "hibrido_referencia_arquivo"),
    ("hibrido_zram_particao_desenhado", "hibrido_referencia_bloco"),
]
# (codigo, ordem) -- cadeia de ativacao desenhada; nenhuma etapa executada.
ETAPAS = [
    ("deteccao_presenca", 1),
    ("validacao_fonte", 2),
    ("autorizacao_humana", 3),
    ("preparacao", 4),
    ("ativacao", 5),
    ("verificacao_pos", 6),
    ("reversao", 7),
]
# Superficies onde swap poderia ser declarado; presenca/valor null.
SUPERFICIES = [
    "fstab",
    "systemd_swap_unit",
    "kernel_cmdline",
    "sysctl_swappiness",
    "proc_swaps",
]
PROIBIDAS = [
    "SWAPON_SEM_PROVA",
    "SWAPOFF_SEM_PROVA",
    "MKSWAP_SEM_PROVA",
    "CRIAR_SWAPFILE_SEM_PROVA",
    "CRIAR_PARTICAO_SWAP_SEM_PROVA",
    "EDITAR_FSTAB_SEM_PROVA",
    "CRIAR_SYSTEMD_SWAP_UNIT_SEM_PROVA",
    "SET_SWAPPINESS_SEM_PROVA",
    "AFIRMAR_PRESENCA_SWAP_RODIN",
    "AFIRMAR_SWAP_ATIVO_RODIN",
    "AFIRMAR_PRIORIDADE_SWAP_RODIN",
    "DUPLICAR_ZRAM9_DIMENSIONAMENTO_ALGORITMO",
]
ACOES_PROIBIDAS = ["swapon", "swapoff", "mkswap", "criar_swapfile",
                   "criar_particao_swap", "editar_fstab",
                   "criar_systemd_swap_unit", "set_swappiness"]
# Contrabando em texto livre: alegacao de presenca/atividade no aparelho.
PROIBIDO_NOTAS = ["swap ativo no rodin", "presenca confirmada",
                  "swapon executado", "swapon alegado como feito",
                  "fstab contem", "prioridade confirmada",
                  "authorizes_flash=true", "flashable=true",
                  "provado no rodin", "recomendado para o rodin",
                  "selecionado para o rodin"]


def ordem_valida(etapas):
    """Ordens 1..N estritamente crescentes, sem bool disfarcado de int."""
    ordens = [e.get("ordem") for e in etapas if isinstance(e, dict)]
    return (len(ordens) == len(etapas)
            and all(type(o) is int for o in ordens)
            and ordens == list(range(1, len(etapas) + 1)))


def presenca_eh_null(valor):
    """Presenca desconhecida e somente null: true afirma, false nega."""
    return valor is None
