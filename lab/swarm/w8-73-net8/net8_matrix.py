"""Dados da lane w8-73-net8: integridade temporal de contadores/carrier.

Eixo distinto de w1-73-net (snapshot de interfaces/contadores) e de
w3-73-net3 (plano de controle netd/nft/BPF/DNS/VPN): aqui o objeto e a
SERIE TEMPORAL sintetica -- monotonicidade, epoch em reset/reenumeracao,
congelamento em carrier-down, coerencia bytes/pacotes, debounce de flap
e suspend/resume. Nada executa, nada prova hardware (HW=0).
"""

SCHEMA = "w8-73-net8/v1"
KERNEL = "7.3"
DEVICE = "rodin"
SOC = "mt6899"
VERDICT = "NAO-FLASHABLE"
MODE = "offline-audit"

# iface -> kind obrigatorio (usb0 = CDC-ECM; ACM e canal de controle,
# nunca interface de rede contada -- ver control_channel no checker).
IFACE_KIND = {
    "usb0": "cdc-ecm",
    "ccmni0": "ccmni",
    "wlan0": "wlan",
    "lo": "loopback",
}
REQUIRED_IFACE = "usb0"

CARRIERS = {"up", "down"}
EVENTS = {
    "none", "carrier_up", "carrier_down",
    "suspend", "resume", "reenumerate", "reset",
}
EPOCH_EVENTS = {"reenumerate", "reset"}

COUNTERS = (
    "rx_bytes", "tx_bytes", "rx_packets", "tx_packets",
    "rx_dropped", "tx_dropped", "rx_errors", "tx_errors",
)

TOP_KEYS = {
    "schema", "kernel", "device", "soc", "verdict", "hw_percent",
    "flashable", "authorizes", "authorizes_flash", "authorizes_write",
    "authorizes_network_change", "executes_hardware", "mode",
    "reference_66", "control_channel", "traces", "summary",
}
FALSE_FLAGS = (
    "flashable", "authorizes", "authorizes_flash", "authorizes_write",
    "authorizes_network_change", "executes_hardware",
)
REFERENCE_KEYS = {"usb_ecm_acm_drops", "proves_73"}
CONTROL_KEYS = {"kind", "counted_as_net", "drops_attributed"}
TRACE_KEYS = {"iface", "kind", "mtu", "samples", "declared"}
SAMPLE_KEYS = {"t_ms", "epoch", "carrier", "event", *COUNTERS}
DECLARED_KEYS = {
    "samples", "epochs", "carrier_flaps", "rx_bytes_delta",
    "tx_bytes_delta", "dropped_delta", "errors_delta", "drop_ratio_ppm",
}
SUMMARY_KEYS = {
    "traces", "total_flaps", "total_dropped_delta",
    "any_drop", "ecm_zero_drop_in_trace",
}

MTU_MIN, MTU_MAX = 576, 9000
MIN_INTERVAL_MS = 10
MAX_GAP_MS = 60_000          # acima: so resume/reenumerate explica
FLAP_DEBOUNCE_MS = 100       # transicoes de carrier mais juntas = storm
MIN_FRAME_BYTES = 14         # cabecalho L2 minimo na contabilidade sintetica
MAX_TRACES, MIN_TRACES = 4, 2
MIN_SAMPLES, MAX_SAMPLES = 3, 64

# Identidade/conteudo nunca viaja, em qualquer profundidade.
FORBIDDEN_KEYS = {
    "mac", "mac_address", "address", "ip", "ip_address", "ipv4", "ipv6",
    "ssid", "bssid", "psk", "password", "hostname", "uid", "cidr",
    "gateway", "dns_server", "apn", "imsi", "imei", "payload", "pcap",
    "packet_capture", "serial", "path", "file_path",
}
