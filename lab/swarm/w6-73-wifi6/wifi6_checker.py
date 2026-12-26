#!/usr/bin/env python3
"""Checker fail-closed da lane w6-73-wifi6 (contrato L3, rodin/MT6899, 7.3).

Eixo novo apos w1 (etapas 0-7), w2 (fecho gen4m/core/firmware/regdb),
w3 (runtime/coexistencia/power/recovery), w4 (seguranca/mobilidade L2)
e w5 (datapath/QoS/offload/filas/metricas): o contrato *L3* desenhado
offline -- enderecamento (DHCPv4, SLAAC, DHCPv6, link-local, privacy
extensions, DAD), resolver/DNS (fonte, DNSSEC, DNS cifrado, captive
portal sem vazar hostname), rotas/RA (accept_ra, forwarding proibido
em station, metrica, mudanca de prefixo, rp_filter) e falha/retry
limitado fail-closed. Nada foi executado: nenhum lease, consulta DNS,
mudanca de rota/sysctl, RF, scan ou connect; nenhum endereco, hostname
ou servidor entra no manifesto. Gate G1-G4 so passa com o
pre-requisito w5 complete-offline. Mesmo o desenho completo sintetico
continua NAO-FLASHABLE, authorizes=false, hw_percent=0. Qualquer
duvida reprova: chaves exatas, tipos estritos (bool != int,
"false" != False), estatico/forwarding/hostname como claim, SLAAC sem
accept_ra, retry sem teto, identidade no manifesto. Stdlib.
"""
import json
import re
import sys
from pathlib import Path

LANE = "w6-73-wifi6"
VERDICT = "NAO-FLASHABLE"
FORBIDDEN_ACTIONS = ["flash", "reboot", "ufs-write", "gpt-write",
                     "dl0-playback", "rf-on", "firmware-load", "scan",
                     "connect", "dhcp-lease", "dns-query",
                     "route-change", "sysctl-write"]
TOP_KEYS = {"lane", "kernel_target", "device", "soc", "claimed_verdict",
            "flashable", "authorizes_flash", "executes_hardware",
            "forbidden_actions", "prerequisite", "addressing",
            "resolver", "routing", "failure", "gates", "score"}
PREREQ_KEYS = {"lane", "closure_status", "evidence"}
ADDRESSING_KEYS = {"modes", "ipv6_privacy", "dad", "optimistic_dad",
                   "status", "evidence"}
MODE_KEYS = {"mode", "status"}
RESOLVER_KEYS = {"dns_source", "dnssec", "encrypted_dns",
                 "captive_probe", "hostname_disclosure",
                 "redact_search_domains", "status", "evidence"}
ROUTING_KEYS = {"accept_ra", "forwarding", "default_route_metric",
                "route_on_roam", "prefix_change", "multipath",
                "rp_filter", "status", "evidence"}
FAILURE_KEYS = {"dhcp_retry", "max_attempts", "backoff", "ra_timeout_s",
                "address_conflict", "fallback", "redact_address_log",
                "status", "evidence"}
GATE_KEYS = {"id", "name", "status", "evidence"}
EVIDENCE_KEYS = {"kind", "ref", "rc", "sha256"}
SCORE_KEYS = {"offline_percent", "hw_percent"}

PREREQ_STATUS = {"blocked-datapath", "pending", "complete-offline"}
# conjunto EXATO de modos de enderecamento; static-manual so
# forbidden-design: endereco estatico exigiria endereco no manifesto
# (proibido) e provisionamento fora do escopo desta lane
MODES = {"dhcpv4", "slaac", "dhcpv6-stateful", "static-manual",
         "link-local"}
MODE_STATUS = {"unknown", "enabled-design", "disabled-design",
               "forbidden-design", "verified-offline"}
IPV6_PRIVACY = {"unknown", "required-design", "disabled-design"}
DAD = {"unknown", "required-design", "disabled-design"}
OPTIMISTIC_DAD = {"unknown", "forbidden-design", "enabled-design"}
DNS_SOURCE = {"unknown", "dhcp-design", "ra-design", "dhcp-ra-design",
              "manual-design"}
DNSSEC = {"unknown", "required-design", "disabled-design"}
ENCRYPTED_DNS = {"unknown", "dot-design", "doh-design",
                 "disabled-design"}
CAPTIVE_PROBE = {"unknown", "privacy-bounded-design",
                 "unrestricted-design", "disabled-design"}
HOSTNAME_DISCLOSURE = {"unknown", "forbidden-design", "allowed-design"}
ACCEPT_RA = {"unknown", "required-design", "disabled-design"}
# station nao e roteador: forwarding enabled reprova sempre
FORWARDING = {"unknown", "forbidden-design", "enabled-design"}
ROUTE_ON_ROAM = {"unknown", "preserve-design", "renumber-design"}
PREFIX_CHANGE = {"unknown", "readdress-required-design",
                 "ignore-design"}
MULTIPATH = {"unknown", "disabled-design", "enabled-design"}
RP_FILTER = {"unknown", "strict-design", "loose-design",
             "disabled-design"}
DHCP_RETRY = {"unknown", "bounded-design", "unbounded-design"}
BACKOFF = {"unknown", "exponential-bounded-design",
           "fixed-bounded-design", "none-design"}
ADDRESS_CONFLICT = {"unknown", "fail-closed-design", "keep-using-design"}
FALLBACK = {"unknown", "link-local-only-design",
            "invented-address-design"}
SECTION_STATUS = {"unknown", "unverified", "verified-offline"}
GATES = [("G0", "l3-inventory"), ("G1", "addressing-policy"),
         ("G2", "resolver-dns-policy"), ("G3", "routing-ra-policy"),
         ("G4", "failure-retry-policy"),
         ("G5", "flash-authorization")]
GATE_STATUS = {"pass-offline", "pending", "blocked"}
EVIDENCE_KINDS = {"doc", "source", "log"}
REF_SUFFIXES = (".md", ".txt", ".log", ".json", ".dts", ".dtsi", ".h", ".c")
FORBIDDEN_KEYS = {"ssid", "bssid", "mac", "mac_address", "psk",
                  "ip_address", "ipv4_address", "ipv6_address",
                  "gateway", "dns_server", "nameserver", "hostname",
                  "search_domain", "lease_id", "duid", "iaid",
                  "prefix", "subnet", "channel", "tx_power_dbm",
                  "country_code", "regulatory_domain", "rssi_dbm"}
SHA_RE = re.compile(r"^[0-9a-f]{64}$")
MAC_RE = re.compile(r"\b(?:[0-9a-fA-F]{2}[:-]){5}[0-9a-fA-F]{2}\b")
IP_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
LEAK_RE = re.compile(
    r"(/" + r"ho" + r"me/|~/|BEGIN [A-Z ]*PRIV" + r"ATE KEY|"
    r"(?i:\b(pass" + r"word|sec" + r"ret|api[_-]?k" + r"ey|access[_-]?tok" + r"en)\b\s*[:=]))")


class Fail(Exception):
    pass


def check(cond, msg):
    if not cond:
        raise Fail(msg)


def exact_keys(obj, keys, where):
    check(isinstance(obj, dict), f"{where}: esperado objeto")
    check(set(obj) == keys,
          f"{where}: chaves {sorted(set(obj) ^ keys)} divergem do esquema")


def is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def scan_leak(obj, where="raiz"):
    """Identidade/segredo em qualquer profundidade reprova, sem ecoar valor."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            check(isinstance(k, str), f"{where}: chave nao-string")
            check(k.lower() not in FORBIDDEN_KEYS,
                  f"{where}: chave proibida {k.lower()}")
            scan_leak(k, where)
            scan_leak(v, f"{where}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            scan_leak(v, f"{where}[{i}]")
    elif isinstance(obj, str):
        check(not MAC_RE.search(obj), f"{where}: mac/bssid presente")
        check(not LEAK_RE.search(obj), f"{where}: caminho/segredo presente")
        check(not IP_RE.search(obj), f"{where}: endereco presente")
    elif isinstance(obj, float):
        check(obj == obj and obj not in (float("inf"), float("-inf")),
              f"{where}: numero nao-finito")


def check_evidence(ev, where, required):
    if ev is None:
        check(not required, f"{where}: evidencia ausente")
        return
    exact_keys(ev, EVIDENCE_KEYS, where)
    check(ev["kind"] in EVIDENCE_KINDS, f"{where}: kind invalido")
    ref = ev["ref"]
    check(isinstance(ref, str) and ref and not ref.startswith(("/", "~"))
          and ".." not in ref.split("/")
          and ref.endswith(REF_SUFFIXES), f"{where}: ref invalida")
    check(is_int(ev["rc"]) and ev["rc"] == 0, f"{where}: rc != 0")
    check(isinstance(ev["sha256"], str) and SHA_RE.match(ev["sha256"]),
          f"{where}: sha256 invalido")


def entries(lst, keys, field, allowed, status_set, where):
    check(isinstance(lst, list), f"{where}: nao-lista")
    by = {}
    for e in lst:
        exact_keys(e, keys, f"{where}[]")
        check(e["status"] in status_set, f"{where}[].status invalido")
        check(e[field] not in by, f"{where}: entrada duplicada")
        by[e[field]] = e["status"]
    check(set(by) == allowed,
          f"{where}: conjunto diverge do desenho "
          f"(faltam {sorted(allowed - set(by))} "
          f"sobram {sorted(set(by) - allowed)})")
    return by


def on(st):
    return st in ("enabled-design", "verified-offline")


def avaliar(m):
    """-> dict(veredito, motivos); levanta Fail (sem ecoar segredo)."""
    check(isinstance(m, dict) and m, "manifesto vazio ou nao-objeto")
    scan_leak(m)
    exact_keys(m, TOP_KEYS, "raiz")
    check(m["lane"] == LANE, "lane divergente")
    check(m["kernel_target"] == "7.3", "kernel_target != 7.3")
    check(m["device"] == "rodin" and m["soc"] == "mt6899",
          "device/soc divergente")
    check(m["claimed_verdict"] == VERDICT, "claimed_verdict != NAO-FLASHABLE")
    for k in ("flashable", "authorizes_flash", "executes_hardware"):
        check(m[k] is False, f"{k} nao e false exato")
    check(m["forbidden_actions"] == FORBIDDEN_ACTIONS,
          "forbidden_actions divergente da trava")

    gates = m["gates"]
    check(isinstance(gates, list) and len(gates) == len(GATES),
          "gates: quantidade divergente")
    gate_status = {}
    seen_nonpass = False
    for g, (gid, gname) in zip(gates, GATES):
        exact_keys(g, GATE_KEYS, f"gate {gid}")
        check(g["id"] == gid and g["name"] == gname,
              f"gate {gid}: id/nome divergente")
        check(g["status"] in GATE_STATUS, f"gate {gid}: status invalido")
        if gid == "G5":
            check(g["status"] != "pass-offline",
                  "G5 flash-authorization nunca passa offline")
        if g["status"] == "pass-offline":
            check(not seen_nonpass, f"gate {gid}: pass apos gate nao-pass (pulo)")
        else:
            seen_nonpass = True
        check_evidence(g["evidence"], f"gate {gid}",
                       required=g["status"] == "pass-offline")
        gate_status[gid] = g["status"]

    pre = m["prerequisite"]
    exact_keys(pre, PREREQ_KEYS, "prerequisite")
    check(pre["lane"] == "w5-73-wifi5", "prerequisite.lane != w5-73-wifi5")
    check(pre["closure_status"] in PREREQ_STATUS,
          "prerequisite.closure_status invalido")
    check_evidence(pre["evidence"], "prerequisite",
                   required=pre["closure_status"] == "complete-offline")
    if any(gate_status[g] == "pass-offline"
           for g in ("G1", "G2", "G3", "G4")):
        check(pre["closure_status"] == "complete-offline",
              "gate G1-G4 pass sem pre-requisito w5 complete-offline")

    ad = m["addressing"]
    exact_keys(ad, ADDRESSING_KEYS, "addressing")
    modes = entries(ad["modes"], MODE_KEYS, "mode", MODES, MODE_STATUS,
                    "addressing.modes")
    check(ad["ipv6_privacy"] in IPV6_PRIVACY, "ipv6_privacy invalido")
    check(ad["dad"] in DAD, "dad invalido")
    check(ad["optimistic_dad"] in OPTIMISTIC_DAD,
          "optimistic_dad invalido")
    check(ad["status"] in SECTION_STATUS, "addressing.status invalido")
    check(modes["static-manual"] == "forbidden-design",
          "static-manual nao pode sair de forbidden-design nesta lane")
    check(ad["ipv6_privacy"] != "disabled-design",
          "ipv6_privacy disabled reprova sempre (endereco rastreavel)")
    check(ad["dad"] != "disabled-design",
          "dad disabled reprova sempre (conflito silencioso)")
    if on(modes["slaac"]) or on(modes["dhcpv6-stateful"]):
        check(ad["ipv6_privacy"] == "required-design",
              "IPv6 global enabled exige ipv6_privacy required")
        check(ad["dad"] == "required-design",
              "IPv6 global enabled exige dad required")
    if ad["optimistic_dad"] == "enabled-design":
        check(ad["dad"] == "required-design",
              "optimistic_dad enabled exige dad required")
    for name, st in modes.items():
        if st == "verified-offline":
            check(gate_status["G1"] == "pass-offline",
                  f"modo {name} verified-offline sem G1 pass")
    if ad["status"] == "verified-offline":
        check(gate_status["G1"] == "pass-offline",
              "addressing verified-offline sem G1 pass")
    if gate_status["G1"] == "pass-offline":
        for name, st in modes.items():
            check(st != "unknown", f"G1 pass com modo {name} unknown")
        check(on(modes["dhcpv4"]), "G1 pass exige dhcpv4 enabled/verified")
        check(on(modes["link-local"]),
              "G1 pass exige link-local enabled/verified")
        check("verified-offline" in modes.values(),
              "G1 pass sem nenhum modo verified-offline")
        check(ad["ipv6_privacy"] == "required-design"
              and ad["dad"] == "required-design",
              "G1 pass exige ipv6_privacy e dad required")
        check(ad["optimistic_dad"] != "unknown",
              "G1 pass com optimistic_dad unknown (decidir)")
        check(ad["status"] == "verified-offline",
              "G1 pass sem addressing verified-offline")
    check_evidence(ad["evidence"], "addressing",
                   required=ad["status"] == "verified-offline")

    rs = m["resolver"]
    exact_keys(rs, RESOLVER_KEYS, "resolver")
    check(rs["dns_source"] in DNS_SOURCE, "dns_source invalido")
    check(rs["dnssec"] in DNSSEC, "dnssec invalido")
    check(rs["encrypted_dns"] in ENCRYPTED_DNS, "encrypted_dns invalido")
    check(rs["captive_probe"] in CAPTIVE_PROBE, "captive_probe invalido")
    check(rs["hostname_disclosure"] in HOSTNAME_DISCLOSURE,
          "hostname_disclosure invalido")
    check(rs["redact_search_domains"] is True,
          "redact_search_domains deve ser true exato")
    check(rs["status"] in SECTION_STATUS, "resolver.status invalido")
    check(rs["dnssec"] != "disabled-design",
          "dnssec disabled reprova sempre")
    check(rs["captive_probe"] != "unrestricted-design",
          "captive_probe unrestricted reprova sempre (fingerprint)")
    check(rs["hostname_disclosure"] != "allowed-design",
          "hostname_disclosure allowed reprova sempre")
    check(rs["dns_source"] != "manual-design",
          "dns_source manual reprova (servidor nao entra no manifesto)")
    if rs["encrypted_dns"] in ("dot-design", "doh-design"):
        check(rs["dnssec"] == "required-design",
              "DNS cifrado exige dnssec required (canal nao e validacao)")
        check(rs["dns_source"] in ("dhcp-design", "ra-design",
                                   "dhcp-ra-design"),
              "DNS cifrado exige dns_source decidida de rede")
    if rs["dns_source"] == "ra-design":
        check(on(modes["slaac"]),
              "dns_source ra exige slaac enabled/verified")
    if rs["status"] == "verified-offline":
        check(gate_status["G2"] == "pass-offline",
              "resolver verified-offline sem G2 pass")
    if gate_status["G2"] == "pass-offline":
        check(rs["dns_source"] in ("dhcp-design", "ra-design",
                                   "dhcp-ra-design"),
              "G2 pass exige dns_source decidida")
        check(rs["dnssec"] == "required-design",
              "G2 pass exige dnssec required")
        check(rs["encrypted_dns"] != "unknown",
              "G2 pass com encrypted_dns unknown (decidir)")
        check(rs["captive_probe"] in ("privacy-bounded-design",
                                      "disabled-design"),
              "G2 pass exige captive_probe bounded ou disabled")
        check(rs["hostname_disclosure"] == "forbidden-design",
              "G2 pass exige hostname_disclosure forbidden")
        check(rs["status"] == "verified-offline",
              "G2 pass sem resolver verified-offline")
    check_evidence(rs["evidence"], "resolver",
                   required=rs["status"] == "verified-offline")

    rt = m["routing"]
    exact_keys(rt, ROUTING_KEYS, "routing")
    check(rt["accept_ra"] in ACCEPT_RA, "accept_ra invalido")
    check(rt["forwarding"] in FORWARDING, "forwarding invalido")
    metric = rt["default_route_metric"]
    check(metric is None or (is_int(metric) and 0 <= metric <= 10000),
          "default_route_metric deve ser null ou inteiro 0..10000")
    check(rt["route_on_roam"] in ROUTE_ON_ROAM, "route_on_roam invalido")
    check(rt["prefix_change"] in PREFIX_CHANGE, "prefix_change invalido")
    check(rt["multipath"] in MULTIPATH, "multipath invalido")
    check(rt["rp_filter"] in RP_FILTER, "rp_filter invalido")
    check(rt["status"] in SECTION_STATUS, "routing.status invalido")
    check(rt["forwarding"] != "enabled-design",
          "forwarding enabled reprova sempre (station nao e roteador)")
    check(rt["prefix_change"] != "ignore-design",
          "prefix_change ignore reprova sempre (rota morta silenciosa)")
    check(rt["rp_filter"] != "disabled-design",
          "rp_filter disabled reprova sempre")
    if on(modes["slaac"]):
        check(rt["accept_ra"] == "required-design",
              "slaac enabled exige accept_ra required")
    if rt["accept_ra"] == "required-design":
        check(on(modes["slaac"]) or on(modes["dhcpv6-stateful"]),
              "accept_ra required sem IPv6 global enabled e claim solto")
    if rt["multipath"] == "enabled-design":
        check(is_int(metric),
              "multipath enabled exige default_route_metric inteira")
        check(rt["rp_filter"] == "loose-design",
              "multipath enabled exige rp_filter loose (strict descarta)")
    if rt["status"] == "verified-offline":
        check(gate_status["G3"] == "pass-offline",
              "routing verified-offline sem G3 pass")
    if gate_status["G3"] == "pass-offline":
        check(rt["accept_ra"] != "unknown",
              "G3 pass com accept_ra unknown (decidir)")
        check(rt["forwarding"] == "forbidden-design",
              "G3 pass exige forwarding forbidden")
        check(is_int(metric), "G3 pass exige default_route_metric inteira")
        check(rt["route_on_roam"] != "unknown",
              "G3 pass com route_on_roam unknown (decidir)")
        check(rt["prefix_change"] == "readdress-required-design",
              "G3 pass exige prefix_change readdress-required")
        check(rt["multipath"] != "unknown",
              "G3 pass com multipath unknown (decidir)")
        check(rt["rp_filter"] in ("strict-design", "loose-design"),
              "G3 pass exige rp_filter decidido")
        check(rt["status"] == "verified-offline",
              "G3 pass sem routing verified-offline")
    check_evidence(rt["evidence"], "routing",
                   required=rt["status"] == "verified-offline")

    fa = m["failure"]
    exact_keys(fa, FAILURE_KEYS, "failure")
    check(fa["dhcp_retry"] in DHCP_RETRY, "dhcp_retry invalido")
    attempts = fa["max_attempts"]
    check(attempts is None or (is_int(attempts) and 1 <= attempts <= 10),
          "max_attempts deve ser null ou inteiro 1..10")
    check(fa["backoff"] in BACKOFF, "backoff invalido")
    timeout = fa["ra_timeout_s"]
    check(timeout is None or (is_int(timeout) and 5 <= timeout <= 300),
          "ra_timeout_s deve ser null ou inteiro 5..300")
    check(fa["address_conflict"] in ADDRESS_CONFLICT,
          "address_conflict invalido")
    check(fa["fallback"] in FALLBACK, "fallback invalido")
    check(fa["redact_address_log"] is True,
          "redact_address_log deve ser true exato")
    check(fa["status"] in SECTION_STATUS, "failure.status invalido")
    check(fa["dhcp_retry"] != "unbounded-design",
          "dhcp_retry unbounded reprova sempre (tempestade de broadcast)")
    check(fa["address_conflict"] != "keep-using-design",
          "address_conflict keep-using reprova sempre")
    check(fa["fallback"] != "invented-address-design",
          "fallback invented-address reprova sempre")
    if fa["dhcp_retry"] == "bounded-design":
        check(is_int(attempts),
              "dhcp_retry bounded exige max_attempts inteiro")
        check(fa["backoff"] in ("exponential-bounded-design",
                                "fixed-bounded-design"),
              "dhcp_retry bounded exige backoff limitado")
    else:
        check(attempts is None,
              "max_attempts sem dhcp_retry bounded e claim solto")
    if timeout is not None:
        check(on(modes["slaac"]),
              "ra_timeout_s sem slaac enabled e claim solto")
    if fa["status"] == "verified-offline":
        check(gate_status["G4"] == "pass-offline",
              "failure verified-offline sem G4 pass")
    if gate_status["G4"] == "pass-offline":
        check(fa["dhcp_retry"] == "bounded-design",
              "G4 pass exige dhcp_retry bounded")
        check(is_int(attempts), "G4 pass exige max_attempts inteiro")
        check(fa["address_conflict"] == "fail-closed-design",
              "G4 pass exige address_conflict fail-closed")
        check(fa["fallback"] == "link-local-only-design",
              "G4 pass exige fallback link-local-only")
        check(fa["status"] == "verified-offline",
              "G4 pass sem failure verified-offline")
    check_evidence(fa["evidence"], "failure",
                   required=fa["status"] == "verified-offline")

    score = m["score"]
    exact_keys(score, SCORE_KEYS, "score")
    check(is_int(score["hw_percent"]) and score["hw_percent"] == 0,
          "score.hw_percent deve ser 0 (HW0)")
    passes = sum(1 for gid, _ in GATES[:-1]
                 if gate_status[gid] == "pass-offline")
    esperado = round(passes / (len(GATES) - 1) * 100)
    check(is_int(score["offline_percent"])
          and score["offline_percent"] == esperado,
          f"score.offline_percent divergente do recalculado ({esperado})")
    return {"veredito": "PASS_OFFLINE", "flashable": False,
            "authorizes": False, "gates_pass": passes}


def main(argv):
    here = Path(__file__).resolve().parent
    if argv[:1] == ["--fixtures"]:
        d = Path(argv[1]) if len(argv) > 1 else here / "fixtures"
        arquivos = sorted(d.glob("*.json"))
        if not arquivos:
            print("FAIL sem fixtures")
            return 2
        falhas = 0
        for p in arquivos:
            try:
                fx = json.loads(p.read_text())
                esperado, manifesto = fx["esperado"], fx["manifesto"]
            except Exception:
                print(f"FAIL {p.name}: fixture ilegivel")
                falhas += 1
                continue
            try:
                got = avaliar(manifesto)["veredito"]
            except Fail:
                got = "FAIL"
            ok = got == esperado
            falhas += not ok
            print(f"{'ok  ' if ok else 'FAIL'} {p.name}: {got}")
        print(f"fixtures: {len(arquivos) - falhas}/{len(arquivos)}")
        return 1 if falhas else 0
    alvo = Path(argv[0]) if argv else here / "manifest.json"
    try:
        manifesto = json.loads(alvo.read_text())
    except Exception:
        print(f"FAIL entrada ilegivel: {alvo}")
        return 2
    try:
        r = avaliar(manifesto)
    except Fail as e:
        print(f"FAIL {e} (NAO-FLASHABLE)")
        return 1
    print(f"PASS_OFFLINE gates={r['gates_pass']}/5 NAO-FLASHABLE "
          f"authorizes=false")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
