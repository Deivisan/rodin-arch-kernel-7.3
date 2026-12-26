#!/usr/bin/env python3
"""Gera fixtures sinteticas w3-73-net3 (pass honesto + fail mutado)."""
import copy
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SHA = "a" * 64


def base():
    return {
        "schema": "w3-73-net3/v1", "kernel": "7.3", "device": "rodin",
        "soc": "mt6899", "flashable": False, "authorizes_flash": False,
        "authorizes_write": False, "authorizes_network_change": False,
        "executes_hardware": False, "synthetic": True,
        "verdict": "NAO-FLASHABLE", "hw_percent": 0, "design_percent": 50,
        "domains": [
            {"domain": "routing_policy", "state": "designed", "blocker": None},
            {"domain": "firewall_nft", "state": "designed", "blocker": None},
            {"domain": "bpf_netd", "state": "blocked",
             "blocker": "bpf-nao-carregado"},
            {"domain": "dns_resolver", "state": "designed", "blocker": None},
            {"domain": "vpn_tun", "state": "blocked",
             "blocker": "sem-evidencia-hw"},
            {"domain": "tethering_offload", "state": "absent",
             "blocker": "netd-nao-portado"},
            {"domain": "ipv6_clat", "state": "designed", "blocker": None},
            {"domain": "conntrack_qos", "state": "blocked",
             "blocker": "sem-validacao-offline"},
        ],
        "operations": [
            {"op": "audit_policy_rule", "target": "rule:vpn", "mode": "ro",
             "priority": 12000, "fwmark": 0x10000, "mask": 0xFFFF0000},
            {"op": "audit_nft_chain", "target": "chain:inet-forward",
             "mode": "ro", "count": 12, "chain_policy": "drop"},
            {"op": "audit_dns_config", "target": "dns:private-dns",
             "mode": "readonly"},
            {"op": "audit_ipv6_ra", "target": "ipv6:clat", "mode": "ro"},
        ],
        "gates": [
            {"gate": "G0", "state": "pass",
             "evidence": {"path": "lab/swarm/w3-73-net3/matrix.py",
                          "sha256": SHA, "rc": 0}},
            {"gate": "G1", "state": "pass",
             "evidence": {"path": "docs/swarm/w3-73-net3.md",
                          "sha256": SHA, "rc": 0}},
            {"gate": "G2", "state": "blocked", "evidence": None},
            {"gate": "G3", "state": "pending", "evidence": None},
            {"gate": "G4", "state": "pending", "evidence": None},
        ],
    }


def mut(fn):
    m = copy.deepcopy(base())
    fn(m)
    return m


def all_designed(m):
    for d in m["domains"]:
        d["state"], d["blocker"] = "designed", None
    m["design_percent"] = 100
    m["operations"].append({"op": "audit_tether_offload",
                            "target": "offload:usb", "mode": "ro",
                            "mtu": 1500})
    m["operations"].append({"op": "audit_vpn_tun",
                            "target": "tun:vpn-abstract", "mode": "ro",
                            "mtu": 1400, "fwmark": 0x20000,
                            "mask": 0xFFFF0000})


CASES = [
    ("pass-desenho-honesto", "pass", base()),
    ("pass-tudo-desenhado-sintetico", "pass", mut(all_designed)),
    ("pass-sem-gate-pass", "pass", mut(lambda m: m["gates"].__setitem__(
        slice(None), [{"gate": g, "state": "pending", "evidence": None}
                      for g in ("G0", "G1", "G2", "G3", "G4")]))),
    ("pass-bpf-conntrack-agregado", "pass", mut(lambda m: m["operations"]
        .extend([{"op": "audit_bpf_program", "target": "bpf:cgroup-skb",
                  "mode": "ro", "count": 3},
                 {"op": "audit_conntrack", "target": "conntrack:nat",
                  "mode": "ro", "count": 0}]))),
    ("fail-flashable-true", "fail", mut(lambda m: m.update(flashable=True))),
    ("fail-flashable-zero", "fail", mut(lambda m: m.update(flashable=0))),
    ("fail-authorizes-network-change", "fail",
     mut(lambda m: m.update(authorizes_network_change=True))),
    ("fail-executes-hardware", "fail",
     mut(lambda m: m.update(executes_hardware=True))),
    ("fail-verdict-flashable", "fail",
     mut(lambda m: m.update(verdict="FLASHABLE"))),
    ("fail-hw-percent-nao-zero", "fail", mut(lambda m: m.update(hw_percent=10))),
    ("fail-hw-percent-bool", "fail", mut(lambda m: m.update(hw_percent=False))),
    ("fail-kernel-66", "fail", mut(lambda m: m.update(kernel="6.6"))),
    ("fail-soc-errado", "fail", mut(lambda m: m.update(soc="mt6985"))),
    ("fail-chave-desconhecida", "fail", mut(lambda m: m.update(extra=1))),
    ("fail-design-percent-inflado", "fail",
     mut(lambda m: m.update(design_percent=100))),
    ("fail-design-percent-bool", "fail",
     mut(lambda m: m.update(design_percent=True))),
    ("fail-dominio-omitido", "fail", mut(lambda m: m["domains"].pop())),
    ("fail-dominio-duplicado", "fail",
     mut(lambda m: m["domains"].append(dict(m["domains"][0])))),
    ("fail-dominio-unknown", "fail",
     mut(lambda m: m["domains"][0].update(state="unknown"))),
    ("fail-blocker-ausente", "fail",
     mut(lambda m: m["domains"][2].update(blocker=None))),
    ("fail-blocker-inventado", "fail",
     mut(lambda m: m["domains"][2].update(blocker="quase-pronto"))),
    ("fail-designed-com-blocker", "fail",
     mut(lambda m: m["domains"][0].update(blocker="sem-evidencia-hw"))),
    ("fail-ip-rule-add", "fail", mut(lambda m: m["operations"].append(
        {"op": "ip_rule_add", "target": "rule:vpn", "mode": "ro"}))),
    ("fail-nft-flush", "fail", mut(lambda m: m["operations"].append(
        {"op": "nft_flush", "target": "chain:inet-input", "mode": "ro"}))),
    ("fail-bpf-load", "fail", mut(lambda m: m["operations"].append(
        {"op": "bpf_load", "target": "bpf:netd-ingress", "mode": "ro"}))),
    ("fail-modo-rw", "fail",
     mut(lambda m: m["operations"][0].update(mode="rw"))),
    ("fail-alvo-fora-allowlist", "fail",
     mut(lambda m: m["operations"][0].update(target="rule:custom"))),
    ("fail-alvo-de-outra-op", "fail",
     mut(lambda m: m["operations"][1].update(target="rule:vpn"))),
    ("fail-wildcard", "fail",
     mut(lambda m: m["operations"][0].update(target="rule:*"))),
    ("fail-traversal", "fail",
     mut(lambda m: m["operations"][0].update(target="../rule:vpn"))),
    ("fail-operacao-duplicada", "fail",
     mut(lambda m: m["operations"].append(dict(m["operations"][0])))),
    ("fail-priority-duplicada", "fail", mut(lambda m: m["operations"].append(
        {"op": "audit_policy_rule", "target": "rule:tether", "mode": "ro",
         "priority": 12000}))),
    ("fail-priority-local", "fail",
     mut(lambda m: m["operations"][0].update(priority=0))),
    ("fail-priority-bool", "fail",
     mut(lambda m: m["operations"][0].update(priority=True))),
    ("fail-fwmark-fora-mask", "fail",
     mut(lambda m: m["operations"][0].update(fwmark=0x1FFFF))),
    ("fail-mask-zero", "fail",
     mut(lambda m: m["operations"][0].update(mask=0))),
    ("fail-fwmark-sem-mask", "fail",
     mut(lambda m: m["operations"][0].pop("mask"))),
    ("fail-mtu-jumbo", "fail", mut(lambda m: m["operations"].append(
        {"op": "audit_vpn_tun", "target": "tun:clat", "mode": "ro",
         "mtu": 9000}))),
    ("fail-count-negativo", "fail",
     mut(lambda m: m["operations"][1].update(count=-1))),
    ("fail-numerico-fora-do-lugar", "fail",
     mut(lambda m: m["operations"][2].update(priority=1000))),
    ("fail-chain-policy-inventada", "fail",
     mut(lambda m: m["operations"][1].update(chain_policy="reject-log"))),
    ("fail-audita-dominio-absent", "fail", mut(lambda m: m["operations"]
        .append({"op": "audit_tether_offload", "target": "offload:usb",
                 "mode": "ro"}))),
    ("fail-dns-server-no-manifesto", "fail",
     mut(lambda m: m["operations"][2].update(dns_server="resolver"))),
    ("fail-uid-no-manifesto", "fail",
     mut(lambda m: m["operations"][0].update(uid=10123))),
    ("fail-ip-embutido-string", "fail",
     mut(lambda m: m["operations"][0].update(target="rule:10.0.0.1"))),
    ("fail-gate-pulado", "fail",
     mut(lambda m: m["gates"][3].update(
         state="pass", evidence={"path": "docs/swarm/w3-73-net3.md",
                                 "sha256": SHA, "rc": 0}))),
    ("fail-g4-hw-pass", "fail", mut(lambda m: m["gates"].__setitem__(
        slice(None),
        [{"gate": g, "state": "pass",
          "evidence": {"path": "docs/swarm/w3-73-net3.md",
                       "sha256": SHA, "rc": 0}}
         for g in ("G0", "G1", "G2", "G3", "G4")]))),
    ("fail-gate-fora-de-ordem", "fail",
     mut(lambda m: m["gates"].reverse())),
    ("fail-evidencia-sha-curto", "fail",
     mut(lambda m: m["gates"][0]["evidence"].update(sha256="abc"))),
    ("fail-evidencia-path-absoluto", "fail",
     mut(lambda m: m["gates"][0]["evidence"].update(path="/etc/passwd"))),
    ("fail-evidencia-rc-nao-zero", "fail",
     mut(lambda m: m["gates"][0]["evidence"].update(rc=1))),
    ("fail-operacoes-vazias", "fail", mut(lambda m: m.update(operations=[]))),
]


def main():
    out = HERE / "fixtures"
    out.mkdir(exist_ok=True)
    for name, expect, manifest in CASES:
        (out / f"{name}.json").write_text(json.dumps(
            {"name": name, "expect": expect, "manifest": manifest},
            indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{len(CASES)} fixtures em {out}")


if __name__ == "__main__":
    main()
