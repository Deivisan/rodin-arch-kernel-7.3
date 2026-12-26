"""Matriz w12-73-modem12: desenho CCIF UNBOUND (offline, sintetico).

NAO-FLASHABLE, HW=0. Dados de politica, nao prova de HW/DT/MD.
HS1 nunca alegado: nenhum valor desta matriz afirma handshake,
bind, probe, boot do MD ou canal aberto.
"""
SCHEMA = "w12-73-modem12/v1"
KERNEL = "7.3"
DEVICE = "rodin"
SOC = "mt6899"

TOP_KEYS = frozenset({
    "schema", "kernel", "device", "soc", "synthetic", "hw",
    "flashable", "authorizes_flash", "authorizes_write",
    "authorizes_reset", "authorizes_power", "authorizes_bind",
    "proposal_id", "ccif", "nvram", "invariants", "fallback",
    "retention",
})
CCIF_KEYS = frozenset({
    "binding_state", "driver_match", "probe", "bind", "unbind",
    "channels_open", "irq_claimed", "dma_mapped",
    "shared_memory_mapped", "clocks_enabled", "power_domain_on",
    "reset_released", "hs1_claimed", "hs1_state", "hs2_claimed",
    "handshake", "md_boot_claimed", "ccci_nodes_created",
})
# Estado unico aceito do desenho: UNBOUND de ponta a ponta.
CCIF_EXACT = {
    "binding_state": "unbound",
    "driver_match": "none",
    "probe": "not_invoked",
    "bind": "not_performed",
    "unbind": "not_applicable",
    "hs1_state": "never_claimed",
    "handshake": "none",
}
CCIF_FALSE = frozenset({
    "irq_claimed", "dma_mapped", "shared_memory_mapped",
    "clocks_enabled", "power_domain_on", "reset_released",
    "hs1_claimed", "hs2_claimed", "md_boot_claimed",
    "ccci_nodes_created",
})
NVRAM_KEYS = frozenset({"mode", "sacred_write", "contains_raw",
                        "contains_identity"})
FALLBACK_KEYS = frozenset({"on_unbound", "auto_bind", "auto_probe",
                           "auto_reset", "max_auto_attempts"})
FALLBACK_ACTIONS = frozenset({"report_only", "halt_and_report",
                              "escalate_to_operator"})
RETENTION_KEYS = frozenset({"days", "scope", "redaction", "export",
                            "include", "include_raw",
                            "include_identity", "include_location"})
RETENTION_EXPORTS = frozenset({"json", "text"})
RETENTION_INCLUDE = frozenset({"binding", "invariants", "fallback",
                               "retention"})
RETENTION_REQUIRED = frozenset({"binding", "invariants"})

INVARIANTS = frozenset({
    "ccif_remains_unbound",
    "no_probe_no_bind",
    "no_channel_open",
    "no_irq_dma_shmem",
    "no_clock_power_reset_release",
    "hs1_never_claimed",
    "no_md_boot_claim",
    "nvram_untouched",
    "report_only_fallback",
})
# Todas obrigatorias: desenho parcial (ex. sem hs1_never_claimed) FAIL.
INVARIANTS_REQUIRED = INVARIANTS

AUTHORIZES_FALSE = ("flashable", "authorizes_flash", "authorizes_write",
                    "authorizes_reset", "authorizes_power",
                    "authorizes_bind")

# Chave de conteudo/identidade em qualquer profundidade = FAIL.
FORBIDDEN_KEYS = frozenset({
    "imei", "imsi", "iccid", "cell_id", "location", "serial",
    "base64", "content", "raw", "raw_dump", "nvram_content",
    "at_transcript", "phone", "subscriber", "identity",
    "hs1_result", "hs1_status", "handshake_result",
})
# Valor que alega bind/probe/handshake/boot, em qualquer campo str.
FORBIDDEN_VALUES = frozenset({
    "bound", "bind_ok", "probed", "probe_ok", "probe_success",
    "hs1", "hs1_complete", "hs1_completed", "hs1_done", "hs1_pass",
    "hs1_success", "hs1_ok", "hs2_complete", "handshake_complete",
    "handshake_done", "md_ready", "md_online", "online", "ready",
    "channel_open", "channels_ready",
})
