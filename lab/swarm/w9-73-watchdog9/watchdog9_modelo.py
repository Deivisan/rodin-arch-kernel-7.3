"""Modelo offline w9-73-watchdog9: WDT implicito, nowayout, nunca armar.

Fatos herdados (lanes DT/defconfig/boot 7.3): no `watchdog` implicito
sem status disabled e clocks desconhecidos (pode_okay=desconhecido,
risco sinalizado, nunca promovido); WATCHDOG/MTK_WATCHDOG=y e proposta
de defconfig, nao prova; watchdog do bootloader e pet no kernel sem
fonte primaria. Eixo novo: desenhar timeout/pretimeout/nowayout como
decisao previa ao armar -- valores seguem null e nada e armado.
"""
LANE, KERNEL, SOC = "w9-73-watchdog9", "7.3", "MT6899"
ROTULO, VEREDITO = "NAO-FLASHABLE", "NO_GO_WATCHDOG9"

RISCOS = ["IMPLICITO_SEM_CLOCKS", "BOOTLOADER_ARMOU_DESCONHECIDO",
          "TIMEOUT_DESCONHECIDO", "PRETIMEOUT_DESCONHECIDO",
          "NOWAYOUT_IRREVERSIVEL", "PET_AUSENTE_SE_ARMADO",
          "RESET_SEM_AVISO", "CLOCK_GATED_COM_WDT_VIVO"]
ESTADOS = ["desarmado_desconhecido", "armado", "pet_periodico",
           "pretimeout", "timeout_reset", "parado"]
# Transicoes apenas de desenho (executavel=False em todas). Com
# nowayout ligado, armado->parado nao existe: fechar nao desarma.
TRANSICOES = [
    ("desarmado_desconhecido", "armado", True),
    ("armado", "pet_periodico", True),
    ("pet_periodico", "armado", True),
    ("armado", "pretimeout", True),
    ("pretimeout", "timeout_reset", True),
    ("armado", "timeout_reset", True),
    ("armado", "parado", True),        # so sem nowayout; ver guarda
    ("pretimeout", "parado", False),   # tarde demais p/ parar
    ("timeout_reset", "parado", False),
    ("timeout_reset", "armado", False),
]
GATES_ARMAR = ["clocks_fechados_fonte_primaria",
               "timeout_fonte_primaria", "pretimeout_fonte_primaria",
               "nowayout_decidido_e_registrado",
               "handoff_bootloader_conhecido",
               "pet_kernel_provado_offline",
               "janela_hw_autorizada", "ok_explicito_deivison"]
PROIBIDAS = ["ARMAR_WDT", "PET_WDT", "SET_TIMEOUT", "SET_PRETIMEOUT",
             "SET_NOWAYOUT", "STATUS_OKAY_WATCHDOG", "ABRIR_DEV_WATCHDOG",
             "IOCTL_WDIOC", "ESCREVER_SYSFS_WDT", "DESARMAR_WDT",
             "TESTAR_TIMEOUT_RESET", "IMPORTAR_TIMEOUT_VENDOR"]
ACOES_PROIBIDAS = ["armar-wdt", "pet-wdt", "set-timeout",
                   "set-pretimeout", "set-nowayout", "status-okay",
                   "abrir-dev-watchdog", "ioctl-wdioc", "sysfs-wdt",
                   "desarmar-wdt", "testar-reset", "flash", "reboot",
                   "fastboot", "ufs-write", "gpt-write", "merge-main",
                   "force-push"]
PROIBIDO_NOTAS = ("watchdog", "timeout de", "segundos", "nowayout=1",
                  "nowayout=true")


def risco_implicito(status, clocks):
    """Implicito + clocks desconhecidos = alto; nunca 'seguro'."""
    if status == "implicito_sem_disabled" and clocks == "desconhecidos":
        return "alto"
    if status == "disabled" and clocks == "desconhecidos":
        return "medio"
    return "desconhecido"  # sem fonte primaria, nunca rebaixa p/ baixo


def relacao_timeout(timeout_s, pretimeout_s):
    """None se qualquer valor e null (desconhecido); senao pre<timeout."""
    if timeout_s is None or pretimeout_s is None:
        return None
    if type(timeout_s) is bool or type(pretimeout_s) is bool:
        return False
    if not isinstance(timeout_s, (int, float)):
        return False
    if not isinstance(pretimeout_s, (int, float)):
        return False
    return 0 <= pretimeout_s < timeout_s


def transicao_desenho(de, para, nowayout):
    """Desenho generico; nowayout=True remove armado->parado.

    Retorna None se nowayout e desconhecido (null) e a transicao
    depende dele -- decidir nowayout vem antes de armar, sempre.
    """
    tabela = {(a, b): ok for a, b, ok in TRANSICOES}
    if (de, para) not in tabela:
        return False
    if para == "parado" and de == "armado":
        if nowayout is None:
            return None
        return nowayout is False
    return tabela[(de, para)]


def pode_armar(gates):
    """So com todos os gates True estritos; dict parcial = False."""
    if not isinstance(gates, dict) or set(gates) != set(GATES_ARMAR):
        return False
    return all(gates[g] is True for g in GATES_ARMAR)
