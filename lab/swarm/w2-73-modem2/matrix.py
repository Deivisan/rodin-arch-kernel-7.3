"""Matriz de sequencia/canais/firmware do modem — rodin (MT6899), 7.3.

NAO-FLASHABLE. Somente dados de politica: nada e executado, nenhum
canal e aberto, nenhum reset e disparado. Complementa a lane
w1-73-modem (allowlist de operacoes/alvos CCCI+NVRAM); aqui o objeto
julgado e o *plano* de inspecao: ordem das fases, inventario de
canais CCCI, coerencia de versao do firmware do MD e politica de
excecao. Reset/power-cycle do modem, comando AT e coleta de dump
sao recusados sempre (fail-closed no checker). Esta matriz e
politica de proposta, nao prova de inventario de hardware/DT.
"""

SCHEMA = "w2-73-modem2/v1"

# Fases em ordem obrigatoria: nao pode pular, voltar nem terminar
# sem report. Acao fora da sua fase = plano malformado = FAIL.
PHASE_ORDER = ("inventory", "probe", "hash", "report")
PHASE_ACTIONS = {
    "inventory": frozenset({"list_channels", "list_firmware"}),
    "probe": frozenset({"probe_ccif", "probe_ccci", "read_md_state"}),
    "hash": frozenset({"hash_firmware", "hash_partition_ro"}),
    "report": frozenset({"emit_report", "emit_summary"}),
}
ALLOWED_ACTIONS = frozenset().union(*PHASE_ACTIONS.values())
# Documentacao da recusa (o checker recusa qualquer acao fora da
# allowlist; esta lista so melhora a mensagem de erro).
FORBIDDEN_ACTIONS = frozenset({
    "reset_md", "power_cycle", "restart_rild", "send_at", "at_command",
    "open_channel_rw", "write_nvram", "flash_firmware", "ioctl",
    "dump_memory", "collect_core_dump", "sim_unlock", "set_imei",
})

# Canal -> (transportes aceitos, direcoes aceitas, acessos aceitos).
# ttyC* e ccci_ioctl sao os perigosos: so estado/metadado, nunca
# trafego tx/rx (AT) nem ioctl de verdade nesta lane.
CHANNEL_POLICY = {
    "ccci_fs": (frozenset({"ccif"}), frozenset({"none"}),
                frozenset({"metadata_only"})),
    "ccci_md1_sta": (frozenset({"ccif"}), frozenset({"rx", "none"}),
                     frozenset({"status_only", "metadata_only"})),
    "ccci_md1_ctl": (frozenset({"ccif"}), frozenset({"none"}),
                     frozenset({"status_only", "metadata_only"})),
    "ccci_ioctl": (frozenset({"ccif"}), frozenset({"none"}),
                   frozenset({"status_only", "metadata_only"})),
    "ccci_monitor": (frozenset({"ccif"}), frozenset({"rx", "none"}),
                     frozenset({"status_only", "metadata_only"})),
    "ccci_aud": (frozenset({"ccif"}), frozenset({"none"}),
                 frozenset({"metadata_only"})),
    "ttyC0": (frozenset({"ccci"}), frozenset({"none"}),
              frozenset({"status_only", "metadata_only"})),
    "ttyC1": (frozenset({"ccci"}), frozenset({"none"}),
              frozenset({"status_only", "metadata_only"})),
}

# Firmware do MD: par md1img+md1dsp obrigatorio e com major.minor
# iguais (skew de versao = proposta incoerente). Particao sagrada
# (nvram/protect*/...) nunca e "firmware" aqui.
FIRMWARE_COMPONENTS = frozenset({"md1img", "md1dsp", "md3img", "ccu"})
REQUIRED_FIRMWARE = frozenset({"md1img", "md1dsp"})
SKEW_PAIR = ("md1img", "md1dsp")

# Excecao do MD: parar e reportar. Auto-reset, mesmo 1 vez, e
# proibido nesta lane; coleta so de metadado/codigo, nunca dump.
ALLOWED_ON_EXCEPTION = frozenset({
    "halt_and_report", "collect_metadata_and_halt",
})
ALLOWED_COLLECT = frozenset({
    "md_state", "exception_reason_code", "firmware_versions",
    "channel_states",
})
FORBIDDEN_COLLECT = frozenset({
    "core_dump", "memory_dump", "nvram_content", "raw_logs",
    "sim_data", "imei",
})

# Conteudo/identidade nunca entra num manifesto, em nenhuma
# profundidade (hash e versao podem; dado de assinante nao).
FORBIDDEN_KEYS = frozenset({
    "content", "data", "base64", "payload", "dump", "imei", "meid",
    "imsi", "iccid", "msisdn", "serial", "mac_address",
    "calibration", "raw_bytes", "hex_dump", "at_command",
})

TOP_KEYS = frozenset({
    "schema", "kernel", "device", "soc", "flashable",
    "authorizes_flash", "authorizes_write", "authorizes_reset",
    "synthetic", "phases", "channels", "firmware",
    "exception_policy",
})
PHASE_KEYS = frozenset({"phase", "action"})
CHANNEL_KEYS = frozenset({"name", "transport", "direction", "access"})
FIRMWARE_KEYS = frozenset({"component", "version", "sha256"})
POLICY_KEYS = frozenset({"on_exception", "max_auto_resets", "collect"})

# Tetos anti-abuso: plano maior que isto nao e inspecao, e FAIL.
MAX_PHASES = 16
MAX_CHANNELS = 16
MAX_FIRMWARE = 8
