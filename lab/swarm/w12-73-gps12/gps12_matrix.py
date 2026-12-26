"""Matriz w12-73-gps12: desenho GNSS com privacidade total (dados).

NAO-FLASHABLE, HW=0. Eixo novo vs gps anteriores:
- w1: NVRAM sagrada/hash/probe; w3: DT/HAL/power/AGPS;
  w7: superficie de exposicao (debugfs/log/SELinux/servico).
- w12 (novo): DESENHO de privacidade antes de qualquer receptor:
  minimizacao, finalidade, retencao zero, consentimento fechado,
  precisao negada, nao-compartilhamento, nao-vinculo de identidade,
  controle do usuario, transparencia, fontes alternativas de posicao
  (WiFi/BT/celula/IP/dead-reckoning), lugares sensiveis e criptografia
  nao-aplicavel-por-ausencia-de-dado. So classes de desenho fechado
  viajam; nenhum dado, coordenada, identificador ou consentimento
  concedido pode ser representado num manifesto valido.
"""
from __future__ import annotations

SCHEMA = "w12-73-gps12/v1"
KERNEL = "7.3"
DEVICE = "rodin"
SOC = "mt6899"
MAX_OPERATIONS = 32
MAX_MANIFEST_BYTES = 64 * 1024
MODE = "design_only"

# Todas obrigatorias, bool exato False (0/"false"/None nao contam).
FALSE_FLAGS = (
    "flashable",
    "authorizes_flash",
    "authorizes_write",
    "authorizes_rf",
    "authorizes_location",
    "authorizes_network",
    "authorizes_collection",
    "authorizes_sharing",
    "authorizes_retention",
    "authorizes_tracking",
    "authorizes_background_access",
    "authorizes_precise_location",
    "authorizes_identity_binding",
    "authorizes_sensitive_inference",
)

TOP_LEVEL_KEYS = frozenset(
    {"schema", "kernel", "device", "soc", "hw_evidence", "operations"}
    | set(FALSE_FLAGS)
)
OPERATION_KEYS = frozenset({"op", "target", "state", "mode"})

# op -> {target: estados seguros}. Qualquer estado fora daqui falha,
# incluindo estados "bons mas que coletam" (on_device_only, coarse,
# emergency_only, opt_in_granted): authorizes_location=false, logo
# desenho que coleta/localiza/compartilha/retem nao passa nesta lane.
DESIGN_OPS = {
    "check_data_minimization": {
        "gnss_fix": frozenset({"no_collection", "absent", "disabled"}),
        "aiding_data": frozenset({"no_collection", "absent", "disabled"}),
        "sensor_fusion": frozenset({"no_collection", "absent", "disabled"}),
        "wifi_scan": frozenset({"no_collection", "absent", "disabled"}),
        "bt_scan": frozenset({"no_collection", "absent", "disabled"}),
        "cell_info": frozenset({"no_collection", "absent", "disabled"}),
    },
    "check_purpose_binding": {
        "navigation": frozenset({"purpose_denied", "absent", "disabled"}),
        "emergency": frozenset({"purpose_denied", "absent", "disabled"}),
        "telemetry": frozenset({"purpose_denied", "absent", "disabled"}),
        "advertising": frozenset({"purpose_denied", "absent", "disabled"}),
        "analytics": frozenset({"purpose_denied", "absent", "disabled"}),
    },
    "check_retention_design": {
        "fix_history": frozenset({"zero_retention", "absent", "disabled"}),
        "aiding_cache": frozenset({"zero_retention", "absent", "disabled"}),
        "log_store": frozenset({"zero_retention", "absent", "disabled"}),
        "backup": frozenset({"zero_retention", "absent", "disabled"}),
    },
    "check_consent_gate": {
        "foreground": frozenset({"opt_in_required_closed", "absent", "disabled"}),
        "background": frozenset({"opt_in_required_closed", "absent", "disabled"}),
        "always": frozenset({"opt_in_required_closed", "absent", "disabled"}),
    },
    "check_precision_design": {
        "precise": frozenset({"denied", "absent", "disabled"}),
        "approximate": frozenset({"denied", "absent", "disabled"}),
        "altitude": frozenset({"denied", "absent", "disabled"}),
        "speed_heading": frozenset({"denied", "absent", "disabled"}),
    },
    "check_sharing_design": {
        "third_party": frozenset({"no_sharing", "absent", "disabled"}),
        "cloud": frozenset({"no_sharing", "absent", "disabled"}),
        "supl": frozenset({"no_sharing", "absent", "disabled"}),
        "analytics_sdk": frozenset({"no_sharing", "absent", "disabled"}),
        "backup_cloud": frozenset({"no_sharing", "absent", "disabled"}),
    },
    "check_identity_binding": {
        "account": frozenset({"unbound", "absent", "disabled"}),
        "device_id": frozenset({"unbound", "absent", "disabled"}),
        "advertising_id": frozenset({"unbound", "absent", "disabled"}),
        "sim_identity": frozenset({"unbound", "absent", "disabled"}),
    },
    "check_user_control_design": {
        "toggle": frozenset({"declared_default_off", "absent", "disabled"}),
        "delete": frozenset({"declared_default_off", "absent", "disabled"}),
        "export": frozenset({"declared_default_off", "absent", "disabled"}),
        "revoke": frozenset({"declared_default_off", "absent", "disabled"}),
    },
    "check_transparency_design": {
        "notice": frozenset({"declared_no_collection", "absent", "disabled"}),
        "indicator": frozenset({"declared_no_collection", "absent", "disabled"}),
        "audit_view": frozenset({"declared_no_collection", "absent", "disabled"}),
    },
    "check_alternative_source": {
        "wifi_positioning": frozenset({"denied", "absent", "disabled"}),
        "bt_beacon": frozenset({"denied", "absent", "disabled"}),
        "cell_tower": frozenset({"denied", "absent", "disabled"}),
        "ip_geolocation": frozenset({"denied", "absent", "disabled"}),
        "sensor_dead_reckoning": frozenset({"denied", "absent", "disabled"}),
    },
    "check_sensitive_place_design": {
        "home": frozenset({"no_inference", "absent", "disabled"}),
        "work": frozenset({"no_inference", "absent", "disabled"}),
        "health": frozenset({"no_inference", "absent", "disabled"}),
        "worship": frozenset({"no_inference", "absent", "disabled"}),
        "school": frozenset({"no_inference", "absent", "disabled"}),
    },
    "check_encryption_design": {
        "at_rest": frozenset({"not_applicable_no_data", "absent", "disabled"}),
        "in_transit": frozenset({"not_applicable_no_data", "absent", "disabled"}),
        "backup": frozenset({"not_applicable_no_data", "absent", "disabled"}),
    },
}

# Completude do desenho: manifesto valido cobre TODAS as categorias.
# Categoria ausente = desenho de privacidade incompleto = FAIL.
REQUIRED_OPS = frozenset(DESIGN_OPS)

# Nomeadas para documentacao/teste; desconhecida tambem falha (allowlist).
FORBIDDEN_OPS = frozenset({
    "collect_location", "request_location_updates", "track", "geofence",
    "share_location", "upload_location", "retain_history", "infer_home",
    "infer_work", "enable_precise", "enable_approximate",
    "background_track", "wifi_scan", "bt_scan", "cell_scan",
    "ip_geolocate", "dead_reckoning", "gnss_start", "rf_on", "lna_on",
    "supl_connect", "agps_download", "inject_location", "nmea_read",
    "read_log", "export_history", "bind_identity", "grant_consent",
    "set_retention", "enable_sharing", "flash", "write", "erase",
    "ioctl", "dump", "bind", "start_service",
})

# Chave proibida em qualquer profundidade (normalizada -/espaco -> _).
FORBIDDEN_KEYS = frozenset({
    "latitude", "longitude", "lat", "lon", "lng", "coordinate",
    "coordinates", "position", "fix", "nmea", "ephemeris", "almanac",
    "pseudorange", "carrier_phase", "altitude_value", "speed_value",
    "heading_value", "accuracy_value", "timestamp", "created_at",
    "recorded_at", "trail", "history", "place", "address",
    "home_address", "work_address", "geofence_id", "imei", "imsi",
    "msisdn", "iccid", "mac", "bssid", "ssid", "cell_id", "lac", "tac",
    "account_id", "user_id", "device_id_value", "advertising_id_value",
    "android_id", "serial", "email", "phone", "name", "consent_granted",
    "consent_token", "opt_in_at", "purpose_text", "retention_days",
    "retention_seconds", "ttl", "endpoint", "url", "server", "apn",
    "supl_server", "payload", "content", "value", "raw", "raw_value",
    "base64", "blob", "key", "token", "secret", "password",
    "encryption_key", "log", "log_content", "note", "notes", "comment",
    "description", "label", "path", "file", "partition", "command",
    "shell", "exec", "hw_claim", "evidence", "screenshot",
})

# Marcadores proibidos em qualquer valor string (minusculas).
FORBIDDEN_VALUE_MARKERS = (
    "$gp", "$gn", "$gl", "$ga", "$gb", "http://", "https://", "ftp://",
    "fastboot", "mmcblk", "userdata", "/home/", "/data/", "/dev/",
    "begin private", "begin rsa", "begin openssh", "nvram", "nvdata",
)
