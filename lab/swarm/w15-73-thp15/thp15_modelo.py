"""Modelo offline thp15: desenho THP generico, presenca null.

Taxonomia generica de Transparent Huge Pages (modos, defrag, shmem,
khugepaged, madvise) apenas como desenho. Nada aqui afirma presenca,
modo atual, tamanho, contagem ou hugepage ativa no rodin/MT6899:
presenca e null (desconhecida, nem presente nem ausente afirmado),
nenhuma opcao e selecionada/recomendada/aplicada e nenhuma hugepage
e alegada. Ordens sao abstratas: multiplicador = 2**ordem, sem bytes.
"""
LANE = "w15-73-thp15"
KERNEL = "7.3"
SOC = "MT6899"
ROTULO = "NAO-FLASHABLE"
VEREDITO = "NO_GO_THP15"

# (codigo, categoria, opcoes genericas) — desenho, nao estado do aparelho
MATRIZ = [
    ("enabled", "modo_global", ["always", "madvise", "never"]),
    ("defrag", "compactacao",
     ["always", "defer", "defer+madvise", "madvise", "never"]),
    ("shmem_enabled", "memoria_partilhada",
     ["always", "within_size", "advise", "deny", "force", "never"]),
    ("khugepaged", "daemon_colapso",
     ["scan_sleep_millisecs", "alloc_sleep_millisecs", "pages_to_scan",
      "max_ptes_none", "max_ptes_swap", "max_ptes_shared"]),
    ("madvise", "conselho_por_vma",
     ["MADV_HUGEPAGE", "MADV_NOHUGEPAGE", "MADV_COLLAPSE"]),
    ("use_zero_page", "pagina_zero", ["0", "1"]),
]
ORDENS_ABSTRATAS = [1, 2, 3, 4]  # so aritmetica; nenhuma afirmada p/ rodin
SINAIS = [
    "CONFIG_TRANSPARENT_HUGEPAGE",
    "CONFIG_TRANSPARENT_HUGEPAGE_ALWAYS",
    "CONFIG_TRANSPARENT_HUGEPAGE_MADVISE",
    "sysfs_enabled", "sysfs_defrag", "sysfs_shmem_enabled",
    "khugepaged", "proc_meminfo_anon_hugepages",
    "smaps_kernel_page_size",
]
PROIBIDAS = [
    "HUGEPAGE_ALEGADA_SEM_PROVA",
    "PRESENCA_THP_AFIRMADA_SEM_FONTE",
    "MODO_ENABLED_AFIRMADO_PARA_RODIN",
    "TAMANHO_HUGEPAGE_AFIRMADO_PARA_RODIN",
    "CONTAGEM_HUGEPAGES_INVENTADA",
    "ESCREVER_SYSFS_THP",
    "SET_DEFRAG_SEM_PROVA",
    "SET_SHMEM_ENABLED_SEM_PROVA",
    "KHUGEPAGED_TUNING_SEM_PROVA",
    "MADVISE_HUGEPAGE_NO_APARELHO",
    "APLICAR_DESENHO_NO_APARELHO",
    "BENCHMARK_THP_INVENTADO_COMO_PROVA",
]
ACOES_PROIBIDAS = ["escrever_enabled", "escrever_defrag",
                   "escrever_shmem_enabled", "tuning_khugepaged",
                   "madvise_hugepage", "madvise_collapse"]
# Contrabando em texto livre: tamanho/modo/atividade afirmados no aparelho.
PROIBIDO_NOTAS = ["2MiB", "2 MiB", "2048kB", "2097152", "enabled=always",
                  "enabled=madvise", "echo always", "echo madvise",
                  "AnonHugePages:", "hugepage ativa no rodin",
                  "THP ativo no rodin", "provado no rodin",
                  "recomendado para o rodin",
                  "authorizes_flash=true", "flashable=true"]


def multiplicador(ordem):
    """Multiplicador abstrato de uma ordem (aritmetica pura, sem bytes)."""
    if type(ordem) is not int or ordem < 0:
        raise ValueError("ordem abstrata invalida")
    return 2 ** ordem
