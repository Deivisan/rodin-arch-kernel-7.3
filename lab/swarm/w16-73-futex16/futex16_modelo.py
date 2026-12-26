"""Modelo w16-73-futex16: futex desenho, presenca null, sem contencao alegada.

Kernel 7.3 rodin/MT6899, NAO-FLASHABLE, NO_GO_FUTEX16, prova_hw=0,
authorizes=false. Eixo: desenhar o que seria conferido do futex
(CONFIG_FUTEX/CONFIG_FUTEX_PI, syscall futex/futex_waitv, wait/wake,
PI futex, robust list) sem afirmar presenca no rodin (nem presente
nem ausente: null) e sem alegar contencao: nenhum contador de
threads esperando, eventos de contencao, wakeups/requeues ou
latencia wait/wake de aparelho entra como numero. Metricas sao
sempre null; quem nao mediu nao inventa medicao nem contencao.
PASS = desenho coerente e ainda NO_GO, nao prova de HW.
"""
LANE = "w16-73-futex16"
KERNEL = "7.3"
SOC = "MT6899"
ROTULO = "NAO-FLASHABLE"
VEREDITO = "NO_GO_FUTEX16"

# Superficies de desenho futex (classes, nao leitura de aparelho):
# config de build, syscall futex, wait/wake, PI futex, robust list
# e futex2/futex_waitv que um dia seriam conferidos.
ALVOS = ["config_futex", "syscall_futex", "futex_wait_wake",
         "pi_futex", "robust_list", "futex2_waitv"]
EIXOS = ["presenca_null", "contencao_nao_alegada", "autorizacao_falsa",
         "prova_hw_zero", "veredito_no_go", "tipo_estrito",
         "notas_sem_contrabando", "proibicoes_intactas"]
# Matriz eixo x alvo: presente/metrica/resultado null em toda linha.
MATRIZ = [
    {"eixo": "presenca_null", "alvo": "config_futex"},
    {"eixo": "presenca_null", "alvo": "syscall_futex"},
    {"eixo": "presenca_null", "alvo": "futex_wait_wake"},
    {"eixo": "contencao_nao_alegada", "alvo": "futex_wait_wake"},
    {"eixo": "contencao_nao_alegada", "alvo": "pi_futex"},
    {"eixo": "contencao_nao_alegada", "alvo": "robust_list"},
    {"eixo": "autorizacao_falsa", "alvo": "config_futex"},
    {"eixo": "prova_hw_zero", "alvo": "futex2_waitv"},
    {"eixo": "veredito_no_go", "alvo": "syscall_futex"},
    {"eixo": "tipo_estrito", "alvo": "pi_futex"},
    {"eixo": "notas_sem_contrabando", "alvo": "robust_list"},
    {"eixo": "proibicoes_intactas", "alvo": "futex2_waitv"},
]
# Campos de desenho sempre null: presenca/config/syscall e metricas.
CAMPOS_NULL = ["presente_rodin", "config_futex", "config_futex_pi",
               "config_futex2", "syscall_futex", "syscall_futex_waitv",
               "threads_esperando", "eventos_contencao",
               "wakeups_total", "requeues_total",
               "latencia_wait_ns", "latencia_wake_ns",
               "taxa_contencao", "hash_buckets_ocupados",
               "pi_waiters_total"]
REGRAS = [
    "presenca_futex_rodin_sempre_null_sem_prova_hw",
    "ausencia_futex_tambem_nao_afirmada_sem_prova_hw",
    "config_futex_e_syscall_futex_sempre_null_no_desenho",
    "contencao_nunca_alegada_sem_medicao_real_anexada",
    "metricas_waiters_wakeups_latencia_sempre_null",
    "notas_sem_numero_de_contencao_nem_contador_colado",
    "tipo_estrito_sem_string_false_nem_bool_como_int",
    "authorizes_e_prova_hw_nunca_promovidos_por_desenho",
    "desenho_offline_nao_e_prova_de_hardware",
]
PROIBIDAS = [
    "afirmar_futex_presente_sem_prova_hw",
    "afirmar_futex_ausente_sem_prova_hw",
    "alegar_contencao_sem_medicao_real_anexada",
    "colar_contador_waiters_ou_wakeups_em_notas",
    "promover_veredito_por_desenho_offline",
    "autorizar_flash_probe_write_por_desenho",
    "tratar_pass_offline_como_prova_hw",
]
ACOES_PROIBIDAS = ["flash", "probe", "write", "reboot", "sysfs_write",
                   "futex_benchmark_hw"]
# Contrabando em notas: medicao/presenca disfarcada de texto livre.
PROIBIDO_NOTAS = [
    "contencao medida", "contenção medida", "medido no rodin",
    "medido no aparelho", "waiters:", "threads esperando:",
    "wakeups:", "requeues:", "config_futex=y", "config_futex=n",
    "config_futex_pi=y", "config_futex_pi=n", "futex ativo",
    "futex presente", "futex ausente", "presente no rodin",
    "ausente no rodin", "testado no rodin", "funciona no aparelho",
    "latencia de", "latência de", "taxa de contencao de",
    "futex_wait", "futex_wake", "futex(",
]


def presenca_valida(v):
    """So None e honesto sem prova HW; True e False afirmam demais."""
    return v is None


def metrica_valida(v):
    """Metrica de contencao em desenho offline: so None, nunca numero."""
    return v is None


def alegacao_permitida(alegada):
    """Flag de alegacao (presenca/contencao) so valida se False exato."""
    return alegada is False
