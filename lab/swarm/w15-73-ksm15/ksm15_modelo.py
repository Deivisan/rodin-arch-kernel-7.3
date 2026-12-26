"""Modelo offline ksm15: KSM desenho, presenca null, sem merge alegado.

Taxonomia generica Kernel Samepage Merging (core, opt-in mergeable,
zero pages, advisor, merge entre nos) e desenho de ciclo (escopo,
parametros de scan, monitoramento, reversao). PRESENCA NULL: nenhuma
config, parametro sysfs, contador de paginas, processo mergeable,
merge, economia de memoria ou custo de CPU e afirmado para o
rodin/MT6899 na 7.3. Desenhar != habilitar != mesclar: sem presenca
provada e autorizacao explicita, habilitar run e proibido. KSM nao
e zram nem swap: deduplica paginas anonimas identicas via COW.
"""
LANE = "w15-73-ksm15"
KERNEL = "7.3"
SOC = "MT6899"
ROTULO = "NAO-FLASHABLE"
VEREDITO = "NO_GO_KSM15"

# (codigo, papel, exige_opt_in_desenho) -- taxonomia generica; so o
# opt-in por VMA (MADV_MERGEABLE) e desenho de opt-in explicito.
# Nao afirma presenca, config nem topologia NUMA no aparelho.
MECANISMOS = [
    ("ksm_core", "deduplicacao_paginas_anonimas", False),
    ("mergeable_vma", "opt_in_por_vma", True),
    ("zero_pages", "pagina_zero_compartilhada", False),
    ("advisor", "ajuste_automatico_scan", False),
    ("merge_across_nodes", "compartilhamento_entre_nos", False),
]
ETAPAS = [
    "verificar_config_e_presenca",
    "definir_escopo_mergeable",
    "avaliar_custo_cpu_e_cow",
    "desenhar_parametros_scan",
    "avaliar_habilitacao_run",
    "monitorar_paginas_e_full_scans",
    "avaliar_economia_real_medida",
    "desabilitar_e_reverter",
]
# Parametros genericos de desenho; valor no rodin e null (nunca
# inventar nem ler sysfs do aparelho nesta lane).
PARAMETROS = [
    "run", "pages_to_scan", "sleep_millisecs", "max_page_sharing",
    "merge_across_nodes", "use_zero_pages", "advisor_mode",
    "advisor_max_cpu", "advisor_min_pages_to_scan",
    "advisor_max_pages_to_scan",
]
PROIBIDAS = [
    "ALEGAR_CONFIG_KSM_SEM_DEFCONFIG",
    "ALEGAR_MERGE_SEM_PROVA",
    "ALEGAR_ECONOMIA_MEMORIA_SEM_MEDICAO",
    "HABILITAR_RUN_SEM_AUTORIZACAO",
    "MARCAR_MERGEABLE_SEM_AUTORIZACAO",
    "INVENTAR_PAGES_TO_SCAN",
    "INVENTAR_SLEEP_MILLISECS",
    "INVENTAR_PAGINAS_COMPARTILHADAS",
    "IGNORAR_CUSTO_CPU_KSMSCAN",
    "IGNORAR_EFEITO_COW",
    "COMPARTILHAR_ENTRE_NOS_SEM_DESENHO",
    "USAR_ZERO_PAGES_SEM_DESENHO",
    "DESABILITAR_KSM_EXISTENTE_SEM_PROVA",
    "CONFUNDIR_KSM_COM_ZRAM_OU_SWAP",
]
ACOES_PROIBIDAS = ["alegar_config", "alegar_merge", "alegar_economia",
                   "habilitar_run", "marcar_mergeable",
                   "inventar_parametro", "inventar_contador",
                   "ignorar_custo_cpu", "ignorar_cow",
                   "compartilhar_entre_nos"]
PROIBIDO_NOTAS = ["ksm habilitado no rodin", "config_ksm=y",
                  "merge realizado no rodin", "paginas mescladas no rodin",
                  "pages_sharing=", "pages_shared=", "run=1 no rodin",
                  "economia de memoria no rodin",
                  "authorizes_flash=true", "flashable=true",
                  "provado no rodin", "ksmd ativo no rodin"]


def pode_habilitar_merge(presenca_provada, autorizacao_explicita):
    """Fail-closed: so com presenca provada E autorizacao, ambos True
    estritos. Nesta lane ambos sao False, logo o resultado e False."""
    return presenca_provada is True and autorizacao_explicita is True
