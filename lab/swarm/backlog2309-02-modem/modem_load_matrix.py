"""Matriz backlog2309-02: ordem de carga CCCI/CCIF fail-closed.

NAO-FLASHABLE, HW=0, sintetico. Politica de desenho offline: nao
prova dependencia real do MT6899, nao carrega modulo, nao faz
probe/bind, nao alega handshake/boot do MD. Modem nunca e primario:
0 entradas modem com primary=true e nenhuma na posicao 0.
"""
SCHEMA = "backlog2309-02-modem/v1"
KERNEL, DEVICE, SOC = "7.3", "rodin", "mt6899"
TOP_KEYS = frozenset({
    "schema", "kernel", "device", "soc", "synthetic", "hw",
    "flashable", "authorizes_flash", "authorizes_write",
    "authorizes_load", "authorizes_bind", "proposal_id",
    "load_order", "gate", "invariants",
})
AUTHORIZES_FALSE = ("flashable", "authorizes_flash", "authorizes_write",
                    "authorizes_load", "authorizes_bind")
ENTRY_KEYS = frozenset({"name", "position", "primary", "load",
                        "depends_on"})
# Placeholders abstratos: nenhum nome aqui afirma driver/DT real.
NAMES = frozenset({"reserved_primary", "prerequisite_placeholder",
                   "ccci_core", "ccif_transport"})
MODEM_NAMES = frozenset({"ccci_core", "ccif_transport"})
# Dependencia de desenho: CCIF so depois de CCCI, CCCI so depois de
# um prerequisito placeholder. Ordem invertida = FAIL, sem excecao.
REQUIRED_DEPS = {"reserved_primary": (),
                 "prerequisite_placeholder": ("reserved_primary",),
                 "ccci_core": ("prerequisite_placeholder",),
                 "ccif_transport": ("ccci_core",)}
LOAD_EXACT = {"reserved_primary": "placeholder_only",
              "prerequisite_placeholder": "placeholder_only",
              "ccci_core": "never", "ccif_transport": "never"}
GATE_KEYS = frozenset({"on_missing_dependency", "on_order_violation",
                       "partial_load_allowed", "auto_retry",
                       "max_attempts", "fallback"})
GATE_ACTIONS = frozenset({"abort_all", "halt_and_report"})
FALLBACKS = frozenset({"report_only", "halt_and_report",
                       "escalate_to_operator"})
INVARIANTS = frozenset({
    "modem_never_primary", "modem_never_position_zero",
    "ccci_before_ccif", "dependency_before_dependent",
    "missing_dependency_aborts_all", "no_partial_load",
    "no_auto_retry", "modem_load_never", "report_only_fallback",
})
FORBIDDEN_KEYS = frozenset({
    "imei", "imsi", "iccid", "cell_id", "serial", "base64", "raw",
    "nvram_content", "at_transcript", "identity", "location",
})
# Alegacao contrabandeada em qualquer valor string = FAIL.
FORBIDDEN_CLAIMS = ("hs1", "hs2", "probe_ok", "bound", "loaded_ok",
                    "md_boot", "handshake_done", "channel_open")
