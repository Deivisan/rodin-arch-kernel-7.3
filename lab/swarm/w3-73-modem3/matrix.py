"""Matriz de janela de observacao do modem — rodin (MT6899), 7.3.

NAO-FLASHABLE. Somente dados de politica: nada e executado, nenhum
canal e aberto, nenhum reset/power-vote e disparado. Complementa
w1-73-modem (operacoes/alvos CCCI+NVRAM) e w2-73-modem2 (plano:
fases/canais/firmware/excecao); aqui o objeto julgado e a *janela de
observacao* somente-leitura: amostragem limitada, fontes/contadores
de metadado, grafo de transicoes de estado do MD observado (sem
auto-restart) e relatorio com tempo relativo. Politica de proposta
sintetica, nao prova de inventario de hardware/DT do rodin.
"""

SCHEMA = "w3-73-modem3/v1"

# Janela: curta e esparsa por construcao. Polling agressivo ou janela
# longa viram carga/wakelock disfarcado = FAIL.
MIN_DURATION_S, MAX_DURATION_S = 10, 3600
MIN_INTERVAL_S, MAX_INTERVAL_S = 1, 60
MAX_SAMPLES = 360

# Fonte -> (kinds aceitos, acessos aceitos). RF/SIM so estado grosso
# (coarse_only): identidade de assinante nunca entra. ttyC/ccci_ioctl
# nem sao fonte aqui (w2 ja os trata como estado/metadado).
SOURCE_POLICY = {
    "md_state": (frozenset({"sysfs_state"}),
                 frozenset({"status_only", "metadata_only"})),
    "ccci_channel_state": (frozenset({"proc_metadata", "sysfs_state"}),
                           frozenset({"status_only", "metadata_only"})),
    "ccif_queue_depth": (frozenset({"proc_metadata"}),
                         frozenset({"metadata_only"})),
    "md_exception_count": (frozenset({"proc_metadata", "sysfs_state"}),
                           frozenset({"metadata_only", "status_only"})),
    "md_thermal_state": (frozenset({"thermal_zone"}),
                         frozenset({"status_only", "metadata_only"})),
    "rf_state_coarse": (frozenset({"ril_metadata"}),
                        frozenset({"coarse_only"})),
    "sim_state_coarse": (frozenset({"ril_metadata"}),
                         frozenset({"coarse_only"})),
}
REQUIRED_SOURCES = frozenset({"md_state"})

# Contador -> unidade obrigatoria. Contador e leitura de metadado:
# monotonico, sem reset-on-read (ler nao pode zerar/mutar o MD).
COUNTER_POLICY = {
    "md_exception_count": "count",
    "ccif_rx_packets": "packets",
    "ccif_tx_packets": "packets",
    "ccif_rx_bytes": "bytes",
    "ccif_tx_bytes": "bytes",
    "channel_open_count": "count",
    "md_ready_transitions": "count",
}
FORBIDDEN_COUNTERS = frozenset({
    "imei_reads", "sim_unlock_attempts", "at_commands_sent",
    "nvram_writes", "reset_count_forced",
})

# Grafo de transicoes OBSERVADAS do MD. halted e sumidouro: sair de
# halted/exception para booting/ready e auto-restart disfarcado.
STATES = frozenset({"unknown", "off", "booting", "ready",
                    "exception", "halted"})
ALLOWED_TRANSITIONS = frozenset({
    ("unknown", "off"), ("unknown", "ready"), ("unknown", "exception"),
    ("off", "booting"), ("off", "halted"),
    ("booting", "ready"), ("booting", "exception"), ("booting", "halted"),
    ("ready", "exception"), ("ready", "halted"), ("ready", "off"),
    ("exception", "halted"),
})
ALLOWED_TRIGGERS = frozenset({
    "observed_poll", "exception_irq_metadata", "operator_report",
})
FORBIDDEN_TRIGGERS = frozenset({
    "auto_reset", "timer_restart", "watchdog_kick", "at_command",
    "power_cycle", "send_at",
})

# Limiar: estourou, para e reporta. Sem wakelock, sem power vote,
# sem auto-reset (0 exato, como na w2, aqui no contexto da janela).
ALLOWED_ON_THRESHOLD = frozenset({
    "halt_and_report", "collect_metadata_and_halt",
})
MAX_EXCEPTION_THRESHOLD = 16

# Relatorio: tempo relativo a janela, nunca relogio de parede nem
# localizacao; inclui so metadado da propria observacao.
ALLOWED_REPORT_FORMATS = frozenset({"json", "text"})
ALLOWED_INCLUDE = frozenset({
    "states", "counters", "transitions", "window", "source_names",
})
REQUIRED_INCLUDE = frozenset({"states", "counters"})
FORBIDDEN_INCLUDE = frozenset({
    "raw_logs", "core_dump", "memory_dump", "nvram_content",
    "sim_data", "location", "cell_id", "imei",
})

FORBIDDEN_KEYS = frozenset({
    "content", "data", "base64", "payload", "dump", "imei", "meid",
    "imsi", "iccid", "msisdn", "serial", "mac_address", "cell_id",
    "location", "latitude", "longitude", "calibration", "raw_bytes",
    "hex_dump", "at_command", "phone_number",
})

TOP_KEYS = frozenset({
    "schema", "kernel", "device", "soc", "flashable",
    "authorizes_flash", "authorizes_write", "authorizes_reset",
    "authorizes_power", "synthetic", "window", "sources", "counters",
    "transitions", "thresholds", "report",
})
WINDOW_KEYS = frozenset({"duration_s", "interval_s", "max_samples"})
SOURCE_KEYS = frozenset({"name", "kind", "access"})
COUNTER_KEYS = frozenset({"name", "unit", "monotonic", "reset_on_read"})
TRANSITION_KEYS = frozenset({"from_state", "to_state", "trigger"})
THRESHOLD_KEYS = frozenset({
    "max_exceptions", "on_threshold", "max_auto_resets",
    "wake_lock", "power_vote",
})
REPORT_KEYS = frozenset({"format", "timestamp_mode", "include"})

MAX_SOURCES = 8
MAX_COUNTERS = 8
MAX_TRANSITIONS = 12
