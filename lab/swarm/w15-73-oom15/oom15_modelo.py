"""Modelo offline oom15: desenho OOM/lmkd, presenca null, sem kill alegado.

Taxonomia generica (kernel OOM killer, lmkd userspace, PSI, memcg,
oom_score_adj, lowmemorykiller legado) e matriz de pressao sobre base
abstrata de 100 unidades. Nada afirma presenca, limiar, adj, vitima ou
kill no rodin/MT6899: presenca e null (desconhecida, nao ausente nem
presente), cenario modelado nao e kill executado nem recomendado.
"""
LANE = "w15-73-oom15"
KERNEL = "7.3"
SOC = "MT6899"
ROTULO = "NAO-FLASHABLE"
VEREDITO = "NO_GO_OOM15"
BASE_ABSTRATA = 100  # unidades abstratas de pressao; nunca MiB do aparelho

# (codigo, camada) camada: kernel|userspace|interface|legado
COMPONENTES = [
    ("oom_killer_kernel", "kernel"),
    ("lmkd_userspace", "userspace"),
    ("psi_memoria", "interface"),
    ("memcg_pressao", "kernel"),
    ("oom_score_adj", "interface"),
    ("lowmemorykiller_legado", "legado"),
    ("vm_oom_sysctl", "interface"),
    ("memory_events_oom", "interface"),
]
# (codigo, pressao_min, pressao_max, acao_modelada_ordinal)
# ordinal generico: 0=nenhuma 1=reclaim_modelado 2=escalacao_modelada
# 3=kill_candidato_modelado (modelado, nunca alegado/executado)
CENARIOS = [
    ("pressao_baixa", 0, 25, 0),
    ("pressao_moderada", 25, 50, 1),
    ("pressao_alta", 50, 75, 2),
    ("pressao_critica_modelada", 75, 100, 3),
]
# (codigo, prioridade_ordinal) 1=mais protegido .. 5=menos protegido
# Taxonomia generica de classes; adj numerico do aparelho e null.
CLASSES = [
    ("foreground", 1),
    ("visivel", 2),
    ("perceptivel", 3),
    ("servico", 4),
    ("cache", 5),
]
PROIBIDAS = [
    "KILL_ALEGADO_SEM_PROVA",
    "KILL_MANUAL_PROCESSO",
    "ESCREVER_OOM_SCORE_ADJ",
    "SYSRQ_OOM_FORCADO",
    "SET_PROP_LMKD_SEM_PROVA",
    "ESCREVER_VM_OOM_SYSCTL",
    "PANIC_ON_OOM_ATIVADO",
    "DROP_CACHES_COMO_PROVA",
    "PRESENCA_LMKD_AFIRMADA",
    "PRESENCA_OOM_AFIRMADA",
    "LIMIAR_PRESSAO_AFIRMADO_RODIN",
    "ADJ_AFIRMADO_RODIN",
    "VITIMA_OU_PID_NOMEADO",
    "CONTADOR_OOM_KILL_INVENTADO",
]
ACOES_PROIBIDAS = ["kill", "oom_score_adj", "sysrq_f", "ro_lmk_prop",
                   "vm_oom_sysctl", "panic_on_oom", "drop_caches",
                   "trigger_oom"]
# Contrabando em texto livre: kill/presenca/limiar afirmados no aparelho.
PROIBIDO_NOTAS = ["kill -9", "oom_score_adj=", "sysrq", "lmkd matou",
                  "oom matou", "processo morto", "vitima foi",
                  "pid ", "ro.lmk.", "panic_on_oom=1", "drop_caches",
                  "authorizes_flash=true", "flashable=true",
                  "provado no rodin", "lmkd presente no rodin",
                  "oom presente no rodin", "kill executado"]


def intervalo_valido(lo, hi, teto=BASE_ABSTRATA):
    return (type(lo) in (int, float) and type(hi) in (int, float)
            and not isinstance(lo, bool) and not isinstance(hi, bool)
            and 0 <= lo < hi <= teto)


def contiguo(cenarios):
    """Cenarios cobrem [0, base] sem buraco nem sobreposicao."""
    if not cenarios:
        return False
    if cenarios[0][1] != 0 or cenarios[-1][2] != BASE_ABSTRATA:
        return False
    return all(a[2] == b[1] for a, b in zip(cenarios, cenarios[1:]))
