#!/usr/bin/env python3
"""Gera manifest.json (honesto) + fixtures da lane w6-73-wifi6.

2 PASS (desenho honesto, so G0; desenho completo sintetico, G0-G4 com
pre-requisito w5 complete-offline) e negativos um por regra do
wifi6_checker. Numeros do sintetico sao desenho, nao medicao/lease do
rodin; nenhum endereco/hostname/servidor em fixture alguma.
"""
import copy
import json
from pathlib import Path

SHA = "a" * 64
EV = {"kind": "doc", "ref": "docs/swarm/w6-73-wifi6.md", "rc": 0,
      "sha256": SHA}
GATE_NAMES = [("G0", "l3-inventory"), ("G1", "addressing-policy"),
              ("G2", "resolver-dns-policy"), ("G3", "routing-ra-policy"),
              ("G4", "failure-retry-policy"),
              ("G5", "flash-authorization")]


def gates(statuses):
    return [{"id": gid, "name": name, "status": st,
             "evidence": copy.deepcopy(EV) if st == "pass-offline"
             else None}
            for (gid, name), st in zip(GATE_NAMES, statuses)]


def honest():
    return {
        "lane": "w6-73-wifi6", "kernel_target": "7.3",
        "device": "rodin", "soc": "mt6899",
        "claimed_verdict": "NAO-FLASHABLE", "flashable": False,
        "authorizes_flash": False, "executes_hardware": False,
        "forbidden_actions": ["flash", "reboot", "ufs-write",
                              "gpt-write", "dl0-playback", "rf-on",
                              "firmware-load", "scan", "connect",
                              "dhcp-lease", "dns-query",
                              "route-change", "sysctl-write"],
        "prerequisite": {"lane": "w5-73-wifi5",
                         "closure_status": "blocked-datapath",
                         "evidence": None},
        "addressing": {
            "modes": [{"mode": m, "status": s} for m, s in [
                ("dhcpv4", "unknown"), ("slaac", "unknown"),
                ("dhcpv6-stateful", "unknown"),
                ("static-manual", "forbidden-design"),
                ("link-local", "unknown")]],
            "ipv6_privacy": "unknown", "dad": "unknown",
            "optimistic_dad": "unknown", "status": "unknown",
            "evidence": None},
        "resolver": {
            "dns_source": "unknown", "dnssec": "unknown",
            "encrypted_dns": "unknown", "captive_probe": "unknown",
            "hostname_disclosure": "unknown",
            "redact_search_domains": True, "status": "unknown",
            "evidence": None},
        "routing": {
            "accept_ra": "unknown", "forwarding": "unknown",
            "default_route_metric": None, "route_on_roam": "unknown",
            "prefix_change": "unknown", "multipath": "unknown",
            "rp_filter": "unknown", "status": "unknown",
            "evidence": None},
        "failure": {
            "dhcp_retry": "unknown", "max_attempts": None,
            "backoff": "unknown", "ra_timeout_s": None,
            "address_conflict": "unknown", "fallback": "unknown",
            "redact_address_log": True, "status": "unknown",
            "evidence": None},
        "gates": gates(["pass-offline", "pending", "blocked",
                        "pending", "pending", "blocked"]),
        "score": {"offline_percent": 20, "hw_percent": 0},
    }


def complete():
    m = honest()
    m["prerequisite"] = {"lane": "w5-73-wifi5",
                         "closure_status": "complete-offline",
                         "evidence": copy.deepcopy(EV)}
    m["addressing"] = {
        "modes": [{"mode": mo, "status": s} for mo, s in [
            ("dhcpv4", "verified-offline"),
            ("slaac", "enabled-design"),
            ("dhcpv6-stateful", "disabled-design"),
            ("static-manual", "forbidden-design"),
            ("link-local", "verified-offline")]],
        "ipv6_privacy": "required-design", "dad": "required-design",
        "optimistic_dad": "forbidden-design",
        "status": "verified-offline", "evidence": copy.deepcopy(EV)}
    m["resolver"] = {
        "dns_source": "dhcp-ra-design", "dnssec": "required-design",
        "encrypted_dns": "dot-design",
        "captive_probe": "privacy-bounded-design",
        "hostname_disclosure": "forbidden-design",
        "redact_search_domains": True, "status": "verified-offline",
        "evidence": copy.deepcopy(EV)}
    m["routing"] = {
        "accept_ra": "required-design",
        "forwarding": "forbidden-design", "default_route_metric": 600,
        "route_on_roam": "preserve-design",
        "prefix_change": "readdress-required-design",
        "multipath": "disabled-design", "rp_filter": "strict-design",
        "status": "verified-offline", "evidence": copy.deepcopy(EV)}
    m["failure"] = {
        "dhcp_retry": "bounded-design", "max_attempts": 5,
        "backoff": "exponential-bounded-design", "ra_timeout_s": 30,
        "address_conflict": "fail-closed-design",
        "fallback": "link-local-only-design",
        "redact_address_log": True, "status": "verified-offline",
        "evidence": copy.deepcopy(EV)}
    m["gates"] = gates(["pass-offline"] * 5 + ["blocked"])
    m["score"] = {"offline_percent": 100, "hw_percent": 0}
    return m


def mode(m, name):
    return next(e for e in m["addressing"]["modes"]
                if e["mode"] == name)


def fixtures():
    fx = {}

    def add(name, base, fn, esperado="FAIL"):
        m = copy.deepcopy(base)
        fn(m)
        fx[name] = {"esperado": esperado, "manifesto": m}

    h, c = honest(), complete()
    fx["pass-desenho-honesto"] = {"esperado": "PASS_OFFLINE",
                                  "manifesto": h}
    fx["pass-desenho-completo-sintetico"] = {
        "esperado": "PASS_OFFLINE", "manifesto": c}

    add("fail-flashable-true", h, lambda m: m.update(flashable=True))
    add("fail-flashable-string-false", h,
        lambda m: m.update(flashable="false"))
    add("fail-authorizes-true", h,
        lambda m: m.update(authorizes_flash=True))
    add("fail-executes-hardware", h,
        lambda m: m.update(executes_hardware=0))
    add("fail-verdict-flashable", h,
        lambda m: m.update(claimed_verdict="FLASHABLE"))
    add("fail-kernel-66", h, lambda m: m.update(kernel_target="6.6"))
    add("fail-sem-trava-dhcp-lease", h,
        lambda m: m["forbidden_actions"].remove("dhcp-lease"))
    add("fail-campo-desconhecido", h, lambda m: m.update(extra=1))
    add("fail-g5-pass", c, lambda m: m["gates"][5].update(
        status="pass-offline", evidence=copy.deepcopy(EV)))
    add("fail-gate-pulado", h, lambda m: (
        m["gates"][2].update(status="pass-offline",
                             evidence=copy.deepcopy(EV)),
        m["score"].update(offline_percent=40)))
    add("fail-gate-pass-sem-evidencia", h,
        lambda m: m["gates"][0].update(evidence=None))
    add("fail-evidencia-rc-nao-zero", h,
        lambda m: m["gates"][0]["evidence"].update(rc=1))
    add("fail-evidencia-sha-curto", h,
        lambda m: m["gates"][0]["evidence"].update(sha256="abc"))
    add("fail-evidencia-path-absoluto", h,
        lambda m: m["gates"][0]["evidence"].update(ref="/etc/passwd.md"))
    add("fail-prereq-complete-sem-evidencia", h,
        lambda m: m["prerequisite"].update(
            closure_status="complete-offline"))
    add("fail-g1-pass-sem-fecho-w5", c,
        lambda m: m["prerequisite"].update(
            closure_status="blocked-datapath", evidence=None))
    add("fail-modo-ausente", h,
        lambda m: m["addressing"]["modes"].pop())
    add("fail-modo-inventado", h, lambda m: m["addressing"]["modes"]
        .append({"mode": "pppoe", "status": "unknown"}))
    add("fail-modo-duplicado", h, lambda m: m["addressing"]["modes"]
        .append({"mode": "dhcpv4", "status": "unknown"}))
    add("fail-estatico-enabled", h,
        lambda m: mode(m, "static-manual").update(
            status="enabled-design"))
    add("fail-estatico-unknown", h,
        lambda m: mode(m, "static-manual").update(status="unknown"))
    add("fail-privacy-desligada", h,
        lambda m: m["addressing"].update(
            ipv6_privacy="disabled-design"))
    add("fail-dad-desligado", h,
        lambda m: m["addressing"].update(dad="disabled-design"))
    add("fail-slaac-sem-privacy", h, lambda m: (
        mode(m, "slaac").update(status="enabled-design"),
        m["addressing"].update(dad="required-design"),
        m["routing"].update(accept_ra="required-design")))
    add("fail-slaac-sem-accept-ra", h, lambda m: (
        mode(m, "slaac").update(status="enabled-design"),
        m["addressing"].update(ipv6_privacy="required-design",
                               dad="required-design")))
    add("fail-optimistic-dad-sem-dad", h,
        lambda m: m["addressing"].update(
            optimistic_dad="enabled-design"))
    add("fail-modo-verified-sem-g1", h,
        lambda m: mode(m, "dhcpv4").update(status="verified-offline"))
    add("fail-g1-pass-modo-unknown", c,
        lambda m: mode(m, "dhcpv6-stateful").update(status="unknown"))
    add("fail-g1-pass-sem-dhcpv4", c,
        lambda m: mode(m, "dhcpv4").update(status="disabled-design"))
    add("fail-dnssec-desligado", h,
        lambda m: m["resolver"].update(dnssec="disabled-design"))
    add("fail-captive-irrestrito", h,
        lambda m: m["resolver"].update(
            captive_probe="unrestricted-design"))
    add("fail-hostname-allowed", h,
        lambda m: m["resolver"].update(
            hostname_disclosure="allowed-design"))
    add("fail-dns-manual", h,
        lambda m: m["resolver"].update(dns_source="manual-design"))
    add("fail-dot-sem-dnssec", h, lambda m: m["resolver"].update(
        encrypted_dns="dot-design", dns_source="dhcp-design"))
    add("fail-dns-ra-sem-slaac", h,
        lambda m: m["resolver"].update(dns_source="ra-design"))
    add("fail-redacao-search-desligada", h,
        lambda m: m["resolver"].update(redact_search_domains=False))
    add("fail-resolver-verified-sem-g2", h,
        lambda m: m["resolver"].update(status="verified-offline",
                                       evidence=copy.deepcopy(EV)))
    add("fail-g2-pass-encrypted-unknown", c,
        lambda m: m["resolver"].update(encrypted_dns="unknown"))
    add("fail-forwarding-enabled", h,
        lambda m: m["routing"].update(forwarding="enabled-design"))
    add("fail-prefixo-ignorado", h,
        lambda m: m["routing"].update(prefix_change="ignore-design"))
    add("fail-rp-filter-desligado", h,
        lambda m: m["routing"].update(rp_filter="disabled-design"))
    add("fail-accept-ra-sem-ipv6", h,
        lambda m: m["routing"].update(accept_ra="required-design"))
    add("fail-metrica-bool", h,
        lambda m: m["routing"].update(default_route_metric=True))
    add("fail-metrica-negativa", h,
        lambda m: m["routing"].update(default_route_metric=-1))
    add("fail-metrica-acima-teto", h,
        lambda m: m["routing"].update(default_route_metric=99999))
    add("fail-multipath-sem-metrica", h,
        lambda m: m["routing"].update(multipath="enabled-design",
                                      rp_filter="loose-design"))
    add("fail-multipath-rp-strict", h,
        lambda m: m["routing"].update(multipath="enabled-design",
                                      default_route_metric=100,
                                      rp_filter="strict-design"))
    add("fail-g3-pass-forwarding-unknown", c,
        lambda m: m["routing"].update(forwarding="unknown"))
    add("fail-retry-unbounded", h,
        lambda m: m["failure"].update(dhcp_retry="unbounded-design"))
    add("fail-retry-sem-tentativas", h, lambda m: m["failure"].update(
        dhcp_retry="bounded-design",
        backoff="fixed-bounded-design"))
    add("fail-retry-sem-backoff", h, lambda m: m["failure"].update(
        dhcp_retry="bounded-design", max_attempts=3,
        backoff="none-design"))
    add("fail-tentativas-sem-retry", h,
        lambda m: m["failure"].update(max_attempts=3))
    add("fail-tentativas-bool", c,
        lambda m: m["failure"].update(max_attempts=True))
    add("fail-tentativas-acima-teto", c,
        lambda m: m["failure"].update(max_attempts=99))
    add("fail-ra-timeout-sem-slaac", h,
        lambda m: m["failure"].update(ra_timeout_s=30))
    add("fail-ra-timeout-zero", c,
        lambda m: m["failure"].update(ra_timeout_s=0))
    add("fail-conflito-keep-using", h, lambda m: m["failure"].update(
        address_conflict="keep-using-design"))
    add("fail-fallback-inventado", h, lambda m: m["failure"].update(
        fallback="invented-address-design"))
    add("fail-redacao-log-string", h,
        lambda m: m["failure"].update(redact_address_log="true"))
    add("fail-g4-pass-sem-fallback", c,
        lambda m: m["failure"].update(fallback="unknown"))
    add("fail-score-inflado", h,
        lambda m: m["score"].update(offline_percent=100))
    add("fail-score-bool", h,
        lambda m: m["score"].update(offline_percent=True))
    add("fail-hw-percent-nao-zero", h,
        lambda m: m["score"].update(hw_percent=1))
    add("fail-endereco-no-manifesto", h,
        lambda m: m.update(ip_address="redacted"))
    add("fail-hostname-no-manifesto", h,
        lambda m: m.update(hostname="redacted"))
    add("fail-ssid-no-manifesto", h, lambda m: m.update(ssid="x"))
    add("fail-duid-no-manifesto", h, lambda m: m.update(duid="x"))
    return fx


def main():
    here = Path(__file__).resolve().parent
    (here / "manifest.json").write_text(
        json.dumps(honest(), indent=2, sort_keys=True) + "\n")
    out = here / "fixtures"
    out.mkdir(exist_ok=True)
    fx = fixtures()
    for name, data in sorted(fx.items()):
        (out / f"{name}.json").write_text(
            json.dumps(data, indent=2, sort_keys=True) + "\n")
    neg = sum(1 for v in fx.values() if v["esperado"] == "FAIL")
    print(f"manifest + {len(fx)} fixtures ({neg} negativas)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
