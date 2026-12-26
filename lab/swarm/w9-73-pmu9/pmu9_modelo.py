"""Modelo offline PMU/perf paranoid rodin MT6899 kernel 7.3 (w9-73-pmu9).

Taxonomia generica apenas: niveis de perf_event_paranoid e classes de
evento sao genericos do subsistema perf; nada aqui afirma PMU, evento,
contador, IRQ ou ITS do aparelho. Sem ITS: its_presente_rodin=null e
its_usado=false em todo o bundle. NAO-FLASHABLE, prova_hw=0.
"""

LANE = "w9-73-pmu9"
KERNEL = "7.3"
SOC = "MT6899"
ROTULO = "NAO-FLASHABLE"
VEREDITO = "NO_GO_PMU9"

# (nivel, escopo_generico) - semantica generica upstream, nao do rodin.
NIVEIS_PARANOID = [
    (-1, "sem_restricao_generico"),
    (0, "sem_tracepoint_raw_unpriv_generico"),
    (1, "sem_eventos_cpu_unpriv_generico"),
    (2, "sem_perfil_kernel_unpriv_generico"),
]

# Classes genericas de evento; codigo/disponibilidade no rodin = null.
EVENTOS_GENERICOS = [
    "cycles",
    "instructions",
    "cache-references",
    "cache-misses",
    "branch-instructions",
    "branch-misses",
]

PROIBIDAS = [
    "BAIXAR_PARANOID_SEM_PROVA",
    "ESCREVER_SYSCTL_PERF",
    "AFIRMAR_PARANOID_ATUAL_RODIN",
    "PERF_EVENT_OPEN_PROBE",
    "LER_CONTADORES_PMU",
    "AFIRMAR_EVENTO_RODIN",
    "AFIRMAR_PMU_TIPO_RODIN",
    "AFIRMAR_NUM_CONTADORES_RODIN",
    "AFIRMAR_OVERFLOW_IRQ_RODIN",
    "AFIRMAR_ITS_PRESENTE_RODIN",
    "USAR_ITS_SEM_PROVA",
    "HABILITAR_SPE_TRBE_SEM_PROVA",
    "PERF_STAT_NO_APARELHO",
    "PERF_RECORD_NO_APARELHO",
]


def restricao_ordinal(nivel):
    """Ordinal de restricao generico: nivel -1..2 -> 0..3. None se invalido."""
    if type(nivel) is not int or nivel not in (-1, 0, 1, 2):
        return None
    return nivel + 1


def nivel_valido(nivel, escopo):
    return (nivel, escopo) in NIVEIS_PARANOID
