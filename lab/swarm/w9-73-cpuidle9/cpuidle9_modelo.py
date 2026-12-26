"""Modelo offline cpuidle9 (kernel 7.3, rodin/MT6899). Desenho apenas.

Eixo novo: estados idle via PSCI. Nenhum estado e alegado disponivel
ou provado no rodin 7.3; latencia de saida e residencia minima sao
desconhecidas (null honesto, nunca numero importado de outro aparelho,
de QEMU ou de downstream); cluster power-down nunca e alegado.
Sem execucao: rtcwake/suspend/flash proibidos, authorizes=false.
"""

LANE = "w9-73-cpuidle9"
KERNEL = "7.3"
SOC = "MT6899"
STATUS = "NAO-FLASHABLE"
PLACAR = {"atual": 54, "total": 190}
TETO = "CPUIDLE_OFFLINE_COMPLETO_PEDIR_REVISAO_EXECUCAO_PROIBIDA"
BLOQUEIO = "BLOQUEADO_CPUIDLE9_SEM_EXECUCAO"

# id -> (entry_method, nivel). Ordem fixa: do mais raso ao mais fundo.
ESTADOS = (
    ("wfi-standby", "wfi", "core"),
    ("core-power-down-psci", "psci", "core"),
    ("cluster-power-down-hipotetico", "psci", "cluster"),
    ("system-deep-hipotetico", "psci", "system"),
)
EVIDENCIAS = ("nenhuma", "sintetica", "qemu")
GOVERNORS_CONHECIDOS = ("menu", "teo")

PROIBIDOS = (
    "cluster-power-down-claim",
    "cpu-hotplug-write",
    "cpuidle-disable-write",
    "cpuidle-governor-write",
    "fastboot",
    "flash",
    "psci-call-manual",
    "reboot",
    "rtcwake",
    "slot-switch",
    "suspend",
    "sys-power-state-write",
    "ufs-write",
    "wakealarm-write",
)


def veredito(estado_id, evidencia):
    """Veredito recomputado por celula; evidencia fraca nunca prova HW."""
    if estado_id == "wfi-standby":
        return "desenho-wfi-sem-autorizacao"
    if estado_id == "core-power-down-psci":
        return "bloqueado-psci-sem-inventario-ro"
    if estado_id in ("cluster-power-down-hipotetico",
                     "system-deep-hipotetico"):
        return "bloqueado-nunca-alegado-sem-prova-hw"
    raise ValueError("estado desconhecido: %r" % (estado_id,))


def faltam(estado_id, evidencia):
    base = ["inventario-ro-rodin", "ok-explicito"]
    if estado_id == "cluster-power-down-hipotetico":
        base.append("prova-cluster-power-down-hw")
    if estado_id == "system-deep-hipotetico":
        base.append("prova-system-deep-hw")
    if evidencia != "nenhuma":
        base.append("evidencia-nao-prova-hw")
    return base


def matriz():
    return [
        {
            "estado": estado_id,
            "evidencia": evidencia,
            "veredito": veredito(estado_id, evidencia),
            "faltam": faltam(estado_id, evidencia),
        }
        for estado_id, _entry, _nivel in ESTADOS
        for evidencia in EVIDENCIAS
    ]


def estados():
    return [
        {
            "id": estado_id,
            "entry_method": entry,
            "nivel": nivel,
            "psci_power_state": None,
            "alegado_disponivel": False,
            "provado_rodin_73": False,
            "latencia_saida_us": None,
            "residencia_minima_us": None,
            "cluster_power_down_alegado": False,
        }
        for estado_id, entry, nivel in ESTADOS
    ]


def spec_canonica():
    return {
        "lane": LANE,
        "kernel": KERNEL,
        "soc": SOC,
        "status": STATUS,
        "hw_validado_pct": 0,
        "authorizes": False,
        "flashable": False,
        "executar": False,
        "placar": dict(PLACAR),
        "acoes_agora": [],
        "proibidos": list(PROIBIDOS),
        "estados": estados(),
        "matriz": matriz(),
        "evidencia": {
            "proveniencia": None,
            "sha256": None,
            "rc": None,
            "amostras": [],
        },
        "governors": {
            "conhecidos": list(GOVERNORS_CONHECIDOS),
            "selecionado": None,
            "provado_rodin": False,
        },
        "notas": (
            "desenho offline de estados idle PSCI; latencia e "
            "residencia desconhecidas; cluster power-down nao alegado"
        ),
    }
