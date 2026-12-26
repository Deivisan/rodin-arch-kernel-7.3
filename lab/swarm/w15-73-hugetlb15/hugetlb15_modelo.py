"""Modelo offline hugetlb15: desenho e presenca, tudo null.

Taxonomia generica de hugetlb (pool de paginas grandes, hugetlbfs,
interfaces de reserva/alocacao) como perguntas de desenho. Nada aqui
afirma presenca, tamanho de pagina, quantidade de paginas, pool,
montagem ou beneficio no rodin/MT6899: presenca e null em toda a
matriz, nenhuma pagina e alegada, THP nao e hugetlb e nenhum uso
(mmap/shm/cgroup/mount/reserva) e autorizado ou provado.
"""
LANE = "w15-73-hugetlb15"
KERNEL = "7.3"
SOC = "MT6899"
ROTULO = "NAO-FLASHABLE"
VEREDITO = "NO_GO_HUGETLB15"

# (codigo, eixo de desenho) -- presenca_rodin e sempre None.
MATRIZ = [
    ("config_hugetlb_page", "config_kernel"),
    ("config_hugetlbfs", "config_kernel"),
    ("suporte_arch", "arquitetura"),
    ("tamanhos_pagina_suportados", "pagina"),
    ("pool_nr_hugepages", "pool"),
    ("pool_livre_reservado", "pool"),
    ("surplus_overcommit", "pool"),
    ("hugetlbfs_montado", "montagem"),
    ("mmap_map_hugetlb", "alocacao"),
    ("shm_hugetlb", "alocacao"),
    ("cgroup_hugetlb", "controle"),
    ("thp_distinto", "distincao"),
    ("contiguidade_fragmentacao", "viabilidade"),
    ("numa_pool", "viabilidade"),
    ("beneficio_perf", "desempenho"),
]
# (codigo, tipo) -- interface generica; presenca no aparelho e None.
INTERFACES = [
    ("proc_nr_hugepages", "proc_sys_vm"),
    ("sysfs_hugepages", "sysfs_mm"),
    ("hugetlbfs_mount", "filesystem"),
    ("mmap_map_hugetlb", "syscall_flag"),
    ("shmget_shm_hugetlb", "syscall_flag"),
    ("cgroup_hugetlb", "cgroup_controller"),
    ("boot_param_hugepagesz", "boot_param"),
    ("libhugetlbfs", "userspace_lib"),
]
PROIBIDAS = [
    "AFIRMAR_PRESENCA_SEM_PROVA",
    "AFIRMAR_TAMANHO_PAGINA_SEM_PROVA",
    "AFIRMAR_QUANTIDADE_PAGINAS_SEM_PROVA",
    "RESERVAR_POOL_SEM_PROVA",
    "ESCREVER_NR_HUGEPAGES",
    "MONTAR_HUGETLBFS_SEM_PROVA",
    "BOOT_PARAM_HUGEPAGESZ_SEM_PROVA",
    "CONFUNDIR_THP_COM_HUGETLB",
    "MMAP_MAP_HUGETLB_SEM_PROVA",
    "SHM_HUGETLB_SEM_PROVA",
    "CGROUP_HUGETLB_SEM_PROVA",
    "APLICAR_POOL_NO_APARELHO",
    "LER_SYSFS_SEM_AUTORIZACAO",
    "BENCHMARK_INVENTADO_COMO_PROVA",
]
ACOES_PROIBIDAS = ["nr_hugepages", "hugetlbfs_mount", "hugepagesz",
                   "default_hugepagesz", "map_hugetlb", "shm_hugetlb",
                   "cgroup_hugetlb", "sysctl_vm"]
# Contrabando em texto livre: pagina/presenca/uso afirmado no aparelho.
PROIBIDO_NOTAS = ["2MB", "2 MB", "2MiB", "2 MiB", "1GB", "1 GB",
                  "1GiB", "1 GiB", "nr_hugepages=", "hugepagesz=",
                  "default_hugepagesz=", "mount -t hugetlbfs",
                  "provado no rodin", "presente no rodin",
                  "authorizes_flash=true", "flashable=true",
                  "pool reservado no rodin", "recomendado para o rodin"]


def presenca_valida(valor):
    """Presenca so e valida como desconhecida: exatamente None.

    True/False/0/\"false\"/\"\" afirmariam presenca ou ausencia sem
    fonte nem probe, e por isso sao invalidos nesta lane.
    """
    return valor is None


def pagina_alegada_valida(valor):
    """Nenhuma pagina alegada: exatamente False (bool estrito)."""
    return valor is False
