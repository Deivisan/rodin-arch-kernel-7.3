"""Modelo offline uffd15: userfaultfd desenho, presenca null.

Taxonomia generica userfaultfd (syscall/fd, registro opt-in de
regiao, faults missing/wp/minor, resolucao copy/zeropage/continue)
e desenho de ciclo (escopo, handler, features, latencia, reversao).
PRESENCA NULL: nenhuma config, sysctl, fd, registro, handler,
fault, pagina resolvida ou latencia e afirmado para o rodin/MT6899
na 7.3. Desenhar != registrar != tratar fault: sem presenca provada
e autorizacao explicita, registrar regiao e proibido. Userfaultfd
delega fault de pagina ao userspace; nao e swap, zram nem o fault
nativo do kernel, e handler travado pode deadlockar a thread.
"""
LANE = "w15-73-uffd15"
KERNEL = "7.3"
SOC = "MT6899"
ROTULO = "NAO-FLASHABLE"
VEREDITO = "NO_GO_UFFD15"

# (codigo, papel, exige_registro_desenho) -- taxonomia generica; so
# o registro de regiao (UFFDIO_REGISTER) e opt-in explicito.
# Nao afirma presenca, config nem features no aparelho.
MECANISMOS = [
    ("uffd_core", "syscall_e_fd_userfaultfd", False),
    ("registro_regiao", "opt_in_por_regiao", True),
    ("missing_fault", "fault_pagina_ausente", False),
    ("wp_fault", "fault_write_protect", False),
    ("minor_fault", "fault_minor", False),
    ("resolucao_ioctl", "copy_zeropage_continue", False),
]
ETAPAS = [
    "verificar_config_e_presenca",
    "definir_escopo_registro",
    "avaliar_risco_deadlock_e_latencia",
    "desenhar_handler_e_features",
    "avaliar_registro_e_ativacao",
    "monitorar_faults_e_eventos",
    "avaliar_resolucao_copy_zeropage_continue",
    "desregistrar_e_reverter",
]
# Parametros genericos de desenho; valor no rodin e null (nunca
# inventar nem ler sysctl/config do aparelho nesta lane).
PARAMETROS = [
    "unprivileged_userfaultfd", "modo_registro",
    "features_solicitadas", "tamanho_regiao_bytes",
    "page_size_bytes", "timeout_handler_ms", "politica_sigbus",
    "eventos_solicitados",
]
PROIBIDAS = [
    "ALEGAR_CONFIG_USERFAULTFD_SEM_DEFCONFIG",
    "ALEGAR_SYSCTL_UNPRIVILEGED_SEM_LEITURA",
    "ALEGAR_FAULT_SEM_PROVA",
    "ALEGAR_HANDLER_ATIVO_SEM_PROVA",
    "CRIAR_FD_USERFAULTFD_SEM_AUTORIZACAO",
    "REGISTRAR_REGIAO_SEM_AUTORIZACAO",
    "INVENTAR_MODO_REGISTRO",
    "INVENTAR_FEATURES_SOLICITADAS",
    "INVENTAR_FAULTS_MISSING_WP_MINOR",
    "IGNORAR_RISCO_DEADLOCK_HANDLER",
    "IGNORAR_LATENCIA_HANDLER",
    "IGNORAR_POLITICA_SIGBUS",
    "RESOLVER_COM_COPY_SEM_DESENHO",
    "USAR_ZEROPAGE_OU_CONTINUE_SEM_DESENHO",
    "CONFUNDIR_COM_FAULT_NATIVO_OU_SWAP",
    "DESREGISTRAR_EXISTENTE_SEM_PROVA",
]
ACOES_PROIBIDAS = ["alegar_config", "alegar_fault", "alegar_handler",
                   "criar_fd", "registrar_regiao",
                   "inventar_modo_ou_feature", "inventar_faults",
                   "ignorar_deadlock", "ignorar_latencia",
                   "resolver_sem_desenho"]
PROIBIDO_NOTAS = ["userfaultfd ativo no rodin",
                  "config_userfaultfd=y",
                  "fault tratado no rodin",
                  "handler ativo no rodin",
                  "uffdio_register no rodin",
                  "faults_missing=", "faults_wp=",
                  "authorizes_flash=true", "flashable=true",
                  "provado no rodin",
                  "fd userfaultfd criado no rodin"]


def pode_registrar_fault(presenca_provada, autorizacao_explicita):
    """Fail-closed: so com presenca provada E autorizacao, ambos True
    estritos. Nesta lane ambos sao False, logo o resultado e False."""
    return presenca_provada is True and autorizacao_explicita is True
