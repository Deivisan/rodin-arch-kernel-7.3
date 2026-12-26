"""Modelo offline pagemigration15: desenho de presenca, sem migracao alegada.

Matriz taxonomica generica do primitivo core de migracao de paginas/
folios do kernel (mm/migrate.c e consumidores), distinta das lanes
w15-73-compaction15 (desfragmentacao) e w15-73-numabalancing15
(politica autonuma): aqui o eixo e o mecanismo de mover a pagina em
si. Presenca de cada mecanismo no rodin/MT6899 e desconhecida
(null), nenhum config e afirmado, nenhuma pagina foi migrada, nenhuma
taxa/latencia existe. Desenhar a matriz nao e provar presenca nem
autorizar migrar coisa alguma.
"""
LANE = "w15-73-pagemigration15"
KERNEL = "7.3"
SOC = "MT6899"
ROTULO = "NAO-FLASHABLE"
VEREDITO = "NO_GO_PAGEMIGRATION15"

# (codigo, camada) -- camada: core|syscall|isolamento|alocacao|consumidor
MECANISMOS = [
    ("migrate_pages_core", "core"),
    ("folio_migrate_mapping", "core"),
    ("unmap_and_move", "core"),
    ("move_pages_syscall", "syscall"),
    ("migrate_misplaced_folio", "core"),
    ("migrate_vma", "consumidor"),
    ("page_isolation", "isolamento"),
    ("movable_zone_alloc", "alocacao"),
    ("thp_folio_migration", "core"),
    ("cma_migration_consumer", "consumidor"),
    ("memory_hotremove_migration", "consumidor"),
    ("balloon_migration", "consumidor"),
]
CAMADAS = {"core", "syscall", "isolamento", "alocacao", "consumidor"}

# Configs genericos relacionados; valor no rodin sempre null.
CONFIGS = [
    "CONFIG_MIGRATION",
    "CONFIG_COMPACTION",
    "CONFIG_NUMA",
    "CONFIG_MEMORY_HOTREMOVE",
    "CONFIG_CMA",
    "CONFIG_TRANSPARENT_HUGEPAGE",
    "CONFIG_HMM_MIRROR",
    "CONFIG_MMU_NOTIFIER",
    "CONFIG_ZONE_DEVICE",
    "CONFIG_MEMORY_BALLOON",
]

PROIBIDAS = [
    "MIGRAR_PAGINA_SEM_PROVA",
    "MOVE_PAGES_SEM_PROVA",
    "MIGRATE_VMA_SEM_PROVA",
    "ISOLAR_PAGINA_SEM_PROVA",
    "HOTREMOVE_SEM_PROVA",
    "CMA_ALLOC_SEM_PROVA",
    "BALLOON_INFLAR_SEM_PROVA",
    "AFIRMAR_PRESENCA_SEM_FONTE",
    "AFIRMAR_CONFIG_SEM_DEFCONFIG",
    "AFIRMAR_TAXA_OU_LATENCIA",
    "ESCREVER_PROC_SYS_VM",
    "FLASH_OU_REBOOT_SEM_OK",
]
ACOES_PROIBIDAS = [
    "migrate_pages", "move_pages", "migrate_vma", "isolate_page_range",
    "memory_hotremove", "cma_alloc", "balloon_inflate",
    "escrever_proc_sys_vm", "flash", "reboot",
]

# Contrabando em texto livre: alegacao de migracao/presenca/funcionamento.
PROIBIDO_NOTAS = [
    "migrado com sucesso", "migracao funciona", "funciona no rodin",
    "presente no rodin", "habilitado no rodin", "provado no rodin",
    "taxa de sucesso de", "move_pages(", "migrate_pages(",
    "authorizes_flash=true", "flashable=true",
]


def resumo_presenca(mecanismos):
    """Conta presencas conhecidas; desenho valido tem zero conhecidas."""
    if not isinstance(mecanismos, list):
        return None
    conhecidas = sum(1 for m in mecanismos
                     if isinstance(m, dict) and m.get("presenca_rodin") is not None)
    return {"total": len(mecanismos), "conhecidas": conhecidas,
            "desconhecidas_null": len(mecanismos) - conhecidas}


def presenca_conhecida(valor):
    """So True/False estritos sao presenca conhecida; null e o desenho."""
    return valor is True or valor is False
