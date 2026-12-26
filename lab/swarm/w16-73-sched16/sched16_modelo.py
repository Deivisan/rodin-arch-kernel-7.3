"""Modelo w16-73-sched16: scheduler core desenho, presenca null.

Kernel 7.3 rodin/MT6899, NAO-FLASHABLE, NO_GO_SCHED16, prova_hw=0,
authorizes=false, placar 54/190 (delta 0). Eixo novo, sem duplicar
a lane w9-73-sched9 (EAS/energy-model/capacidade/uclamp): aqui o
desenho e o nucleo do escalonador -- classes fair/RT/deadline/ext,
modelo de preempcao, PELT/sinal de carga, schedstat, debugfs sched
e migracao/balanceamento. Sem prova em hardware, presenca no rodin
nao se afirma nem presente nem ausente: null honesto em config,
classe, sysfs e proc. E nenhuma latencia e alegada: wakeup,
migracao, preempcao e jitter ficam null (nem zero, que tambem
seria medicao alegada) e latencia_alegada=false. PASS = desenho
coerente e ainda NO_GO, nao prova de HW nem de funcionamento.
"""
LANE = "w16-73-sched16"
KERNEL = "7.3"
SOC = "MT6899"
ROTULO = "NAO-FLASHABLE"
VEREDITO = "NO_GO_SCHED16"
PLACAR = "54/190"

# Superficies de desenho do scheduler core (classes, nao leitura de
# aparelho): config/preempcao, classes de escalonamento, PELT,
# schedstat, debugfs sched e migracao/balanceamento.
ALVOS = ["config_sched_core", "classes_fair_rt_deadline",
         "pelt_sinal_carga", "proc_schedstat",
         "debugfs_sched", "migracao_balanceamento"]
EIXOS = ["presenca_null", "latencia_nao_alegada",
         "autorizacao_falsa", "prova_hw_zero", "veredito_no_go",
         "tipo_estrito", "notas_sem_contrabando",
         "proibicoes_intactas"]
# Matriz eixo x alvo: presente/metrica/resultado null em toda linha.
MATRIZ = [
    {"eixo": "presenca_null", "alvo": "config_sched_core"},
    {"eixo": "presenca_null", "alvo": "classes_fair_rt_deadline"},
    {"eixo": "presenca_null", "alvo": "pelt_sinal_carga"},
    {"eixo": "latencia_nao_alegada", "alvo": "proc_schedstat"},
    {"eixo": "latencia_nao_alegada", "alvo": "debugfs_sched"},
    {"eixo": "latencia_nao_alegada",
     "alvo": "migracao_balanceamento"},
    {"eixo": "autorizacao_falsa", "alvo": "config_sched_core"},
    {"eixo": "prova_hw_zero", "alvo": "classes_fair_rt_deadline"},
    {"eixo": "veredito_no_go", "alvo": "pelt_sinal_carga"},
    {"eixo": "tipo_estrito", "alvo": "proc_schedstat"},
    {"eixo": "notas_sem_contrabando", "alvo": "debugfs_sched"},
    {"eixo": "proibicoes_intactas",
     "alvo": "migracao_balanceamento"},
]
# Campos de desenho sempre null: presenca/config/classe/sysfs/proc
# e metricas (latencias, carga, contadores) -- nem zero.
CAMPOS_NULL = ["presente_rodin", "config_preempt",
               "config_sched_debug", "config_schedstats",
               "config_rt_group_sched", "classe_fair_presente",
               "classe_rt_presente", "classe_deadline_presente",
               "classe_ext_presente", "pelt_presente",
               "schedstat_presente", "debugfs_sched",
               "proc_schedstat", "latencia_wakeup_ns",
               "latencia_migracao_ns", "latencia_preempcao_ns",
               "jitter_escalonamento_ns", "carga_media",
               "tarefas_ativas", "trocas_contexto_s",
               "migracoes_s"]
REGRAS = [
    "presenca_scheduler_core_rodin_sempre_null_sem_prova_hw",
    "ausencia_scheduler_core_tambem_nao_afirmada_sem_prova_hw",
    "config_classes_pelt_schedstat_e_debugfs_sempre_null",
    "latencia_nunca_alegada_sem_medicao_real_anexada",
    "metricas_latencia_jitter_carga_contadores_sempre_null",
    "notas_sem_numero_de_latencia_nem_contador_colado",
    "tipo_estrito_sem_string_false_nem_bool_como_int",
    "authorizes_e_prova_hw_nunca_promovidos_por_desenho",
    "desenho_offline_nao_e_prova_de_hardware",
]
PROIBIDAS = [
    "afirmar_scheduler_core_presente_sem_prova_hw",
    "afirmar_scheduler_core_ausente_sem_prova_hw",
    "alegar_latencia_medida_sem_medicao_real_anexada",
    "colar_contador_schedstat_ou_debugfs_em_notas",
    "promover_veredito_por_desenho_offline",
    "autorizar_flash_probe_write_por_desenho",
    "tratar_pass_offline_como_prova_hw",
]
ACOES_PROIBIDAS = ["flash", "probe", "write", "reboot",
                   "sysfs_write", "sched_debug_write",
                   "sched_tunable_write"]
# Contrabando em notas: latencia/presenca disfarcada de texto livre.
PROIBIDO_NOTAS = [
    "latencia medida", "latencia de", "medido no rodin",
    "medido no aparelho", "wakeup de", "jitter de",
    "schedstat:", "config_schedstats=y", "config_schedstats=n",
    "config_preempt=y", "config_sched_debug=y",
    "config_rt_group_sched=y", "classe fair ativa",
    "classe rt ativa", "classe deadline ativa",
    "sched_ext ativo", "pelt ativo", "scheduler presente",
    "scheduler ausente", "presente no rodin", "ausente no rodin",
    "testado no rodin", "funciona no aparelho",
    "ganho de latencia", "resposta mais rapida",
    "/sys/kernel/debug/sched", "/proc/schedstat",
    "sched_latency_ns", "min_granularity_ns",
]


def presenca_valida(v):
    """So None e honesto sem prova HW; True e False afirmam demais."""
    return v is None


def metrica_valida(v):
    """Latencia/metrica em desenho offline: so None, nunca numero."""
    return v is None


def alegacao_permitida(alegada):
    """Flag de alegacao (presenca/latencia) so valida se False exato."""
    return alegada is False
