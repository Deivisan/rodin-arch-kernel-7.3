"""Matriz w6-73-ufs6: envelope HBA x link negociado (rodin/MT6899, 7.3).

Eixo novo vs w1 (operacao isolada), w3 (coerencia de cadeia), w4
(serie temporal) e w5 (topologia/layout); nao ha doc w2 de UFS.
Aqui julga-se so a coerencia entre capacidade declarada do host
(UFSHCI: versao, gear/lanes maximos, filas NUTRS/NUTMRS, features)
e o estado negociado declarado (link HS, TX/RX, filas em uso,
features ligadas). Numeros sao sanidade generica declarada, nao
especificacao do rodin. NAO-FLASHABLE, HW=0, zero escrita em UFS:
nenhuma operacao/alvo/caminho e aceito, nem como "leitura".
"""

SCHEMA = "w6-73-ufs6/v1"
KERNEL = "7.3"
DEVICE = "rodin"
SOC = "mt6899"
HW_EVIDENCE_REQUIRED = 0  # lane offline: nenhuma prova de hardware
ALLOWED_SOURCES = {"synthetic_fixture", "declared_offline"}

TOP_KEYS = {
    "schema", "kernel", "device", "soc", "flashable", "authorizes",
    "authorizes_flash", "authorizes_write", "hw_evidence",
    "synthetic", "source", "hba", "link", "power", "queues",
    "features",
}
FALSE_EXACT_FIELDS = (
    "flashable", "authorizes", "authorizes_flash", "authorizes_write",
)

HBA_KEYS = {
    "ufs_version", "max_gear", "max_lanes", "rate_a_supported",
    "rate_b_supported", "nutrs", "nutmrs", "auto_hibern8_supported",
    "clock_scaling_supported", "crypto_supported", "crypto_slots",
    "write_booster_supported", "wb_max_bytes", "rpmb_supported",
}
LINK_KEYS = {"gear", "lanes", "rate", "declared_total_mbps"}
POWER_KEYS = {"mode", "tx_gear", "rx_gear", "tx_lanes", "rx_lanes"}
QUEUES_KEYS = {"outstanding_cmds", "outstanding_task_mgmt"}
FEATURES_KEYS = {
    "auto_hibern8_enabled", "auto_hibern8_timer_ms",
    "clock_scaling_enabled", "write_booster_enabled",
    "wb_buffer_bytes", "crypto_enabled", "crypto_keys_in_use",
}
SECTION_KEYS = {
    "hba": HBA_KEYS, "link": LINK_KEYS, "power": POWER_KEYS,
    "queues": QUEUES_KEYS, "features": FEATURES_KEYS,
}
BOOL_FIELDS = {
    "hba": ("rate_a_supported", "rate_b_supported",
            "auto_hibern8_supported", "clock_scaling_supported",
            "crypto_supported", "write_booster_supported",
            "rpmb_supported"),
    "features": ("auto_hibern8_enabled", "clock_scaling_enabled",
                 "write_booster_enabled", "crypto_enabled"),
}

# Teto de gear HS por versao declarada (envelope, nao spec do rodin):
# declarar gear acima do teto da propria versao e incoerente.
VERSION_MAX_GEAR = {"2.1": 3, "3.0": 4, "3.1": 4, "4.0": 5, "4.1": 5}
# Write Booster so existe a partir da geracao 3.1 declarada.
WB_VERSIONS = {"3.1", "4.0", "4.1"}
# Crypto inline declarado exige geracao >= 3.0 neste envelope.
CRYPTO_VERSIONS = {"3.0", "3.1", "4.0", "4.1"}

GEAR_RANGE = (1, 5)          # HS-G1..HS-G5
LANES_RANGE = (1, 2)
RATES = {"A", "B"}
# Mbps nominais por lane (tabela interna de sanidade: dobra por gear,
# serie B = A * 7/6). declared_total_mbps tem de fechar exato.
MBPS_PER_LANE = {
    (1, "A"): 1248, (1, "B"): 1456,
    (2, "A"): 2496, (2, "B"): 2912,
    (3, "A"): 4992, (3, "B"): 5824,
    (4, "A"): 9984, (4, "B"): 11648,
    (5, "A"): 19968, (5, "B"): 23296,
}
# Escopo desta lane: envelope de link HS negociado. Modo slow/PWM
# declarado junto de gear HS e incoerente aqui (nao e afirmacao de
# que o aparelho nao saiba PWM; e fora do escopo julgado).
POWER_MODES = {"fast", "fast_auto"}
MAX_TX_RX_GEAR_DIFF = 1
MAX_TX_RX_LANES_DIFF = 1

NUTRS_RANGE = (1, 32)        # slots UTP transfer request declarados
NUTMRS_RANGE = (1, 8)        # slots UTP task management declarados
CRYPTO_SLOTS_RANGE = (1, 32)  # quando crypto_supported; senao 0

AH_TIMER_MS_RANGE = (10, 10000)
AH_TIMER_MS_STEP = 10
MIB = 1024 ** 2
WB_BYTES_RANGE = (16 * MIB, 2 * 1024 * MIB)
WB_ALIGN = MIB

# Ops que mexem no estado vivo: listadas p/ teste/documentacao. Esta
# lane nem aceita declarar operacao; qualquer uma = FAIL.
FORBIDDEN_OPS = {
    "write", "erase", "format", "flash", "ioctl", "query",
    "rpmb_write", "set_attribute", "set_flag", "provision",
    "create_lu", "delete_lu", "repartition", "blkdiscard",
    "fstrim", "write_booster_flush", "hibern8_enter",
    "hibern8_exit", "set_active_slot", "slot_switch",
    "power_mode_change", "gear_change", "lane_change",
    "clock_scaling_set", "auto_hibern8_set", "crypto_key_program",
    "task_mgmt_abort", "reset", "link_startup",
}
# Chaves proibidas em qualquer profundidade: operacao/alvo/caminho,
# conteudo e chave/serial nunca viajam num manifesto desta lane.
FORBIDDEN_KEYS = {
    "operations", "operation", "op", "ops", "target", "targets",
    "path", "paths", "command", "cmd", "argv", "device_path",
    "content", "data", "base64", "hex", "payload", "dump",
    "serial", "serial_number", "rpmb_key", "auth_key", "key",
    "keys", "password", "token", "secret",
}
