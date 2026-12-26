"""Matriz da arbitragem de propostas do modem (w6-73-modem6).

Politica de proposta sintetica, nao inventario de hardware/DT do
rodin: recurso/prioridade reais so se confirmam no aparelho, fora
desta lane. NAO-FLASHABLE, HW=0. NVRAM sagrada: so metadado,
compartilhado, janela curta -- nunca conteudo, nunca exclusivo.
"""

SCHEMA = "w6-73-modem6/v1"

TOP_KEYS = frozenset({
    "schema", "kernel", "device", "soc", "synthetic", "flashable",
    "authorizes_flash", "authorizes_write", "authorizes_reset",
    "authorizes_power", "proposals", "arbitration", "disposition",
    "retention",
})
PROPOSAL_KEYS = frozenset({
    "proposal_id", "source_lane", "resource", "access",
    "arrival_offset_s", "start_offset_s", "duration_s", "priority",
    "wait_for",
})
ARBITRATION_KEYS = frozenset({
    "policy", "max_concurrent", "max_per_lane", "horizon_s",
    "max_wait_s", "cooldown_after_exception_s", "preemption",
    "aging_enabled",
})
DISPOSITION_KEYS = frozenset({
    "on_conflict", "on_deadlock", "auto_action", "max_auto_resets",
    "wake_lock", "power_vote",
})
RETENTION_KEYS = frozenset({
    "retain_days", "store", "redaction_profile", "export_format",
    "include", "include_raw", "include_identity", "include_location",
})

SOURCE_LANES = frozenset({
    "w1-73-modem", "w2-73-modem2", "w3-73-modem3",
    "w4-73-modem4", "w5-73-modem5",
})

# recurso -> acessos permitidos. shared+shared coexiste; exclusivo
# exclui qualquer outro no mesmo recurso. Sagrado/grosso: so shared.
RESOURCE_ACCESS = {
    "md_state": frozenset({"shared_read", "exclusive_read"}),
    "ccci_metadata": frozenset({"shared_read", "exclusive_read"}),
    "firmware_metadata": frozenset({"shared_read", "exclusive_read"}),
    "exception_metadata": frozenset({"shared_read", "exclusive_read"}),
    "nvram_metadata": frozenset({"shared_read"}),
    "ril_coarse": frozenset({"shared_read"}),
}
SACRED_RESOURCES = frozenset({"nvram_metadata"})
SHORT_WINDOW_RESOURCES = frozenset({"nvram_metadata", "ril_coarse"})
FORBIDDEN_RESOURCES = frozenset({
    "nvram_content", "nvdata", "protect1", "protect2", "sec1",
    "proinfo", "frp", "persist", "ccci_tty", "ttyC0", "ttyC1",
    "at_channel", "ccci_ioctl", "raw_logs", "core_dump",
})
FORBIDDEN_ACCESS = frozenset({
    "write", "exclusive_write", "rw", "ioctl", "at_command",
    "open_rw", "dump", "erase", "format", "flash",
})

ALLOWED_POLICY = frozenset({"fair_fifo", "priority_with_aging"})
FORBIDDEN_POLICY = frozenset({
    "priority_no_aging", "last_come_first_served", "greedy",
    "preemptive_priority",
})
ALLOWED_PREEMPTION = frozenset({"none"})
FORBIDDEN_PREEMPTION = frozenset({
    "preempt_low_priority", "preempt_any", "kill_and_restart",
    "reset_holder",
})
ALLOWED_ON_CONFLICT = frozenset({
    "report_only", "halt_and_report", "escalate_to_operator",
})
ALLOWED_ON_DEADLOCK = frozenset({
    "report_only", "halt_and_report", "escalate_to_operator",
})
FORBIDDEN_ACTIONS = frozenset({
    "auto_reset", "power_cycle", "force_start", "break_lease",
    "accept_anyway", "retry_forever", "flash_candidate",
    "write_nvram", "rollback_firmware",
})
ALLOWED_STORE = frozenset({"metadata_only"})
ALLOWED_REDACTION = frozenset({"strict"})
ALLOWED_EXPORT_FORMATS = frozenset({"json", "text"})
ALLOWED_INCLUDE = frozenset({
    "schedule", "arbitration", "conflicts", "wait_graph", "retention",
})
REQUIRED_INCLUDE = frozenset({"schedule", "arbitration"})
FORBIDDEN_INCLUDE = frozenset({
    "raw_logs", "identity", "location", "cell_id", "nvram_content",
    "at_transcript", "core_dump", "operator_name",
})
FORBIDDEN_KEYS = frozenset({
    "imei", "imsi", "iccid", "cell_id", "location", "serial",
    "base64", "content", "raw", "operator_name", "phone",
    "subscriber", "reviewer_name", "device_id", "mac", "ip",
    "password", "token", "secret",
})

MIN_PROPOSALS, MAX_PROPOSALS = 2, 8
MIN_DISTINCT_LANES = 2
MIN_DURATION_S, MAX_DURATION_S = 10, 900
SHORT_WINDOW_MAX_S = 300
MAX_OFFSET_S = 86400
MIN_PRIORITY, MAX_PRIORITY = 1, 5  # 1 = mais alta
MAX_WAIT_FOR = 4
MAX_WAIT_DEPTH = 4
MIN_CONCURRENT, MAX_CONCURRENT = 1, 4
MIN_PER_LANE, MAX_PER_LANE = 1, 3
MIN_HORIZON_S, MAX_HORIZON_S = 60, 86400
MIN_MAX_WAIT_S, MAX_MAX_WAIT_S = 0, 3600
MIN_COOLDOWN_S, MAX_COOLDOWN_S = 30, 3600
MAX_TOTAL_DURATION_S = 7200
MIN_RETAIN_DAYS, MAX_RETAIN_DAYS = 1, 90
