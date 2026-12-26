"""Matriz GNSS w7 gps7 -- rodin (MT6899), Linux 7.3. NAO-FLASHABLE.

Eixo novo vs w1-73-gps (NVRAM sagrada/hash RO/probe) e w3-73-gps3
(DT/HAL/power-domain/AGPS fechado): a superficie de EXPOSICAO do GNSS
fora do receptor -- debugfs/proc, logs connsys/mtklog/coredump,
rotulo SELinux, permissao ueventd, servico init, wakelock/suspend e
coexistencia STP com BT/WiFi/modem/FM. E por essas portas que
posicao vaza sem ninguem "ligar o GPS": log verboso, no world-readable,
dominio permissivo, servico rodando. Aqui so se declara CLASSE de
estado seguro (ausente/desabilitado/confinado/restrito/redigido/
isolado); conteudo de log, contexto bruto, uid/gid e bits de
permissao nunca viajam. Somente dados: nada e executado.
"""

SACRED_PARTITIONS = frozenset({
    "nvram", "nvdata", "nvcfg", "protect1", "protect2",
    "sec1", "proinfo", "frp", "persist",
})
FIRMWARE_PARTITIONS = frozenset({
    "md1img", "md1dsp", "md3img", "ccu", "scp", "sspm", "dpm", "mcupm",
})
ALLOWED_PARTITIONS = SACRED_PARTITIONS | FIRMWARE_PARTITIONS

# Presenca nao provada no rodin/7.3: absent e resultado honesto.
GNSS_NODES = frozenset({"/dev/stp_gps", "/dev/gps", "/dev/gnss"})
SYSFS_NODES = frozenset({
    "/sys/class/gnss", "/sys/bus/platform/drivers/mtk-gnss",
    "/sys/bus/platform/drivers/connsys",
})
LABEL_NODES = GNSS_NODES | SYSFS_NODES

ALLOWED_DRIVERS = frozenset({"mtk_gnss", "connsys", "stp", "gps"})
DRIVER_STATES = frozenset({"present", "absent"})

# Classes seguras por superficie; qualquer outra = FAIL (fail-closed).
# "permissive/unlabeled/world_*/enabled/running/verbose/raw/
# shared_active/held/unknown" nao prova superficie fechada.
SELINUX_STATES = frozenset({"confined", "absent"})
UEVENTD_STATES = frozenset({"restricted", "absent"})
DEBUG_SURFACES = frozenset({
    "debugfs_gnss", "proc_gnss", "connsys_log", "mtklog", "coredump",
})
LOG_SURFACES = frozenset({"connsys_log", "mtklog"})
DEBUG_STATES = frozenset({"absent", "disabled"})
LOG_STATES = DEBUG_STATES | {"redacted"}
INIT_SERVICES = frozenset({
    "gpsd", "mnld", "mtk_gnss_hal", "connsys_logger",
})
INIT_STATES = frozenset({"absent", "disabled"})
COEX_DOMAINS = frozenset({"bt", "wifi", "modem", "fm"})
COEX_STATES = frozenset({"absent", "disabled", "isolated_declared"})
WAKELOCK_DOMAINS = frozenset({"gnss", "connsys"})
WAKELOCK_STATES = frozenset({"absent", "disabled"})

ALLOWED_OPS = frozenset({
    "stat", "read_metadata", "hash_readonly", "list_devices",
    "probe_driver",
    # w7: classes de exposicao, nunca conteudo nem controle
    "check_selinux_label_class", "check_ueventd_permission_class",
    "check_debug_surface", "check_init_service",
    "check_coexistence_domain", "check_wakelock_surface",
})
FORBIDDEN_OPS = frozenset({
    "write", "erase", "format", "flash", "dump", "dd", "mkfs", "ioctl",
    "open_rw", "truncate", "restore", "backup_content",
    "gnss_start", "gnss_stop", "rf_on", "inject_location",
    "inject_time", "inject_ephemeris", "delete_aiding_data",
    "nmea_read", "nmea_write", "bind", "unbind", "load_module",
    "nvram_write", "supl_connect", "agps_download", "xtra_download",
    "enable_location", "request_location_updates", "hal_call",
    "set_gps_property", "lna_on", "tcxo_on", "clk_enable",
    "regulator_enable", "pinctrl_set", "gpio_set", "power_on",
    "reset_gnss", "firmware_load", "connsys_reset",
    # w7: ler/mexer na superficie de exposicao
    "read_log", "dump_log", "logcat_read", "dmesg_read",
    "debugfs_read", "proc_read_content", "coredump_read",
    "ramdump_collect", "mtklog_start", "mtklog_stop", "trace_start",
    "ftrace_enable", "bugreport_collect", "dumpsys_gnss",
    "set_selinux_permissive", "setenforce", "relabel", "restorecon",
    "chmod", "chown", "set_ueventd_rule",
    "start_service", "stop_service", "restart_service", "set_property",
    "coex_set", "bt_coex_set", "wifi_coex_set", "stp_mux_set",
    "wakelock_acquire", "wakelock_release", "suspend_block",
    "suspend_allow", "power_hint",
})
ALLOWED_MODES = frozenset({"ro", "readonly"})

FORBIDDEN_KEYS = frozenset({
    "content", "data", "base64", "payload", "dump",
    "latitude", "longitude", "coordinates", "location", "nmea",
    "ephemeris", "almanac", "aiding_data", "agps",
    "imei", "meid", "serial", "mac_address", "calibration",
    "raw_bytes", "hex_dump", "supl_server", "apn", "imsi", "msisdn",
    "pseudorange", "carrier_phase", "doppler", "cn0", "satellites",
    "ttff", "gps_time", "raw_value", "value",
    # w7: conteudo/identidade da superficie de exposicao
    "log_content", "logcat", "dmesg", "trace_content", "ftrace",
    "coredump_content", "ramdump", "bugreport", "dumpsys",
    "selinux_context", "context_label", "uid", "gid", "owner",
    "group", "permission_bits", "mode_bits", "pid", "cmdline",
    "wakelock_name", "service_pid",
})
FORBIDDEN_VALUE_MARKERS = (
    "$gp", "$gn", "$gl", "$ga", "supl.", "fastboot", "mmcblk",
    "userdata", "http://", "https://", "ftp://", "logcat",
    "bugreport",
)

TOP_KEYS = frozenset({
    "schema", "kernel", "device", "soc", "flashable",
    "authorizes_flash", "authorizes_write", "authorizes_rf",
    "authorizes_location", "authorizes_network",
    "authorizes_debug", "authorizes_log_access",
    "authorizes_coexistence_change", "authorizes_service_control",
    "synthetic", "operations",
})
OP_KEYS = frozenset({
    "op", "target", "mode", "driver", "state",
    "hash_algo", "read_count", "hashes",
    "node", "surface", "service", "domain",
})
SCHEMA = "w7-73-gps7/v1"
MAX_OPERATIONS = 32
MAX_MANIFEST_BYTES = 65536
