"""Matriz net3 (plano de controle de rede) — rodin/MT6899, Linux 7.3.

NAO-FLASHABLE. Somente dados: nada e executado aqui.
Escopo wave-3, distinto de w1-73-net (interfaces CCMNI/WLAN/RNDIS e
contadores) e de w2-73-wifi2 (firmware/driver Wi-Fi): o plano de
controle que o Android (netd) projeta sobre o kernel — policy routing
(ip rule/fwmark), firewall nft, BPF do netd, DNS privado/resolver,
VPN tun, tethering offload, IPv6 RA/SLAAC/CLAT e conntrack/QoS.
Aplicar qualquer um deles muda o caminho de dados do aparelho inteiro
(vaza trafego fora da VPN, quebra tethering, expoe DNS, derruba dados
moveis); por isso a lane so julga desenho/auditoria offline.
"""

SCHEMA = "w3-73-net3/v1"

# Os 8 dominios do plano de controle: manifesto honesto declara todos,
# exatamente uma vez. Omitir dominio = esconder buraco = FAIL.
DOMAINS = frozenset({
    "routing_policy", "firewall_nft", "bpf_netd", "dns_resolver",
    "vpn_tun", "tethering_offload", "ipv6_clat", "conntrack_qos",
})
DOMAIN_STATES = frozenset({"designed", "blocked", "absent"})
# Bloqueio tem que ser nomeado, nao generico nem inventado livre.
BLOCKERS = frozenset({
    "sem-evidencia-hw", "netd-nao-portado", "bpf-nao-carregado",
    "sem-validacao-offline", "depende-de-ccmni", "depende-de-wlan",
    "kernel-sem-config", "aguardando-decisao",
})

# Operacao de auditoria -> (dominio, alvos abstratos permitidos).
# Alvo e nome de desenho, nunca endereco/regra real: IP, prefixo, UID,
# hostname e texto de regra sao proibidos (ver FORBIDDEN_KEYS e o scan
# de strings do checker).
OP_TARGETS = {
    "audit_routing_table": ("routing_policy", frozenset({
        "table:local", "table:main", "table:default", "table:tether"})),
    "audit_policy_rule": ("routing_policy", frozenset({
        "rule:local", "rule:main", "rule:vpn", "rule:tether",
        "rule:per-uid-abstract"})),
    "audit_nft_chain": ("firewall_nft", frozenset({
        "chain:inet-input", "chain:inet-output", "chain:inet-forward",
        "chain:ip-nat-postrouting", "chain:ip6-filter-forward"})),
    "audit_bpf_program": ("bpf_netd", frozenset({
        "bpf:xt-bpf-match", "bpf:cgroup-skb", "bpf:netd-ingress",
        "bpf:netd-egress"})),
    "audit_dns_config": ("dns_resolver", frozenset({
        "dns:private-dns", "dns:resolver-cache", "dns:clat-dns64"})),
    "audit_vpn_tun": ("vpn_tun", frozenset({
        "tun:vpn-abstract", "tun:clat"})),
    "audit_tether_offload": ("tethering_offload", frozenset({
        "offload:usb", "offload:wifi-ap", "offload:bluetooth-pan"})),
    "audit_ipv6_ra": ("ipv6_clat", frozenset({
        "ipv6:ra", "ipv6:slaac", "ipv6:dhcpv6-pd", "ipv6:clat"})),
    "audit_conntrack": ("conntrack_qos", frozenset({
        "conntrack:table", "conntrack:nat"})),
    "audit_qos_class": ("conntrack_qos", frozenset({
        "qos:egress", "qos:ingress", "qos:wmm"})),
}
ALLOWED_OPS = frozenset(OP_TARGETS)

# Explicitamente proibidas (documentacao; qualquer op fora de
# ALLOWED_OPS ja falha, esta lista so melhora a mensagem).
FORBIDDEN_OPS = frozenset({
    "ip_rule_add", "ip_rule_del", "ip_route_add", "ip_route_del",
    "nft_add_rule", "nft_flush", "iptables_apply", "bpf_load",
    "bpf_attach", "bpf_pin", "tc_qdisc_add", "tc_filter_add",
    "set_dns", "private_dns_set", "vpn_start", "tun_create",
    "tether_enable", "offload_enable", "sysctl_write",
    "conntrack_flush", "nat_enable", "clat_start", "ra_send",
    "netd_restart", "write", "ioctl", "shell",
})
ALLOWED_MODES = frozenset({"ro", "readonly"})
CHAIN_POLICIES = frozenset({"accept", "drop"})

# Campos numericos opcionais e onde podem aparecer. Fora do lugar,
# numero vira chute de desenho: FAIL.
NUMERIC_OPS = {
    "priority": frozenset({"audit_policy_rule"}),
    "fwmark": frozenset({"audit_policy_rule", "audit_vpn_tun"}),
    "mask": frozenset({"audit_policy_rule", "audit_vpn_tun"}),
    "mtu": frozenset({"audit_vpn_tun", "audit_tether_offload"}),
    "count": frozenset({"audit_nft_chain", "audit_bpf_program",
                        "audit_conntrack", "audit_qos_class"}),
}
PRIORITY_MIN, PRIORITY_MAX = 100, 32000   # fora de local(0)/main(32766)
MTU_MIN, MTU_MAX = 1280, 1500             # tun/tether: sem jumbo inventado
COUNT_MAX = 100000

# Gates sequenciais do desenho. G4 e validacao em hardware: numa lane
# offline ele NUNCA passa — passar G4 aqui seria inventar prova.
GATES = ("G0", "G1", "G2", "G3", "G4")
GATE_HW = "G4"
GATE_STATES = frozenset({"pass", "blocked", "pending"})

# Identidade/conteudo/regra real nunca entra no manifesto, em qualquer
# profundidade: agregado e nome abstrato sim, endereco/UID/host nao.
FORBIDDEN_KEYS = frozenset({
    "ip_address", "ipv4", "ipv6_address", "prefix", "cidr", "gateway",
    "dns_server", "hostname", "ssid", "bssid", "psk", "mac", "mac_address",
    "uid", "app_uid", "package", "imsi", "imei", "msisdn", "apn",
    "username", "password", "token", "payload", "pcap", "packet",
    "rule_text", "command", "shell", "nexthop", "src", "dst", "dport",
    "sport", "mark_value_real",
})

TOP_KEYS = frozenset({
    "schema", "kernel", "device", "soc", "flashable",
    "authorizes_flash", "authorizes_write", "authorizes_network_change",
    "executes_hardware", "synthetic", "verdict", "hw_percent",
    "design_percent", "domains", "operations", "gates",
})
DOMAIN_KEYS = frozenset({"domain", "state", "blocker"})
OP_KEYS = frozenset({"op", "target", "mode", "priority", "fwmark",
                     "mask", "mtu", "count", "chain_policy"})
GATE_KEYS = frozenset({"gate", "state", "evidence"})
EVIDENCE_KEYS = frozenset({"path", "sha256", "rc"})
VERDICT = "NAO-FLASHABLE"
