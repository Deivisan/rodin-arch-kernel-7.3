"""Modelo offline fanotify15: fanotify/inotify, presenca null.

Taxonomia generica fsnotify/fanotify/inotify/dnotify e desenho de
ciclo de watcher (escopo, grupo/instancia, marks, leitura de eventos,
resposta de permissao, overflow, fechamento). PRESENCA NULL: nenhuma
config (FANOTIFY/INOTIFY_USER/DNOTIFY/permissoes), nenhum watcher,
mark, grupo, instancia, fd, limite sysctl ou evento e afirmado para o
rodin/MT6899 na 7.3. Desenhar != habilitar != vigiar: sem presenca
provada e autorizacao explicita, criar watcher e proibido.
"""
LANE = "w15-73-fanotify15"
KERNEL = "7.3"
SOC = "MT6899"
ROTULO = "NAO-FLASHABLE"
VEREDITO = "NO_GO_FANOTIFY15"

# (codigo, papel, suporta_permissao_desenho) -- taxonomia generica de
# desenho; permissao (allow/deny sincrono) e desenho so do fanotify,
# nunca do inotify/dnotify. Nao afirma presenca no aparelho.
MECANISMOS = [
    ("fsnotify_backend", "infra_comum", False),
    ("fanotify", "mount_filesystem_inode", True),
    ("inotify", "inode_diretorio_arquivo", False),
    ("dnotify", "diretorio_legado", False),
]
# Etapas do desenho de ciclo de watcher, em ordem obrigatoria.
ETAPAS = [
    "definir_escopo_e_eventos",
    "verificar_config_e_presenca",
    "criar_grupo_ou_instancia",
    "adicionar_marks",
    "ler_eventos_sem_bloquear_indefinido",
    "responder_permissao_se_aplicavel",
    "tratar_overflow_da_fila",
    "remover_marks_e_fechar",
]
# Limites genericos de desenho; valor no rodin e null (nunca inventar
# nem ler sysctl do aparelho nesta lane).
LIMITES = [
    "inotify_max_user_watches",
    "inotify_max_user_instances",
    "inotify_max_queued_events",
    "fanotify_max_user_groups",
    "fanotify_max_user_marks",
]
PROIBIDAS = [
    "ALEGAR_CONFIG_NOTIFY_SEM_DEFCONFIG",
    "ALEGAR_WATCHER_ATIVO_SEM_PROVA",
    "CRIAR_WATCHER_NO_APARELHO_SEM_AUTORIZACAO",
    "ADICIONAR_MARK_SEM_AUTORIZACAO",
    "RESPONDER_PERMISSAO_ALLOW_POR_PADRAO",
    "BLOQUEAR_ACESSO_VIA_PERMISSAO_SEM_DESENHO",
    "INVENTAR_LIMITE_SYSCTL",
    "AUMENTAR_LIMITE_SEM_MEDICAO",
    "IGNORAR_OVERFLOW_FILA",
    "USAR_DNOTIFY_COMO_PRINCIPAL",
    "CONFUNDIR_INOTIFY_COM_PERMISSAO",
    "VIGIAR_DIRETORIO_PRIVADO_SEM_AUTORIZACAO",
    "LER_EVENTOS_DO_APARELHO_SEM_PROVA",
    "DESABILITAR_NOTIFY_EXISTENTE_SEM_PROVA",
]
ACOES_PROIBIDAS = ["alegar_config", "alegar_watcher", "criar_watcher",
                   "adicionar_mark", "responder_permissao",
                   "inventar_limite", "aumentar_limite",
                   "ignorar_overflow", "vigiar_diretorio_privado",
                   "ler_eventos_do_aparelho"]
# Contrabando em texto livre: alegacao de presenca/watcher/uso real.
PROIBIDO_NOTAS = ["watcher ativo no rodin", "fanotify habilitado no rodin",
                  "inotify habilitado no rodin", "config_fanotify=y",
                  "config_inotify_user=y", "max_user_watches=",
                  "fanotify_init", "inotify_add_watch",
                  "authorizes_flash=true", "flashable=true",
                  "provado no rodin", "marks ativos no rodin"]


def pode_criar_watcher(presenca_provada, autorizacao_explicita):
    """Fail-closed: so com presenca provada E autorizacao, ambos True
    estritos. Nesta lane ambos sao False, logo o resultado e False."""
    return presenca_provada is True and autorizacao_explicita is True
