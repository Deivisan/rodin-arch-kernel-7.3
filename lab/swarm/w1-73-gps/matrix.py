"""Matriz GNSS/connsys + NVRAM sagrada — rodin (MT6899), Linux 7.3.

NAO-FLASHABLE. Somente dados: nenhuma operacao e executada aqui.
O GNSS do MT6899 vive no subsistema de conectividade (connsys),
compartilhando NVRAM/calibracao com o modem: escrita em particao
sagrada pode matar calibracao/identidade de forma irreversivel.
Localizacao e dado pessoal: coordenada/NMEA/efemeride nunca entra
num manifesto — hash e metadado sim, posicao nao. Qualquer proposta
alem de metadado/hash somente-leitura e recusada (fail-closed).
"""

# Particoes sagradas: nunca escrever, apagar, formatar, despejar conteudo.
# Guardam calibracao RF (incl. GNSS) e identidade do aparelho.
SACRED_PARTITIONS = frozenset({
    "nvram", "nvdata", "nvcfg",
    "protect1", "protect2",
    "sec1", "proinfo", "frp", "persist",
})

# Firmware do subsistema de conectividade/modem: metadado/hash RO ok;
# escrita = flash (proibido nesta lane).
FIRMWARE_PARTITIONS = frozenset({
    "md1img", "md1dsp", "md3img", "ccu", "scp", "sspm", "dpm", "mcupm",
})

ALLOWED_PARTITIONS = SACRED_PARTITIONS | FIRMWARE_PARTITIONS

# Nos GNSS candidatos a userspace no connsys/STP. Allowlist conservadora:
# presenca real no rodin/7.3 NAO esta provada — por isso probe_driver com
# state=absent e resultado valido, e nenhum no aceita op alem de
# stat/read_metadata/list_devices (nunca open/ioctl/leitura de NMEA).
GNSS_NODES = frozenset({
    "/dev/stp_gps", "/dev/gps", "/dev/gnss",
})

ALLOWED_DRIVERS = frozenset({"mtk_gnss", "connsys", "stp", "gps"})
DRIVER_STATES = frozenset({"present", "absent"})  # "unknown" = fail-closed

ALLOWED_OPS = frozenset({
    "stat", "read_metadata", "hash_readonly", "list_devices", "probe_driver",
})
# Explicitamente proibidas (documentacao; o checker recusa qualquer
# op fora de ALLOWED_OPS, esta lista so melhora a mensagem).
# Ligar RF, injetar posicao/tempo/assistencia ou apagar aiding data
# mexe no GNSS vivo e/ou vaza/forja localizacao: proibido aqui.
FORBIDDEN_OPS = frozenset({
    "write", "erase", "format", "flash", "dump", "dd", "mkfs", "ioctl",
    "mmap_write", "open_rw", "truncate", "restore", "backup_content",
    "gnss_start", "gnss_stop", "rf_on", "inject_location",
    "inject_time", "inject_ephemeris", "delete_aiding_data",
    "set_agps_server", "nmea_read", "nmea_write", "bind", "unbind",
    "load_module", "nvram_write",
})

ALLOWED_MODES = frozenset({"ro", "readonly"})

# Chaves proibidas em qualquer profundidade: localizacao, assistencia
# e identidade nunca entram num manifesto (hash sim, dado nao).
FORBIDDEN_KEYS = frozenset({
    "content", "data", "base64", "payload", "dump",
    "latitude", "longitude", "coordinates", "location", "nmea",
    "ephemeris", "almanac", "aiding_data", "agps",
    "imei", "meid", "serial", "mac_address", "calibration",
    "raw_bytes", "hex_dump",
})

TOP_KEYS = frozenset({
    "schema", "kernel", "device", "soc", "flashable",
    "authorizes_flash", "authorizes_write", "authorizes_rf",
    "synthetic", "operations",
})
OP_KEYS = frozenset({
    "op", "target", "mode", "driver", "state",
    "hash_algo", "read_count", "hashes",
})
SCHEMA = "w1-73-gps/v1"
