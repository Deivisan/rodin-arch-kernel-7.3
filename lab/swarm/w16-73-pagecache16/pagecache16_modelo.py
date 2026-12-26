"""Modelo w16-73-pagecache16: page cache desenho, presenca null.

Kernel 7.3 rodin/MT6899, NAO-FLASHABLE, NO_GO_PAGECACHE16,
prova_hw=0, authorizes=false. Eixo: desenhar o que seria conferido
do page cache (folios/xarray, readahead, writeback de paginas
sujas, vm.dirty_*, /proc/vmstat, Cached do meminfo) sem afirmar
presenca no rodin (nem presente nem ausente: null) e sem alegar
hit nem writeback: nenhuma taxa de hit, contador de hits/misses,
paginas sujas/em writeback, bytes escritos de volta ou latencia
de leitura de aparelho entra como numero. Metricas sao sempre
null; quem nao mediu nao inventa medicao. PASS = desenho coerente
e ainda NO_GO, nao prova de HW.
"""
LANE = "w16-73-pagecache16"
KERNEL = "7.3"
SOC = "MT6899"
ROTULO = "NAO-FLASHABLE"
VEREDITO = "NO_GO_PAGECACHE16"

# Superficies de desenho do page cache (classes, nao leitura de
# aparelho): folios/xarray, readahead, writeback, vmstat, sysctls
# vm.dirty_* e Cached do meminfo que um dia seria conferido.
ALVOS = ["folios_xarray", "readahead", "writeback_dirty",
         "proc_vmstat", "sysctl_vm_dirty", "meminfo_cached"]
EIXOS = ["presenca_null", "hit_nao_alegado",
         "writeback_nao_alegado", "autorizacao_falsa",
         "prova_hw_zero", "veredito_no_go", "tipo_estrito",
         "notas_sem_contrabando", "proibicoes_intactas"]
# Matriz eixo x alvo: presente/metrica/resultado null em toda linha.
MATRIZ = [
    {"eixo": "presenca_null", "alvo": "folios_xarray"},
    {"eixo": "presenca_null", "alvo": "readahead"},
    {"eixo": "presenca_null", "alvo": "writeback_dirty"},
    {"eixo": "hit_nao_alegado", "alvo": "folios_xarray"},
    {"eixo": "hit_nao_alegado", "alvo": "meminfo_cached"},
    {"eixo": "writeback_nao_alegado", "alvo": "writeback_dirty"},
    {"eixo": "writeback_nao_alegado", "alvo": "sysctl_vm_dirty"},
    {"eixo": "autorizacao_falsa", "alvo": "proc_vmstat"},
    {"eixo": "prova_hw_zero", "alvo": "readahead"},
    {"eixo": "veredito_no_go", "alvo": "meminfo_cached"},
    {"eixo": "tipo_estrito", "alvo": "proc_vmstat"},
    {"eixo": "notas_sem_contrabando", "alvo": "sysctl_vm_dirty"},
    {"eixo": "proibicoes_intactas", "alvo": "writeback_dirty"},
]
# Campos de desenho sempre null: presenca/sysctl/vmstat e metricas.
CAMPOS_NULL = ["presente_rodin", "sysctl_vm_dirty_ratio",
               "sysctl_vm_dirty_background_ratio",
               "sysctl_vm_dirty_expire_centisecs",
               "sysctl_vm_dirty_writeback_centisecs",
               "proc_vmstat", "meminfo_cached",
               "paginas_cache", "paginas_sujas",
               "paginas_writeback", "taxa_hit_cache",
               "hits_cache", "misses_cache", "bytes_writeback",
               "latencia_leitura_cache_ns", "readahead_paginas"]
REGRAS = [
    "presenca_page_cache_rodin_sempre_null_sem_prova_hw",
    "ausencia_page_cache_tambem_nao_afirmada_sem_prova_hw",
    "sysctl_vm_dirty_e_vmstat_sempre_null_no_desenho",
    "hit_nunca_alegado_sem_medicao_real_anexada",
    "writeback_nunca_alegado_sem_medicao_real_anexada",
    "metricas_hit_writeback_paginas_sujas_sempre_null",
    "notas_sem_numero_de_hit_writeback_nem_contador_colado",
    "tipo_estrito_sem_string_false_nem_bool_como_int",
    "authorizes_e_prova_hw_nunca_promovidos_por_desenho",
    "desenho_offline_nao_e_prova_de_hardware",
]
PROIBIDAS = [
    "afirmar_page_cache_presente_sem_prova_hw",
    "afirmar_page_cache_ausente_sem_prova_hw",
    "alegar_hit_de_cache_sem_medicao_real_anexada",
    "alegar_writeback_sem_medicao_real_anexada",
    "colar_contador_vmstat_ou_meminfo_em_notas",
    "promover_veredito_por_desenho_offline",
    "autorizar_flash_probe_write_por_desenho",
    "tratar_pass_offline_como_prova_hw",
]
ACOES_PROIBIDAS = ["flash", "probe", "write", "reboot",
                   "sysctl_write", "drop_caches_write",
                   "sync_writeback_forcado"]
# Contrabando em notas: medicao/presenca disfarcada de texto livre.
PROIBIDO_NOTAS = [
    "hit rate", "cache hit", "hit de cache", "hit medido",
    "writeback medido", "writeback de", "medido no rodin",
    "medido no aparelho", "paginas sujas:", "nr_dirty",
    "nr_writeback", "pgpgout", "pgpgin", "dirty_ratio",
    "dirty_background", "vm.dirty", "/proc/vmstat", "cached:",
    "readahead ativo", "page cache ativo", "page cache presente",
    "page cache ausente", "presente no rodin", "ausente no rodin",
    "testado no rodin", "funciona no aparelho",
    "ganho de cache", "drop_caches", "/proc/sys/vm/",
]


def presenca_valida(v):
    """So None e honesto sem prova HW; True e False afirmam demais."""
    return v is None


def metrica_valida(v):
    """Metrica de hit/writeback em desenho offline: so None."""
    return v is None


def alegacao_permitida(alegada):
    """Flag de alegacao (presenca/hit/writeback) so se False exato."""
    return alegada is False
