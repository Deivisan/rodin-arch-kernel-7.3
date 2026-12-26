"""Matriz da lane w12-73-ufs12: desenho link/HBA, zero escrita.

Eixo novo em relacao as lanes UFS anteriores (operacao isolada,
coerencia de cadeia, serie temporal, topologia/layout e envelope
negociado): aqui julga-se o *desenho* declarado antes de qualquer
coleta -- fases, orcamento de link/filas, contingencia e isolamento
da RPMB. Nao e estado negociado, nao e layout e nao e operacao.
NAO-FLASHABLE, HW=0. RPMB sem GPT: sem tabela de particao, sem
montagem, sem caminho de leitura ou escrita no desenho.
"""

SCHEMA = "w12-73-ufs12/v1"
KERNEL = "7.3"
DEVICE = "rodin"
SOC = "mt6899"

TOP_KEYS = {
    "schema", "kernel", "device", "soc", "flashable", "authorizes",
    "authorizes_flash", "authorizes_write", "hw_evidence",
    "synthetic", "source", "hba", "link_target", "queues_design",
    "power_design", "rpmb_isolation", "phases", "contingencies",
    "safeguards",
}
# Bool exato False; 0 e "false" nao contam.
FALSE_FLAGS = ("flashable", "authorizes", "authorizes_flash",
               "authorizes_write")
PROVENANCE = {True: "synthetic_fixture", False: "declared_design"}

HBA_KEYS = {
    "controller", "phy", "ufs_version", "max_gear", "max_lanes",
    "rate_series", "nutrs", "nutmrs", "supports_rpmb",
    "supports_auto_hibern8", "supports_write_booster",
    "supports_inline_crypto",
}
CONTROLLERS = {"ufshcd-mediatek"}
PHYS = {"phy-mtk-ufs"}
# Teto HS generico por versao declarada (sanidade, nao spec do rodin).
VERSION_MAX_GEAR = {"2.1": 3, "3.0": 4, "3.1": 4, "4.0": 5, "4.1": 5}
RATE_SERIES = {"A", "B"}
# Mbps por lane (sanidade generica; dobra por gear, B acima de A).
MBPS_PER_LANE = {
    (1, "A"): 1248, (1, "B"): 1458,
    (2, "A"): 2496, (2, "B"): 2915,
    (3, "A"): 4992, (3, "B"): 5830,
    (4, "A"): 9984, (4, "B"): 11660,
    (5, "A"): 19968, (5, "B"): 23321,
}

LINK_KEYS = {
    "gear", "lanes", "rate", "symmetry", "declared_total_mbps",
    "tx_gear", "rx_gear", "tx_lanes", "rx_lanes",
}
QUEUES_KEYS = {
    "planned_outstanding_cmds", "reserved_cmd_slots",
    "planned_task_mgmt", "reserved_task_mgmt_slots",
}
# Desenho exige margem: uso planejado + reserva cabe nos slots e a
# reserva nunca e zero (fila desenhada no limite nao e desenho seguro).
MIN_RESERVED_CMD_SLOTS = 1
MIN_RESERVED_TM_SLOTS = 1

POWER_KEYS = {
    "mode", "auto_hibern8", "auto_hibern8_timer_ms",
    "hibern8_entry", "write_booster", "inline_crypto",
    "crypto_keys_planned",
}
POWER_MODES = {"fast", "fast_auto"}  # escopo do desenho e link HS
HIBERN8_ENTRY = {"hardware_auto_only", "disabled"}
TIMER_MIN_MS, TIMER_MAX_MS, TIMER_STEP_MS = 10, 10000, 10

RPMB_KEYS = {
    "present", "lun_role", "partition_table", "gpt_entries",
    "mounted", "block_device_exposed", "access", "read_path",
    "write_path", "contents_declared", "key_material_declared",
    "isolated_from_general_lu", "isolated_from_boot_lus",
}
# RPMB sem GPT e sem acesso: valores exatos exigidos pelo desenho.
RPMB_EXACT = {
    "present": True,
    "lun_role": "rpmb",
    "partition_table": "none",
    "gpt_entries": 0,
    "mounted": False,
    "block_device_exposed": False,
    "access": "opaque_no_access",
    "read_path": False,
    "write_path": False,
    "contents_declared": False,
    "key_material_declared": False,
    "isolated_from_general_lu": True,
    "isolated_from_boot_lus": True,
}

# Fases canonicas do desenho, nesta ordem e nenhuma outra. Cada fase
# so observa modelo/documento; hw_access e escrita sao sempre zero.
PHASES = (
    "inventory_offline",
    "hba_capability_model",
    "link_budget_model",
    "rpmb_isolation_review",
    "contingency_review",
    "gate_review",
)
PHASE_KEYS = {
    "seq", "name", "depends_on", "evidence_kind", "hw_access",
    "writes", "entry_gate", "exit_gate",
}
EVIDENCE_KINDS = {"synthetic_model", "declared_document"}
GATES = {
    "inventory_offline": ("start", "inventory_closed"),
    "hba_capability_model": ("inventory_closed", "hba_model_closed"),
    "link_budget_model": ("hba_model_closed", "link_budget_closed"),
    "rpmb_isolation_review": ("link_budget_closed", "rpmb_isolated"),
    "contingency_review": ("rpmb_isolated", "contingency_closed"),
    "gate_review": ("contingency_closed", "design_frozen_no_hw"),
}

CONTINGENCY_KEYS = {
    "on_link_error", "max_retries", "fallback_ladder",
    "on_gate_failure", "rollback",
}
ON_LINK_ERROR = {"fail_closed_stop"}
ON_GATE_FAILURE = {"fail_closed_stop"}
ROLLBACK = {"stop_no_state_change"}
MAX_RETRIES = 3
FALLBACK_KEYS = {"gear", "lanes", "rate"}

SAFEGUARDS_KEYS = {
    "zero_write", "no_gpt_on_rpmb", "no_query_channel",
    "no_flash", "no_slot_switch", "no_reset", "fail_closed",
    "gpt_action_on_general_lu",
}
SAFEGUARDS_EXACT = {
    "zero_write": True,
    "no_gpt_on_rpmb": True,
    "no_query_channel": True,
    "no_flash": True,
    "no_slot_switch": True,
    "no_reset": True,
    "fail_closed": True,
    # GPT da LU geral, se existir, e fato pre-existente fora do
    # desenho: nenhuma acao de GPT e desenhada aqui.
    "gpt_action_on_general_lu": "none_observe_only",
}

# Chaves proibidas em qualquer profundidade: operacao, alvo, caminho,
# conteudo e material de chave nunca entram num desenho offline.
FORBIDDEN_KEYS = {
    "op", "operation", "operations", "target", "targets", "path",
    "paths", "command", "commands", "device_path", "mount_point",
    "content", "contents", "base64", "payload", "data_bytes",
    "rpmb_key", "auth_key", "crypto_key", "key", "keys", "secret",
    "serial", "serial_number", "imei", "password", "token",
    "gpt_partition", "partition_name", "lun_number", "offset_bytes",
}
# Valores de acao proibidos onde quer que aparecam como string.
FORBIDDEN_VALUES = {
    "write", "erase", "format", "flash", "ioctl", "rpmb_write",
    "rpmb_read", "set_attribute", "set_flag", "provision",
    "blkdiscard", "fstrim", "write_booster_flush", "hibern8_enter",
    "set_active_slot", "slot_switch", "reset", "power_cycle",
    "gpt_write", "gpt_create", "mkfs", "mount",
}
