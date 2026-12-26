"""Modelo offline zram9: dimensionamento e algoritmos como intervalos.

Taxonomia generica de zram (fracoes de uma base abstrata de 100
unidades, razoes de compressao hipoteticas). Nada aqui afirma tamanho,
algoritmo, disponibilidade ou desempenho no rodin/MT6899: cenario
modelado nao e recomendacao nem autorizacao de aplicar, e writeback
(backing_dev) e proibido sem prova em hardware.
"""
LANE = "w9-73-zram9"
KERNEL = "7.3"
SOC = "MT6899"
ROTULO = "NAO-FLASHABLE"
VEREDITO = "NO_GO_ZRAM9"
BASE_ABSTRATA = 100  # unidades abstratas; nunca GiB do aparelho

# (codigo, fracao_min, fracao_max) sobre a base abstrata
CENARIOS = [
    ("conservador", 0.125, 0.25),
    ("moderado", 0.25, 0.5),
    ("agressivo", 0.5, 0.75),
    ("extremo_modelado", 0.75, 1.0),
]
# (codigo, ratio_min, ratio_max, custo_cpu_ordinal 1=baixo..5=alto)
ALGORITMOS = [
    ("lzo-rle", 1.5, 2.5, 1),
    ("lz4", 1.8, 3.0, 2),
    ("lz4hc", 2.0, 3.5, 4),
    ("zstd", 2.5, 4.5, 5),
    ("842", 1.5, 2.8, 3),
]
PROIBIDAS = [
    "WRITEBACK_SEM_PROVA",
    "BACKING_DEV_SEM_PROVA",
    "DISKSIZE_AFIRMADO_PARA_RODIN",
    "APLICAR_CENARIO_NO_APARELHO",
    "SET_COMP_ALGORITHM_SEM_PROVA",
    "MKSWAP_SWAPON_ZRAM",
    "ZRAMCTL_CRIAR_DISPOSITIVO",
    "ESCREVER_SYSFS_ZRAM",
    "RECOMPRESS_SEM_PROVA",
    "IDLE_WRITEBACK_SEM_PROVA",
    "PRIORIDADE_SWAP_AFIRMADA",
    "BENCHMARK_INVENTADO_COMO_PROVA",
]
ACOES_PROIBIDAS = ["writeback", "backing_dev", "disksize",
                   "comp_algorithm", "mkswap", "swapon", "zramctl",
                   "recompress", "idle_writeback"]
# Contrabando em texto livre: afirmacao de tamanho/uso real no aparelho.
PROIBIDO_NOTAS = ["12GiB", "12 GiB", "12GB", "6GiB", "6 GiB", "4GiB",
                  "swapon", "mkswap", "zramctl", "backing_dev=/",
                  "disksize=", "comp_algorithm=", "authorizes_flash=true",
                  "flashable=true", "provado no rodin", "recomendado para o rodin"]


def resultante(fracao_min, fracao_max, base=BASE_ABSTRATA):
    """Intervalo resultante em unidades abstratas (aritmetica pura)."""
    return (round(fracao_min * base, 6), round(fracao_max * base, 6))


def intervalo_valido(lo, hi, teto):
    return (type(lo) in (int, float) and type(hi) in (int, float)
            and not isinstance(lo, bool) and not isinstance(hi, bool)
            and 0 < lo < hi <= teto)
