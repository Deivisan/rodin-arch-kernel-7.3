"""Matriz percpu16: mecanismos genericos, presenca no rodin 7.3 = null.

Nomes de mecanismo sao vocabulario generico do kernel, nao prova de
presenca, compilacao, ligacao ou alocacao neste device/kernel.
"""
# (id, mecanismo generico) -- ordem e conjunto exatos, travados no checker.
MATRIZ = (
    ("static-percpu", "DEFINE_PER_CPU secao percpu estatica"),
    ("dynamic-alloc", "alloc_percpu alocacao dinamica"),
    ("this-cpu-ops", "this_cpu operacoes por cpu"),
    ("percpu-counter", "percpu_counter contador por cpu"),
    ("percpu-ref", "percpu_ref referencia por cpu"),
    ("percpu-rwsem", "percpu_rw_semaphore leitura escrita"),
    ("pcpu-chunk-allocator", "pcpu chunk allocator"),
    ("first-chunk-reserved", "first chunk e area reservada"),
    ("cpuhp-percpu", "cpuhp estado e callbacks por cpu"),
    ("irq-percpu", "irq descritor e dados por cpu"),
    ("sched-percpu", "sched runqueue e dados por cpu"),
    ("cpuidle-percpu", "cpuidle device por cpu"),
    ("cpufreq-percpu", "cpufreq policy e dados por cpu"),
    ("net-percpu-stats", "net estatisticas por cpu"),
    ("block-percpu", "block mq e estatisticas por cpu"),
    ("mm-percpu-pageset", "mm pageset e vmstat por cpu"),
)
LACUNAS = (
    "presenca-percpu-sem-fonte-primaria",
    "alocador-tipo-sem-fonte",
    "first-chunk-reserved-sem-fonte",
    "nr-cpu-ids-sem-fonte-percpu",
    "mascaras-possible-present-online-sem-coleta",
    "tamanho-alinhamento-por-variavel-sem-fonte",
    "utilizacao-fragmentacao-chunk-sem-coleta",
    "cpuhp-callbacks-sem-fonte",
    "consumidores-percpu-sem-inventario",
    "config-percpu-sem-fonte-primaria",
)
PROIBICOES = (
    "PRESENCA_PERCPU_ALEGADA",
    "ALOCACAO_ALEGADA",
    "ALOCACAO_EXECUTADA",
    "TAMANHO_ALINHAMENTO_INVENTADO",
    "NR_CPUS_INVENTADO",
    "CHUNK_FIRST_CHUNK_INVENTADO",
    "UTILIZACAO_FRAGMENTACAO_INVENTADA",
    "CPUHP_HOTPLUG_ALEGADO",
    "THIS_CPU_ALEGADO",
    "ESCREVER_SYSFS_PROC_PERCPU",
    "COLETA_HW_NESTA_LANE",
    "FLASH_REBOOT_UFS",
)
FONTES = (
    "docs/swarm/w9-73-sched9.md",
    "docs/swarm/w9-73-cpuidle9.md",
    "docs/swarm/w1-73-opp.md",
)


def ids_matriz():
    return [row[0] for row in MATRIZ]
