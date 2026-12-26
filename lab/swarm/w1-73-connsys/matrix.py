"""Matriz CONSYS (Wi-Fi/BT/GPS/FM, WMT/STP) — rodin (MT6899), Linux 7.3.

NAO-FLASHABLE. Somente dados: nenhuma operacao e executada aqui.
CONSYS e o subsistema de conectividade MediaTek: um firmware combo
serve Wi-Fi, Bluetooth, GPS e FM via WMT (gestao) e STP (transporte).
Ligar/desligar o subsistema, carregar firmware, teste de RF, escrita
de calibracao/eFuse ou de MAC/BD address mexem no hardware vivo e na
identidade de radio — tudo proibido nesta lane; so inspecao
somente-leitura no papel e julgada (fail-closed no checker).
"""

# Nos de userspace do CONSYS/WMT/STP. Sondagem e so stat/metadado;
# open_rw/ioctl/comando WMT/STP nesses nos = mexer no subsistema vivo.
CONNSYS_NODES = frozenset({
    "/dev/stpwmt", "/dev/wmtWifi", "/dev/stpbt",
    "/dev/stpgps", "/dev/fm",
})

# Particoes sagradas que guardam calibracao/identidade tambem do radio
# de conectividade (MAC Wi-Fi, BD address BT, calibracao): nunca
# escrever, apagar, formatar ou despejar conteudo; so metadado/hash RO.
SACRED_PARTITIONS = frozenset({
    "nvram", "nvdata", "nvcfg",
    "protect1", "protect2",
    "sec1", "proinfo", "frp", "persist",
})
ALLOWED_PARTITIONS = SACRED_PARTITIONS

# Firmware combo CONSYS: apenas basename de arquivo de firmware com
# extensao conhecida, sem diretorio (o checker recusa qualquer "/"
# alem do prefixo by-name e qualquer traversal/metacaractere).
FIRMWARE_EXTENSIONS = frozenset({".bin", ".cfg", ".img", ".fw"})
FIRMWARE_PREFIXES = (
    "WIFI_RAM_CODE", "BT_RAM_CODE", "WMT_SOC", "soc1_0_patch",
    "conninfra", "connsys", "mt6899_connsys",
)

ALLOWED_DRIVERS = frozenset({
    "conninfra", "mtk_connsys", "wmt", "stp", "btmtk", "mtk_wifi",
})
DRIVER_STATES = frozenset({"present", "absent"})  # "unknown" = fail-closed

ALLOWED_OPS = frozenset({
    "stat", "read_metadata", "hash_readonly", "list_devices", "probe_driver",
})
# Explicitamente proibidas (documentacao; o checker recusa qualquer
# op fora de ALLOWED_OPS, esta lista so melhora a mensagem).
FORBIDDEN_OPS = frozenset({
    "write", "erase", "format", "flash", "dump", "dd", "mkfs", "ioctl",
    "mmap_write", "open_rw", "truncate", "restore", "backup_content",
    "power_on", "power_off", "firmware_load", "wmt_command", "stp_send",
    "rf_test", "set_mac", "set_bd_address", "efuse_write",
    "calibration_write", "nvram_write",
})

ALLOWED_MODES = frozenset({"ro", "readonly"})

# Chaves proibidas em qualquer profundidade: conteudo/identidade de
# radio nunca entra num manifesto (hash sim, dado nao).
FORBIDDEN_KEYS = frozenset({
    "content", "data", "base64", "payload", "dump", "mac_address",
    "bd_address", "bt_address", "wifi_password", "psk", "ssid_list",
    "calibration", "efuse", "raw_bytes", "hex_dump", "serial",
})

TOP_KEYS = frozenset({
    "schema", "kernel", "device", "soc", "flashable",
    "authorizes_flash", "authorizes_write", "synthetic", "operations",
})
OP_KEYS = frozenset({
    "op", "target", "mode", "driver", "state",
    "hash_algo", "read_count", "hashes",
})
SCHEMA = "w1-73-connsys/v1"
