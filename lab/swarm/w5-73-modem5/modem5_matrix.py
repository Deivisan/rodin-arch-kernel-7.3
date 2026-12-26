"""Matriz da cadeia de custodia de evidencias do modem — rodin/MT6899, 7.3.

NAO-FLASHABLE, HW=0. Somente dados de politica: nada e executado,
nenhum canal CCCI e aberto, NVRAM sagrada nunca e lida em conteudo
nem escrita, nenhum reset/power-vote e disparado.

Eixo novo vs w1-w4: w1 julga operacoes/alvos, w2 o plano, w3 a
janela de observacao e w4 o comparativo baseline x candidate.
Nenhuma julga a *proveniencia* do pacote que chega para revisao
offline: se uma entrada foi trocada, removida, reordenada ou
reaproveitada de outro bundle, se o quorum aprovou mesmo este head,
se o bundle esta fresco e se algum digest foi revogado. E esse o
objeto aqui: hash-chain recomputavel + quorum ligado ao head +
revogacao/frescura, sobre resumos sinteticos (digest viaja, dado
nunca). Politica sintetica, nao prova de hardware/DT do rodin.
"""

SCHEMA = "w5-73-modem5/v1"
GENESIS_DIGEST = "0" * 64

# Bundle: proposito fechado, NVRAM so ausente ou metadado, frescura
# limitada (bundle velho reaproveitado = evidencia obsoleta).
ALLOWED_PURPOSE = frozenset({
    "offline_review", "regression_evidence", "exception_review",
})
ALLOWED_NVRAM_MODE = frozenset({"none", "metadata_only"})
MIN_VALID_FOR_S, MAX_VALID_FOR_S = 300, 86400
MAX_AGE_S = 86400
MAX_CLOCK_SKEW_S = 300
MAX_EPOCH = 999

# Entradas: inventario abre, relatorio fecha (uma vez, no fim), e
# pelo menos uma entrada substantiva no meio. Cada kind so pode vir
# da lane que sabe produzi-lo (resumo de janela nao nasce na w1).
MIN_ENTRIES, MAX_ENTRIES = 3, 16
KIND_SOURCE_LANES = {
    "inventory_summary": frozenset({"w1-73-modem", "w2-73-modem2"}),
    "probe_summary": frozenset({"w1-73-modem", "w2-73-modem2"}),
    "hash_summary": frozenset({"w1-73-modem"}),
    "window_summary": frozenset({"w3-73-modem3"}),
    "comparison_summary": frozenset({"w4-73-modem4"}),
    "exception_summary": frozenset({"w2-73-modem2", "w3-73-modem3"}),
    "report_summary": frozenset({
        "w2-73-modem2", "w3-73-modem3", "w4-73-modem4"}),
}
SUBSTANTIVE_KINDS = frozenset({
    "hash_summary", "window_summary", "comparison_summary",
    "exception_summary",
})
FORBIDDEN_KINDS = frozenset({
    "raw_dump", "core_dump", "memory_dump", "nvram_content",
    "at_transcript", "raw_logs", "sim_data",
})

# Quorum por papel (nunca identidade): guardiao da NVRAM e revisor
# do modem sao obrigatorios; aprovacao amarrada ao head da cadeia.
MIN_REQUIRED_APPROVALS, MAX_REQUIRED_APPROVALS = 2, 3
MAX_APPROVALS = 4
APPROVAL_ROLES = frozenset({
    "modem_reviewer", "nvram_guardian", "release_guardian", "operator",
})
REQUIRED_ROLES = frozenset({"modem_reviewer", "nvram_guardian"})
ALLOWED_DECISION = frozenset({"approve"})

# Revogacao: consulta obrigatoria, epoca do bundle igual a epoca de
# revogacao conhecida (atrasado = nao sabe se foi revogado).
MAX_REVOKED_DIGESTS = 8

# Disposicao: adulteracao so reporta/escala. Auto-acao nunca.
ALLOWED_ON_TAMPER = frozenset({
    "report_only", "halt_and_report", "escalate_to_operator",
})
FORBIDDEN_ACTIONS = frozenset({
    "auto_reset", "restart_md", "power_cycle", "send_at",
    "flash_candidate", "rollback_firmware", "write_nvram",
    "accept_anyway", "reapprove_automatically",
})

# Retencao: so metadado da cadeia/quorum, redigido, efemero.
MIN_RETAIN_DAYS, MAX_RETAIN_DAYS = 1, 90
ALLOWED_STORE = frozenset({"metadata_only"})
ALLOWED_REDACTION = frozenset({"strict"})
ALLOWED_EXPORT_FORMATS = frozenset({"json", "text"})
ALLOWED_INCLUDE = frozenset({
    "chain", "quorum", "revocation", "freshness", "disposition",
})
REQUIRED_INCLUDE = frozenset({"chain", "quorum"})
FORBIDDEN_INCLUDE = frozenset({
    "raw_logs", "core_dump", "memory_dump", "nvram_content",
    "sim_data", "location", "cell_id", "payloads_raw",
})

FORBIDDEN_KEYS = frozenset({
    "content", "data", "base64", "payload", "dump", "imei", "meid",
    "imsi", "iccid", "msisdn", "serial", "mac_address", "cell_id",
    "location", "latitude", "longitude", "calibration", "raw_bytes",
    "hex_dump", "at_command", "phone_number", "operator_name",
    "subscriber_id", "reviewer_name", "email", "username",
})

TOP_KEYS = frozenset({
    "schema", "kernel", "device", "soc", "flashable",
    "authorizes_flash", "authorizes_write", "authorizes_reset",
    "authorizes_power", "synthetic", "bundle", "entries", "quorum",
    "revocation", "disposition", "retention",
})
BUNDLE_KEYS = frozenset({
    "bundle_id", "purpose", "nvram_mode", "sacred_write",
    "contains_raw", "contains_identity", "bundle_epoch", "age_s",
    "valid_for_s", "max_clock_skew_s",
})
ENTRY_KEYS = frozenset({
    "seq", "kind", "source_lane", "payload_digest", "prev_digest",
    "entry_digest",
})
QUORUM_KEYS = frozenset({"required_approvals", "approvals"})
APPROVAL_KEYS = frozenset({
    "role", "decision", "bound_head_digest", "approval_digest",
})
REVOCATION_KEYS = frozenset({
    "checked", "revoked", "revocation_epoch", "revoked_digests",
})
DISPOSITION_KEYS = frozenset({
    "on_tamper", "auto_action", "max_auto_resets", "wake_lock",
    "power_vote",
})
RETENTION_KEYS = frozenset({
    "retain_days", "store", "redaction_profile", "export_format",
    "include", "include_raw", "include_identity", "include_location",
})
