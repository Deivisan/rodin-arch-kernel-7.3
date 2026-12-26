"""Matriz de comparativo baseline x candidate do modem — rodin (MT6899), 7.3.

NAO-FLASHABLE. Somente dados de politica: nada e executado, nenhum
canal e aberto, nenhum reset/power-vote e disparado. Complementa
w1-73-modem (operacoes/alvos CCCI+NVRAM), w2-73-modem2 (plano:
fases/canais/firmware/excecao) e w3-73-modem3 (janela de observacao:
amostragem/fontes/contadores/grafo); aqui o objeto julgado e o
*comparativo* entre dois resumos sinteticos de janela (baseline e
candidate): deltas de excecao/prontidao, regressao de estado final,
veredito declarado conferido contra o calculo e retencao so de
metadado redigido. Politica de proposta sintetica, nao prova de
inventario de hardware/DT do rodin nem de comportamento real do MD.
"""

SCHEMA = "w4-73-modem4/v1"

# Comparativo so vale entre janelas comparaveis: mesmo perfil de
# aparelho e mesmos parametros de janela (w3), amostras suficientes.
MIN_SAMPLES_EACH_FLOOR, MIN_SAMPLES_EACH_CEIL = 5, 360
MIN_SAMPLE_COUNT, MAX_SAMPLE_COUNT = 5, 360
MAX_EXCEPTION_COUNT = 360

# Estado final de cada resumo e seu posto para regressao. halted/
# exception/off abaixo de booting/ready: cair de posto e regressao.
FINAL_STATES = frozenset({"unknown", "off", "booting", "ready",
                          "exception", "halted"})
STATE_RANK = {"unknown": 0, "halted": 1, "exception": 2, "off": 3,
              "booting": 4, "ready": 5}
ROLES = ("baseline", "candidate")  # ordem obrigatoria, um de cada

# Tolerancias apertadas por construcao: delta grande disfarcado de
# tolerancia e gate furado = FAIL.
MAX_EXCEPTION_DELTA_CEIL = 4
MAX_READY_RATIO_DROP_CEIL_PERMILLE = 200

# Veredito: regressao so reporta/escala p/ operador. Auto-acao,
# auto-reset, wakelock e power-vote nunca sao a resposta.
ALLOWED_ON_REGRESSION = frozenset({
    "report_only", "halt_and_report", "escalate_to_operator",
})
ALLOWED_ON_PASS = frozenset({"report_only", "archive_metadata_only"})
FORBIDDEN_ACTIONS = frozenset({
    "auto_reset", "restart_md", "power_cycle", "send_at",
    "flash_candidate", "rollback_firmware", "write_nvram",
})
DECLARED_OUTCOMES = frozenset({"pass", "regression"})

# Retencao: resumo comparativo e metadado efemero e redigido, nunca
# arquivo de identidade/localizacao/log bruto.
MIN_RETAIN_DAYS, MAX_RETAIN_DAYS = 1, 90
ALLOWED_STORE = frozenset({"metadata_only"})
ALLOWED_REDACTION = frozenset({"strict"})
ALLOWED_EXPORT_FORMATS = frozenset({"json", "text"})
ALLOWED_INCLUDE = frozenset({
    "deltas", "final_states", "sample_counts", "tolerances", "verdict",
})
REQUIRED_INCLUDE = frozenset({"deltas", "verdict"})
FORBIDDEN_INCLUDE = frozenset({
    "raw_logs", "core_dump", "memory_dump", "nvram_content",
    "sim_data", "location", "cell_id", "imei", "snapshots_raw",
})

FORBIDDEN_KEYS = frozenset({
    "content", "data", "base64", "payload", "dump", "imei", "meid",
    "imsi", "iccid", "msisdn", "serial", "mac_address", "cell_id",
    "location", "latitude", "longitude", "calibration", "raw_bytes",
    "hex_dump", "at_command", "phone_number", "operator_name",
    "subscriber_id",
})

TOP_KEYS = frozenset({
    "schema", "kernel", "device", "soc", "flashable",
    "authorizes_flash", "authorizes_write", "authorizes_reset",
    "authorizes_power", "synthetic", "comparison", "snapshots",
    "tolerances", "verdict", "retention",
})
COMPARISON_KEYS = frozenset({
    "mode", "same_device_profile", "same_window_params",
    "min_samples_each",
})
SNAPSHOT_KEYS = frozenset({
    "role", "final_state", "sample_count", "exception_count",
    "ready_samples", "halted_samples",
})
TOLERANCE_KEYS = frozenset({
    "max_exception_delta", "max_ready_ratio_drop_permille",
    "allow_final_state_regression", "allow_new_halted",
})
VERDICT_KEYS = frozenset({
    "declared_outcome", "on_regression", "on_pass", "auto_action",
    "max_auto_resets", "wake_lock", "power_vote",
})
RETENTION_KEYS = frozenset({
    "retain_days", "store", "redaction_profile", "export_format",
    "include", "include_raw", "include_identity", "include_location",
})
