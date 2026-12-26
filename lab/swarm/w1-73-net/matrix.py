"""Matriz de rede (net) — rodin (MT6899), Linux 7.3.

NAO-FLASHABLE. Somente dados: nenhuma operacao e executada aqui.
Escopo: caminho de dados de rede do aparelho — CCMNI (dados do modem
via CCCI), WLAN/CONSYS-CONNINFRA (Wi-Fi), tethering USB (RNDIS/NCM) e
loopback. Mudar estado de link, endereco, rota, firewall, rfkill ou
firmware de conectividade pode derrubar radio/rede e, no caso de
calibracao/MAC gravados, danificar identidade de forma persistente.
Por isso a lane so julga propostas somente-leitura (fail-closed).
"""

# Interfaces conhecidas/esperadas no rodin. Qualquer outra (eth0 de
# bancada, wwan0 generico, wildcard) esta fora: sem prova, FAIL.
ALLOWED_INTERFACES = frozenset({
    "lo",
    "wlan0", "p2p0", "ap0",          # Wi-Fi STA / P2P / AP (CONSYS)
    "ccmni0", "ccmni1", "ccmni2", "ccmni3",  # dados do modem (CCCI)
    "rndis0", "usb0",                # tethering USB (gadget RNDIS/NCM)
})

# Alvos sysfs/proc somente-leitura derivados das interfaces acima.
SYSFS_PREFIX = "/sys/class/net/"
ALLOWED_PROC = frozenset({"/proc/net/dev", "/proc/net/route"})

ALLOWED_DRIVERS = frozenset({
    "ccmni", "mtk_ccmni", "wlan", "mtk_wlan", "conninfra", "consys",
    "cfg80211", "mac80211", "rndis", "u_ether", "usb_f_rndis",
    "usb_f_ncm",
})
DRIVER_STATES = frozenset({"present", "absent"})  # "unknown" = fail-closed
LINK_STATES = frozenset({"up", "down"})           # idem

ALLOWED_OPS = frozenset({
    "stat", "read_metadata", "list_interfaces", "probe_driver",
    "read_counters", "link_state",
})
# Explicitamente proibidas (documentacao; o checker recusa qualquer
# op fora de ALLOWED_OPS, esta lista so melhora a mensagem).
FORBIDDEN_OPS = frozenset({
    "link_up", "link_down", "set_mtu", "set_mac", "mac_spoof",
    "addr_add", "addr_del", "route_add", "route_del", "iptables",
    "nftables", "tc_qdisc", "rfkill_unblock", "rfkill_block",
    "iw_connect", "iw_scan_trigger", "hostapd_start", "wpa_connect",
    "ethtool_set", "sysctl_write", "modprobe", "rmmod",
    "firmware_load", "tcpdump", "packet_capture", "dhcp_client",
    "dhcp_server", "bridge_add", "vlan_add", "write", "ioctl",
})

ALLOWED_MODES = frozenset({"ro", "readonly"})

# Contadores agregados permitidos: numero sim, conteudo/identidade nao.
ALLOWED_COUNTERS = frozenset({
    "rx_bytes", "tx_bytes", "rx_packets", "tx_packets",
    "rx_errors", "tx_errors", "rx_dropped", "tx_dropped",
})

# MTU plausivel para as interfaces da lane (ccmni/wlan/rndis ~1500).
MTU_MIN, MTU_MAX = 576, 9000

# Chaves proibidas em qualquer profundidade: identidade/conteudo de
# rede nunca entra num manifesto (contador pode, pacote/MAC/SSID nao).
FORBIDDEN_KEYS = frozenset({
    "mac_address", "mac", "bssid", "ssid", "psk", "password",
    "ip_address", "ipv4", "ipv6", "payload", "packet", "pcap",
    "content", "data", "base64", "imei", "serial", "calibration",
    "raw_bytes", "hex_dump", "dns_server", "gateway",
})

TOP_KEYS = frozenset({
    "schema", "kernel", "device", "soc", "flashable",
    "authorizes_flash", "authorizes_write", "authorizes_network_change",
    "synthetic", "operations",
})
OP_KEYS = frozenset({
    "op", "target", "mode", "driver", "state", "counters", "mtu",
})
SCHEMA = "w1-73-net/v1"
