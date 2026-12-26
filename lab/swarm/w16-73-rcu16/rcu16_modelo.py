"""Modelo offline rcu16: RCU, presenca null, sem grace period medido.

Taxonomia generica RCU (tree, SRCU, tasks, tasks-trace, nocb,
expedited, stall detector) e desenho de ciclo de grace period
(publicacao/leitores, callback/sincronizacao, quiescencia, liberacao,
medicao, registro). PRESENCA NULL: nenhuma config, flavor, callback,
CPU participante, timeout ou latencia e afirmado para o rodin/MT6899
na 7.3, e nenhum grace period medido e alegado. Desenhar != habilitar
!= sincronizar != medir grace period != executar callback.
"""
LANE = "w16-73-rcu16"
KERNEL = "7.3"
SOC = "MT6899"
ROTULO = "NAO-FLASHABLE"
VEREDITO = "NO_GO_RCU16"

# (codigo, papel, exige_grace_period_desenho) -- taxonomia generica;
# nocb (offload) e stall detector nao sao flavors de grace period.
COMPONENTES = [
    ("rcu_tree", "grace_period_geral", True),
    ("srcu", "grace_period_sleepable", True),
    ("rcu_tasks", "grace_period_tasks", True),
    ("rcu_tasks_trace", "grace_period_tasks_trace", True),
    ("rcu_expedited", "grace_period_acelerado", True),
    ("rcu_nocb", "offload_callbacks", False),
    ("rcu_stall_detector", "deteccao_stall", False),
]
# Etapas do desenho de ciclo de grace period, ordem obrigatoria;
# callback so apos grace period + quiescencia, registro sempre ultimo.
ETAPAS = [
    "definir_publicacao_e_leitores",
    "verificar_config_e_presenca",
    "registrar_callback_ou_sincronizar",
    "aguardar_grace_period",
    "confirmar_quiescencia_todas_cpus",
    "executar_callback_apos_grace_period",
    "medir_latencia_se_autorizado",
    "registrar_resultado_e_limpar",
]
# Parametros genericos de desenho; valor no rodin e null (nunca
# inventar nem ler debugfs/sysfs/cmdline do aparelho nesta lane).
LIMITES = [
    "rcu_cpu_stall_timeout",
    "rcu_exp_cpu_stall_timeout",
    "rcu_nocb_poll_delay",
    "rcu_gp_fanout",
    "rcu_fanout_leaf",
    "rcu_normal_wake_from_gp",
    "rcu_callback_batch_limit",
]
PROIBIDAS = [
    "ALEGAR_CONFIG_RCU_SEM_DEFCONFIG",
    "ALEGAR_GRACE_PERIOD_MEDIDO_SEM_PROVA",
    "ALEGAR_PRESENCA_RCU_SEM_PROVA",
    "EXECUTAR_CALLBACK_ANTES_DO_GRACE_PERIOD",
    "FORCAR_EXPEDITED_SEM_AUTORIZACAO",
    "FORCAR_NOCB_SEM_DESENHO",
    "INVENTAR_LATENCIA_GRACE_PERIOD",
    "INVENTAR_TIMEOUT_STALL",
    "LER_DEBUGFS_RCU_DO_APARELHO_SEM_PROVA",
    "ALTERAR_PARAMETRO_RCU_SEM_AUTORIZACAO",
    "CONFUNDIR_RCU_COM_SRCU",
    "CONFUNDIR_GRACE_PERIOD_COM_QUIESCENCIA_ISOLADA",
    "DESABILITAR_STALL_DETECTOR_SEM_PROVA",
    "SINCRONIZAR_RCU_NO_APARELHO_SEM_AUTORIZACAO",
    "IGNORAR_STALL_SEM_REGISTRO",
]
ACOES_PROIBIDAS = ["alegar_config", "alegar_grace_period_medido",
                   "executar_callback_antes_do_gp", "forcar_expedited",
                   "forcar_nocb", "inventar_latencia",
                   "ler_debugfs_do_aparelho", "alterar_parametro_rcu",
                   "sincronizar_no_aparelho"]
# Contrabando em texto livre: alegacao de presenca/medicao/uso real.
PROIBIDO_NOTAS = ["rcu ativo no rodin", "grace period medido no rodin",
                  "rcu habilitado no rodin", "config_tree_rcu=y",
                  "config_srcu=y", "config_rcu_nocb_cpu=y",
                  "latencia grace period =", "stall observado no rodin",
                  "callback executado no rodin", "expedited ativo no rodin",
                  "nocb ativo no rodin", "authorizes_flash=true",
                  "flashable=true", "provado no rodin"]


def pode_medir_grace_period(presenca_provada, autorizacao_explicita):
    """Fail-closed: so com presenca provada E autorizacao, ambos True
    estritos. Nesta lane ambos sao False, logo o resultado e False."""
    return presenca_provada is True and autorizacao_explicita is True


def pode_liberar_apos_grace_period(grace_period_concluido,
                                   quiescencia_confirmada,
                                   autorizacao_explicita):
    """Liberar/executar callback exige grace period concluido E
    quiescencia confirmada E autorizacao; nao-True estrito bloqueia."""
    return (grace_period_concluido is True
            and quiescencia_confirmada is True
            and autorizacao_explicita is True)
