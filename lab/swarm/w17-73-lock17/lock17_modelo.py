"""Modelo w17-73-lock17: file lock desenho, presenca null, sem lock alegado.

Kernel 7.3 rodin/MT6899, NAO-FLASHABLE, NO_GO_LOCK17, prova_hw=0,
authorizes=false. Eixo: desenhar o que seria conferido de file
locking (POSIX record lock via fcntl, OFD lock, flock BSD, lockf,
file lease, /proc/locks) sem afirmar presenca no rodin (nem
presente nem ausente: null) e sem alegar lock algum: nenhum lock
adquirido, holder, waiter, conflito, deadlock ou latencia de
aquisicao de aparelho entra como numero ou fato. Metricas sao
sempre null; quem nao travou nao inventa lock nem ausencia dele.
PASS = desenho coerente e ainda NO_GO, nao prova de HW.
"""
LANE = "w17-73-lock17"
KERNEL = "7.3"
SOC = "MT6899"
ROTULO = "NAO-FLASHABLE"
VEREDITO = "NO_GO_LOCK17"

# Superficies de desenho file lock (classes, nao leitura de aparelho):
# POSIX record lock, OFD lock, flock BSD, lockf, lease e /proc/locks
# que um dia seriam conferidos. Nomear a classe nao afirma suporte.
ALVOS = ["posix_record_lock", "ofd_lock", "flock_bsd",
         "lockf_posix", "file_lease", "proc_locks"]
EIXOS = ["presenca_null", "lock_nao_alegado", "autorizacao_falsa",
         "prova_hw_zero", "veredito_no_go", "tipo_estrito",
         "notas_sem_contrabando", "proibicoes_intactas"]
# Matriz eixo x alvo: presente/metrica/resultado null em toda linha.
MATRIZ = [
    {"eixo": "presenca_null", "alvo": "posix_record_lock"},
    {"eixo": "presenca_null", "alvo": "ofd_lock"},
    {"eixo": "presenca_null", "alvo": "flock_bsd"},
    {"eixo": "lock_nao_alegado", "alvo": "posix_record_lock"},
    {"eixo": "lock_nao_alegado", "alvo": "ofd_lock"},
    {"eixo": "lock_nao_alegado", "alvo": "file_lease"},
    {"eixo": "autorizacao_falsa", "alvo": "flock_bsd"},
    {"eixo": "prova_hw_zero", "alvo": "proc_locks"},
    {"eixo": "veredito_no_go", "alvo": "lockf_posix"},
    {"eixo": "tipo_estrito", "alvo": "ofd_lock"},
    {"eixo": "notas_sem_contrabando", "alvo": "file_lease"},
    {"eixo": "proibicoes_intactas", "alvo": "proc_locks"},
]
# Campos de desenho sempre null: presenca/suporte/syscall e metricas.
# Nem zero: zero locks/waiters afirmaria ausencia sem medir.
CAMPOS_NULL = ["presente_rodin", "config_file_locking",
               "syscall_flock", "syscall_fcntl_lock",
               "suporte_posix_lock", "suporte_ofd_lock",
               "suporte_flock_bsd", "suporte_file_lease",
               "proc_locks_presente",
               "locks_ativos_total", "locks_bloqueados_total",
               "waiters_total", "conflitos_total",
               "deadlocks_detectados", "unlocks_total",
               "leases_ativos_total", "proc_locks_linhas",
               "latencia_aquisicao_ns", "tempo_espera_ns",
               "taxa_conflito"]
REGRAS = [
    "presenca_file_lock_rodin_sempre_null_sem_prova_hw",
    "ausencia_file_lock_tambem_nao_afirmada_sem_prova_hw",
    "suporte_posix_ofd_flock_lease_sempre_null_no_desenho",
    "lock_nunca_alegado_sem_execucao_real_anexada",
    "metricas_locks_waiters_conflitos_latencia_sempre_null",
    "notas_sem_numero_de_lock_nem_holder_colado",
    "tipo_estrito_sem_string_false_nem_bool_como_int",
    "authorizes_e_prova_hw_nunca_promovidos_por_desenho",
    "desenho_offline_nao_e_prova_de_hardware",
]
PROIBIDAS = [
    "afirmar_file_lock_presente_sem_prova_hw",
    "afirmar_file_lock_ausente_sem_prova_hw",
    "alegar_lock_adquirido_sem_execucao_real_anexada",
    "colar_contador_locks_ou_waiters_em_notas",
    "promover_veredito_por_desenho_offline",
    "autorizar_flash_probe_write_por_desenho",
    "tratar_pass_offline_como_prova_hw",
]
ACOES_PROIBIDAS = ["flash", "probe", "write", "reboot", "sysfs_write",
                   "file_lock_benchmark_hw"]
# Contrabando em notas: lock/presenca disfarcados de texto livre.
PROIBIDO_NOTAS = [
    "lock adquirido", "lock held", "lock travado", "arquivo travado",
    "travado no rodin", "medido no rodin", "medido no aparelho",
    "locks ativos:", "locks:", "waiters:", "conflitos:",
    "holder:", "deadlock detectado", "deadlocks:",
    "config_file_locking=y", "config_file_locking=n",
    "flock ativo", "file lock presente", "file lock ausente",
    "presente no rodin", "ausente no rodin",
    "testado no rodin", "funciona no aparelho",
    "/proc/locks:", "latencia de", "latência de",
    "taxa de conflito de", "flock(", "lockf(", "f_setlk",
    "f_ofd_setlk", "f_setlease",
]


def presenca_valida(v):
    """So None e honesto sem prova HW; True e False afirmam demais."""
    return v is None


def metrica_valida(v):
    """Metrica/suporte de lock em desenho offline: so None, nunca numero."""
    return v is None


def alegacao_permitida(alegada):
    """Flag de alegacao (presenca/lock) so valida se False exato."""
    return alegada is False
