"""Matriz CONSYS8: grafo de dependencias WMT/STP/funcoes (rodin/MT6899, 7.3).

NAO-FLASHABLE, HW=0. Somente dados: nada e executado, ligado ou lido
de hardware. Eixo novo vs w1-73-connsys (allowlist de operacoes de
inspecao/hash em nos e firmware): aqui julga-se a CONSISTENCIA DE UM
PLANO DECLARATIVO em papel -- ordem de dependencias entre nucleo WMT,
transporte STP e funcoes de radio (Wi-Fi/BT/GPS/FM), unicidade de
canal logico STP por funcao e declaracao de coexistencia Wi-Fi+BT.

As regras de precedencia sao regras de auditoria do plano, NAO prova
de sequencia de bring-up em hardware (HW=0, nada validado no aparelho).
NVRAM sagrada: identidade/calibracao de radio nunca entra no plano.
"""

SCHEMA = "w8-73-connsys8/v1"

# Funcao -> (rank canonico, canal logico STP esperado, dependencias exigidas)
# rank menor = deve vir antes; dependencia so pode apontar p/ rank menor.
FUNCTIONS = {
    "wmt_core": (0, "ctrl", ()),
    "stp_transport": (1, "transport", ("wmt_core",)),
    "wifi": (2, "wifi", ("stp_transport",)),
    "bt": (2, "bt", ("stp_transport",)),
    "gps": (2, "gps", ("stp_transport",)),
    "fm": (2, "fm", ("stp_transport",)),
}
REQUIRED_FUNCTIONS = frozenset({"wmt_core", "stp_transport"})
RADIO_FUNCTIONS = frozenset({"wifi", "bt", "gps", "fm"})
CHANNELS = frozenset(spec[1] for spec in FUNCTIONS.values())

# Acoes declarativas permitidas num estagio do plano. Qualquer acao que
# ligue, carregue firmware, transmita ou escreva esta fora da allowlist.
ALLOWED_ACTIONS = frozenset({
    "declare_only", "inspect_metadata", "record_state",
})
FORBIDDEN_ACTIONS = frozenset({
    "power_on", "power_off", "firmware_load", "wmt_command", "stp_send",
    "rf_test", "transmit", "set_mac", "set_bd_address", "efuse_write",
    "calibration_write", "nvram_write", "write", "flash", "ioctl",
    "open_rw", "dump", "reset", "suspend", "resume",
})

# Coexistencia: wifi+bt no mesmo plano exige arbitracao declarada;
# sem o par, o unico valor coerente e not_applicable (mismatch = FAIL).
COEXISTENCE_MODES = frozenset({"declared_arbitration", "not_applicable"})

# Chaves proibidas em qualquer profundidade: conteudo, identidade de
# radio, calibracao e parametros de RF/power nunca entram no plano.
FORBIDDEN_KEYS = frozenset({
    "content", "data", "base64", "payload", "dump", "raw_bytes",
    "mac_address", "bd_address", "bt_address", "wifi_password", "psk",
    "ssid", "ssid_list", "calibration", "efuse", "serial", "imei",
    "rf_power", "tx_power", "voltage", "frequency_mhz", "nvram",
    "nvdata", "protect1", "protect2", "proinfo", "persist",
})

TOP_KEYS = frozenset({
    "schema", "kernel", "device", "soc", "flashable", "authorizes",
    "authorizes_flash", "authorizes_write", "synthetic",
    "coexistence_mode", "stages",
})
STAGE_KEYS = frozenset({"id", "function", "channel", "action", "depends_on"})
