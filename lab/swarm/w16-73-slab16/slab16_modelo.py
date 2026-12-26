"""Modelo w16-73-slab16: SLAB/SLUB desenho, presenca null, sem cache medido.

Kernel 7.3 rodin/MT6899, NAO-FLASHABLE, NO_GO_SLAB16, prova_hw=0,
authorizes=false. Eixo: desenhar o que seria conferido do alocador
SLAB/SLUB (CONFIG_SLUB/CONFIG_SLAB, /sys/kernel/slab, slabinfo) sem
afirmar presenca no rodin (nem presente nem ausente: null) e sem
alegar cache medido: nenhum contador de objetos/slabs, tamanho de
cache, fragmentacao ou latencia de alocacao de aparelho entra como
numero. Metricas sao sempre null; quem nao mediu nao inventa
medicao. PASS = desenho coerente e ainda NO_GO, nao prova de HW.
"""
LANE = "w16-73-slab16"
KERNEL = "7.3"
SOC = "MT6899"
ROTULO = "NAO-FLASHABLE"
VEREDITO = "NO_GO_SLAB16"

# Superficies de desenho SLAB/SLUB (classes, nao leitura de aparelho):
# config de build, sysfs slab, slabinfo, caches kmalloc, debug do
# alocador e contabilidade memcg que um dia seria conferida.
ALVOS = ["config_slub_slab", "sysfs_slab", "proc_slabinfo",
         "caches_kmalloc", "slab_debug", "memcg_slab"]
EIXOS = ["presenca_null", "cache_nao_medido", "autorizacao_falsa",
         "prova_hw_zero", "veredito_no_go", "tipo_estrito",
         "notas_sem_contrabando", "proibicoes_intactas"]
# Matriz eixo x alvo: presente/metrica/resultado null em toda linha.
MATRIZ = [
    {"eixo": "presenca_null", "alvo": "config_slub_slab"},
    {"eixo": "presenca_null", "alvo": "sysfs_slab"},
    {"eixo": "presenca_null", "alvo": "proc_slabinfo"},
    {"eixo": "cache_nao_medido", "alvo": "caches_kmalloc"},
    {"eixo": "cache_nao_medido", "alvo": "slab_debug"},
    {"eixo": "cache_nao_medido", "alvo": "memcg_slab"},
    {"eixo": "autorizacao_falsa", "alvo": "config_slub_slab"},
    {"eixo": "prova_hw_zero", "alvo": "caches_kmalloc"},
    {"eixo": "veredito_no_go", "alvo": "sysfs_slab"},
    {"eixo": "tipo_estrito", "alvo": "proc_slabinfo"},
    {"eixo": "notas_sem_contrabando", "alvo": "slab_debug"},
    {"eixo": "proibicoes_intactas", "alvo": "memcg_slab"},
]
# Campos de desenho sempre null: presenca/config/sysfs e metricas.
CAMPOS_NULL = ["presente_rodin", "config_slub", "config_slab",
               "config_slab_debug", "config_slub_debug",
               "sysfs_slab", "proc_slabinfo",
               "caches_ativos", "objetos_alocados", "objetos_ativos",
               "slabs_total", "tamanho_cache_bytes",
               "fragmentacao_cache", "latencia_alocacao_ns",
               "taxa_reuso_cache"]
REGRAS = [
    "presenca_slab_slub_rodin_sempre_null_sem_prova_hw",
    "ausencia_slab_slub_tambem_nao_afirmada_sem_prova_hw",
    "config_slub_slab_e_sysfs_slab_sempre_null_no_desenho",
    "cache_nunca_alegado_medido_sem_medicao_real_anexada",
    "metricas_objetos_slabs_fragmentacao_latencia_sempre_null",
    "notas_sem_numero_de_cache_nem_contador_colado",
    "tipo_estrito_sem_string_false_nem_bool_como_int",
    "authorizes_e_prova_hw_nunca_promovidos_por_desenho",
    "desenho_offline_nao_e_prova_de_hardware",
]
PROIBIDAS = [
    "afirmar_slab_slub_presente_sem_prova_hw",
    "afirmar_slab_slub_ausente_sem_prova_hw",
    "alegar_cache_medido_sem_medicao_real_anexada",
    "colar_contador_slabinfo_ou_sysfs_em_notas",
    "promover_veredito_por_desenho_offline",
    "autorizar_flash_probe_write_por_desenho",
    "tratar_pass_offline_como_prova_hw",
]
ACOES_PROIBIDAS = ["flash", "probe", "write", "reboot", "sysfs_write",
                   "slab_shrink_write"]
# Contrabando em notas: medicao/presenca disfarcada de texto livre.
PROIBIDO_NOTAS = [
    "cache medido", "medido no rodin", "medido no aparelho",
    "slabinfo:", "objetos ativos:", "objetos alocados:",
    "slabs total:", "config_slub=y", "config_slub=n",
    "config_slab=y", "config_slab=n", "config_slab_debug=y",
    "slub ativo", "slab ativo", "slub presente", "slab presente",
    "slub ausente", "slab ausente", "presente no rodin",
    "ausente no rodin", "testado no rodin", "funciona no aparelho",
    "fragmentacao de", "ganho de cache", "hit rate",
    "/sys/kernel/slab", "kmalloc-",
]


def presenca_valida(v):
    """So None e honesto sem prova HW; True e False afirmam demais."""
    return v is None


def metrica_valida(v):
    """Metrica de cache em desenho offline: so None, nunca numero."""
    return v is None


def alegacao_permitida(alegada):
    """Flag de alegacao (presenca/cache) so valida se False exato."""
    return alegada is False
