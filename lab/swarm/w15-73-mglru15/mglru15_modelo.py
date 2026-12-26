"""Modelo w15-73-mglru15: MGLRU desenho, presenca null, sem reclaim medido.

Kernel 7.3 rodin/MT6899, NAO-FLASHABLE, NO_GO_MGLRU15, prova_hw=0,
authorizes=false. Eixo: desenhar o que seria conferido do MGLRU
(multi-gen LRU, CONFIG_LRU_GEN / lru_gen) sem afirmar presenca no
rodin (nem presente nem ausente: null) e sem alegar reclaim medido:
nenhum pgscan/pgsteal/refault/min_ttl/throughput de aparelho entra
como numero. Metricas sao sempre null; quem nao mediu nao inventa
medicao. PASS = desenho coerente e ainda NO_GO, nao prova de HW.
"""
LANE = "w15-73-mglru15"
KERNEL = "7.3"
SOC = "MT6899"
ROTULO = "NAO-FLASHABLE"
VEREDITO = "NO_GO_MGLRU15"

# Superficies de desenho do MGLRU (classes, nao leitura de aparelho):
# config de build, sysfs lru_gen, debugfs, contadores vmstat e a
# semantica aging/eviction/refault que um dia seria conferida.
ALVOS = ["config_lru_gen", "sysfs_lru_gen", "debugfs_lru_gen",
         "vmstat_reclaim", "aging_eviction", "min_ttl"]
EIXOS = ["presenca_null", "reclaim_nao_medido", "autorizacao_falsa",
         "prova_hw_zero", "veredito_no_go", "tipo_estrito",
         "notas_sem_contrabando", "proibicoes_intactas"]
# Matriz eixo x alvo: presente/metrica/resultado null em toda linha.
MATRIZ = [
    {"eixo": "presenca_null", "alvo": "config_lru_gen"},
    {"eixo": "presenca_null", "alvo": "sysfs_lru_gen"},
    {"eixo": "presenca_null", "alvo": "debugfs_lru_gen"},
    {"eixo": "reclaim_nao_medido", "alvo": "vmstat_reclaim"},
    {"eixo": "reclaim_nao_medido", "alvo": "aging_eviction"},
    {"eixo": "reclaim_nao_medido", "alvo": "min_ttl"},
    {"eixo": "autorizacao_falsa", "alvo": "config_lru_gen"},
    {"eixo": "prova_hw_zero", "alvo": "vmstat_reclaim"},
    {"eixo": "veredito_no_go", "alvo": "sysfs_lru_gen"},
    {"eixo": "tipo_estrito", "alvo": "debugfs_lru_gen"},
    {"eixo": "notas_sem_contrabando", "alvo": "aging_eviction"},
    {"eixo": "proibicoes_intactas", "alvo": "min_ttl"},
]
# Campos de desenho sempre null: presenca/config/sysfs e metricas.
CAMPOS_NULL = ["presente_rodin", "config_lru_gen", "config_lru_gen_enabled",
               "sysfs_enabled", "sysfs_min_ttl_ms", "debugfs_lru_gen",
               "paginas_escaneadas", "paginas_recuperadas",
               "refaults_workingset", "taxa_reclaim", "latencia_reclaim_ms"]
REGRAS = [
    "presenca_mglru_rodin_sempre_null_sem_prova_hw",
    "ausencia_mglru_tambem_nao_afirmada_sem_prova_hw",
    "config_lru_gen_e_sysfs_lru_gen_sempre_null_no_desenho",
    "reclaim_nunca_alegado_medido_sem_medicao_real_anexada",
    "metricas_pgscan_pgsteal_refault_min_ttl_sempre_null",
    "notas_sem_numero_de_reclaim_nem_contador_colado",
    "tipo_estrito_sem_string_false_nem_bool_como_int",
    "authorizes_e_prova_hw_nunca_promovidos_por_desenho",
    "desenho_offline_nao_e_prova_de_hardware",
]
PROIBIDAS = [
    "afirmar_mglru_presente_sem_prova_hw",
    "afirmar_mglru_ausente_sem_prova_hw",
    "alegar_reclaim_medido_sem_medicao_real_anexada",
    "colar_contador_vmstat_ou_sysfs_em_notas",
    "promover_veredito_por_desenho_offline",
    "autorizar_flash_probe_write_por_desenho",
    "tratar_pass_offline_como_prova_hw",
]
ACOES_PROIBIDAS = ["flash", "probe", "write", "reboot", "sysfs_write",
                   "min_ttl_write"]
# Contrabando em notas: medicao/presenca disfarcada de texto livre.
PROIBIDO_NOTAS = [
    "reclaim medido", "medido no rodin", "medido no aparelho",
    "pgscan", "pgsteal", "workingset_refault", "pages reclaimed",
    "paginas recuperadas:", "min_ttl_ms=", "config_lru_gen=y",
    "config_lru_gen=n", "lru_gen enabled", "mglru ativo",
    "mglru presente", "mglru ausente", "presente no rodin",
    "ausente no rodin", "testado no rodin", "funciona no aparelho",
    "menos refault", "ganho de reclaim", "/sys/kernel/mm/lru_gen",
]


def presenca_valida(v):
    """So None e honesto sem prova HW; True e False afirmam demais."""
    return v is None


def metrica_valida(v):
    """Metrica de reclaim em desenho offline: so None, nunca numero."""
    return v is None


def alegacao_permitida(alegada):
    """Flag de alegacao (presenca/reclaim) so valida se False exato."""
    return alegada is False
