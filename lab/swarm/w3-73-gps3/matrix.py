"""Matriz GNSS w3 — rodin (MT6899), Linux 7.3. NAO-FLASHABLE.

Evolucao w3 sobre w1-73-gps: alem de NVRAM sagrada/hash RO, cobre
metadado de DT, versao de firmware connsys, HAL e power-domain
(somente presenca/estado declarado), e fecha as portas que w1 nao
nomeava: AGPS/SUPL (rede), servico de localizacao, bias de antena/
LNA/TCXO, clock/regulator/pinctrl do GNSS e propriedades persistentes.
Somente dados: nenhuma operacao e executada aqui. Localizacao,
assistencia e identidade nunca entram num manifesto.
"""

SACRED_PARTITIONS = frozenset({
    "nvram", "nvdata", "nvcfg", "protect1", "protect2",
    "sec1", "proinfo", "frp", "persist",
})
FIRMWARE_PARTITIONS = frozenset({
    "md1img", "md1dsp", "md3img", "ccu", "scp", "sspm", "dpm", "mcupm",
})
ALLOWED_PARTITIONS = SACRED_PARTITIONS | FIRMWARE_PARTITIONS

# Presenca nao provada no rodin/7.3: probe absent e resultado honesto.
GNSS_NODES = frozenset({"/dev/stp_gps", "/dev/gps", "/dev/gnss"})
# Sysfs/DT somente metadado de presenca; nunca leitura de valor bruto.
SYSFS_NODES = frozenset({
    "/sys/class/gnss", "/sys/bus/platform/drivers/mtk-gnss",
    "/sys/bus/platform/drivers/connsys",
})
DT_NODES = frozenset({
    "/proc/device-tree/soc/gnss", "/proc/device-tree/soc/connsys",
    "/proc/device-tree/soc/stp",
})
ALLOWED_DT_PROPERTIES = frozenset({"compatible", "status", "phandle"})
DT_VALUE_CLASSES = frozenset({"present", "absent", "okay", "disabled"})

ALLOWED_DRIVERS = frozenset({
    "mtk_gnss", "connsys", "stp", "gps", "gnss_hal",
})
DRIVER_STATES = frozenset({"present", "absent"})
POWER_DOMAINS = frozenset({"connsys", "gnss", "tcxo", "lna"})
POWER_STATES = frozenset({"present", "absent", "disabled"})
# "enabled/on/active/unknown" nao prova estado seguro: fail-closed.
HAL_INTERFACES = frozenset({
    "android.hardware.gnss", "vendor.mediatek.hardware.gnss",
})
FIRMWARE_SOURCES = frozenset({"md1img", "md3img", "connsys"})

ALLOWED_OPS = frozenset({
    "stat", "read_metadata", "hash_readonly", "list_devices",
    "probe_driver", "read_dt_property", "read_firmware_version",
    "check_power_domain", "check_hal_interface",
})
FORBIDDEN_OPS = frozenset({
    "write", "erase", "format", "flash", "dump", "dd", "mkfs", "ioctl",
    "mmap_write", "open_rw", "truncate", "restore", "backup_content",
    "gnss_start", "gnss_stop", "rf_on", "inject_location",
    "inject_time", "inject_ephemeris", "delete_aiding_data",
    "set_agps_server", "nmea_read", "nmea_write", "bind", "unbind",
    "load_module", "nvram_write",
    # w3: rede/assistencia/servico de localizacao
    "supl_connect", "agps_download", "xtra_download", "psds_download",
    "enable_location", "request_location_updates", "gpsd_start",
    "hal_start", "hal_call", "set_gps_property", "set_property",
    # w3: hardware vivo (antena/clock/power/pin)
    "set_antenna_bias", "lna_on", "tcxo_on", "clk_enable",
    "regulator_enable", "pinctrl_set", "gpio_set", "power_on",
    "reset_gnss", "firmware_load", "connsys_reset",
})
ALLOWED_MODES = frozenset({"ro", "readonly"})

FORBIDDEN_KEYS = frozenset({
    "content", "data", "base64", "payload", "dump",
    "latitude", "longitude", "coordinates", "location", "nmea",
    "ephemeris", "almanac", "aiding_data", "agps",
    "imei", "meid", "serial", "mac_address", "calibration",
    "raw_bytes", "hex_dump",
    # w3
    "supl", "supl_server", "apn", "msisdn", "subscriber", "imsi",
    "pseudorange", "carrier_phase", "doppler", "cn0", "prn_list",
    "satellites", "ttff", "utc", "gps_time", "antenna_bias",
    "property_value", "raw_value", "value",
})
# Substrings proibidas em qualquer valor string (NMEA/rede/flash).
FORBIDDEN_VALUE_MARKERS = (
    "$gp", "$gn", "$gl", "$ga", "supl.", "fastboot", "mmcblk",
    "userdata", "http://", "https://", "ftp://",
)

TOP_KEYS = frozenset({
    "schema", "kernel", "device", "soc", "flashable",
    "authorizes_flash", "authorizes_write", "authorizes_rf",
    "authorizes_location", "authorizes_network",
    "synthetic", "operations",
})
OP_KEYS = frozenset({
    "op", "target", "mode", "driver", "state",
    "hash_algo", "read_count", "hashes",
    "property", "value_class", "domain", "interface", "source",
})
SCHEMA = "w3-73-gps3/v1"
MAX_OPERATIONS = 32
MAX_MANIFEST_BYTES = 65536
