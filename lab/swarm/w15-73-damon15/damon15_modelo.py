"""Modelo offline damon15: DAMON/DAMOS, presenca null.

Taxonomia generica DAMON (core, vaddr, paddr, sysfs, esquemas DAMOS,
reclaim, lru_sort) e desenho de ciclo de monitoramento (alvo,
contexto/regioes, intervalos, kdamond, acao, parada). PRESENCA NULL:
nenhuma config (DAMON/VADDR/PADDR/SYSFS/RECLAIM/LRU_SORT), nenhum
contexto, regiao, alvo, intervalo, esquema ou kdamond e afirmado para
o rodin/MT6899 na 7.3, e nenhum monitoramento e alegado. Desenhar !=
habilitar != monitorar != aplicar acao (reclaim/pageout/LRU).
"""
LANE = "w15-73-damon15"
KERNEL = "7.3"
SOC = "MT6899"
ROTULO = "NAO-FLASHABLE"
VEREDITO = "NO_GO_DAMON15"

# (codigo, papel, aplica_acao_desenho) -- taxonomia generica de
# desenho; acao sobre paginas (DAMOS/reclaim/lru_sort) e desenho so
# dessas linhas, nunca do core/vaddr/paddr/sysfs. Nao afirma presenca.
COMPONENTES = [
    ("damon_core", "infra_amostragem_regioes", False),
    ("damon_vaddr", "espaco_endereco_virtual", False),
    ("damon_paddr", "espaco_endereco_fisico", False),
    ("damon_sysfs", "interface_controle", False),
    ("damos_esquemas", "acao_por_regiao", True),
    ("damon_reclaim", "recuperacao_memoria", True),
    ("damon_lru_sort", "ordenacao_lru", True),
]
# Etapas do desenho de ciclo de monitoramento, em ordem obrigatoria;
# parar/limpar e sempre a ultima, acao so depois de amostrar/agregar.
ETAPAS = [
    "definir_alvo_e_intervalos",
    "verificar_config_e_presenca",
    "criar_contexto_e_regioes",
    "definir_esquemas_damos_se_aplicavel",
    "iniciar_kdamond",
    "amostrar_e_agregar_sem_bloquear",
    "aplicar_acao_damos_se_autorizado",
    "parar_kdamond_e_limpar",
]
# Parametros genericos de desenho; valor no rodin e null (nunca
# inventar nem ler sysfs/debugfs do aparelho nesta lane).
LIMITES = [
    "damon_sampling_interval",
    "damon_aggregation_interval",
    "damon_regions_update_interval",
    "damon_min_region_sz",
    "damon_max_region_sz",
    "damos_quota",
    "damos_watermarks",
]
PROIBIDAS = [
    "ALEGAR_CONFIG_DAMON_SEM_DEFCONFIG",
    "ALEGAR_MONITORAMENTO_ATIVO_SEM_PROVA",
    "CRIAR_CONTEXTO_NO_APARELHO_SEM_AUTORIZACAO",
    "INICIAR_KDAMOND_SEM_AUTORIZACAO",
    "APLICAR_ESQUEMA_DAMOS_SEM_DESENHO",
    "RECLAMAR_PAGINAS_VIA_DAMON_RECLAIM_SEM_MEDICAO",
    "ORDENAR_LRU_VIA_DAMON_SEM_MEDICAO",
    "INVENTAR_INTERVALO_AMOSTRAGEM",
    "INVENTAR_TAMANHO_REGIAO",
    "MONITORAR_PROCESSO_PRIVADO_SEM_AUTORIZACAO",
    "LER_ESTATISTICAS_DO_APARELHO_SEM_PROVA",
    "DESABILITAR_DAMON_EXISTENTE_SEM_PROVA",
    "CONFUNDIR_DAMON_COM_MGLRU",
    "USAR_PADDR_SEM_JUSTIFICATIVA",
    "IGNORAR_SOBRECARGA_AMOSTRAGEM",
]
ACOES_PROIBIDAS = ["alegar_config", "alegar_monitoramento",
                   "criar_contexto", "iniciar_kdamond",
                   "aplicar_esquema", "reclamar_paginas",
                   "inventar_intervalo", "monitorar_processo_privado",
                   "ler_estatisticas_do_aparelho"]
# Contrabando em texto livre: alegacao de presenca/monitoramento/uso.
PROIBIDO_NOTAS = ["damon ativo no rodin", "monitoramento ativo no rodin",
                  "damon habilitado no rodin", "config_damon=y",
                  "config_damon_vaddr=y", "config_damon_reclaim=y",
                  "kdamond rodando no rodin", "sampling_interval=",
                  "damon_reclaim habilitado no rodin",
                  "authorizes_flash=true", "flashable=true",
                  "provado no rodin", "regioes monitoradas no rodin"]


def pode_monitorar(presenca_provada, autorizacao_explicita):
    """Fail-closed: so com presenca provada E autorizacao, ambos True
    estritos. Nesta lane ambos sao False, logo o resultado e False."""
    return presenca_provada is True and autorizacao_explicita is True


def pode_aplicar_acao(presenca_provada, autorizacao_explicita,
                      desenho_aprovado):
    """Acao DAMOS (reclaim/pageout/LRU) exige ainda desenho aprovado;
    qualquer entrada nao-True estrita bloqueia."""
    return (presenca_provada is True and autorizacao_explicita is True
            and desenho_aprovado is True)
