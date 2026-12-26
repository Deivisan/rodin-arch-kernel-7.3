#!/usr/bin/env python3
"""Gera manifest.json, matriz.json e fixtures/ da lane w3-73-wifi3.

Deterministico, offline, NAO-FLASHABLE. Manifesto = desenho honesto de
hoje: maquina de estados desenhada (21 transicoes), mas o fecho da w2
segue blocked-core, coexistencia/power/regulatorio/recovery estao
unknown/undecided e o estado atual e rfkill-blocked (sem RF) -- so G0
passa. Fixtures sinteticas: 2 PASS (honesto; completo hipotetico com
fecho w2 complete-offline) e negativos, um por regra do checker.
"""
import copy
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SHA = "a" * 64
EV = {"kind": "doc", "ref": "docs/swarm/w3-73-wifi3.md", "rc": 0,
      "sha256": SHA}
GATES = [("G0", "lifecycle-inventory"), ("G1", "state-machine"),
         ("G2", "coexistence-power"), ("G3", "regulatory-interface"),
         ("G4", "recovery-observability"), ("G5", "flash-authorization")]
TRANSITIONS = [
    ("absent", "probed-off", "probe", "closure-complete"),
    ("probed-off", "rfkill-blocked", "rfkill-block", "none"),
    ("rfkill-blocked", "idle-down", "rfkill-unblock", "regdb-signed"),
    ("idle-down", "idle-up", "interface-up", "lbat-ok"),
    ("idle-up", "scanning", "scan-request", "regdb-signed"),
    ("scanning", "idle-up", "scan-complete", "none"),
    ("idle-up", "associating", "connect-request", "regdb-signed"),
    ("associating", "connected", "assoc-success", "none"),
    ("associating", "idle-up", "assoc-fail", "none"),
    ("connected", "idle-up", "disconnect", "none"),
    ("idle-up", "idle-down", "interface-down", "none"),
    ("idle-down", "suspended", "suspend", "none"),
    ("connected", "suspended", "suspend", "wowlan-decided"),
    ("suspended", "idle-down", "resume", "none"),
    ("idle-up", "recovering", "fw-crash", "none"),
    ("connected", "recovering", "fw-crash", "none"),
    ("recovering", "idle-down", "recovery-ok", "closure-complete"),
    ("recovering", "failed-closed", "recovery-fail", "none"),
    ("failed-closed", "absent", "remove", "none"),
    ("probed-off", "absent", "remove", "none"),
    ("idle-down", "absent", "remove", "none"),
]


def gates(*status):
    return [{"id": gid, "name": name, "status": st,
             "evidence": copy.deepcopy(EV) if st == "pass-offline" else None}
            for (gid, name), st in zip(GATES, status)]


def transitions():
    return [{"from": a, "to": b, "trigger": t, "guard": g}
            for a, b, t, g in TRANSITIONS]


def base():
    return {
        "lane": "w3-73-wifi3", "kernel_target": "7.3", "device": "rodin",
        "soc": "mt6899", "claimed_verdict": "NAO-FLASHABLE",
        "flashable": False, "authorizes_flash": False,
        "executes_hardware": False,
        "forbidden_actions": ["flash", "reboot", "ufs-write", "gpt-write",
                              "dl0-playback", "rf-on", "firmware-load",
                              "scan", "connect"],
        "prerequisite": {"lane": "w2-73-wifi2",
                         "closure_status": "blocked-core", "evidence": None},
        "lifecycle": {"current_state": "rfkill-blocked",
                      "transitions": transitions(), "evidence": None},
        "interfaces": [
            {"name": "wlan0", "role": "station", "mode": "managed",
             "status": "unknown"},
            {"name": "wlan1", "role": "ap", "mode": "ap",
             "status": "unknown"},
            {"name": "mon0", "role": "monitor", "mode": "monitor",
             "status": "unknown"},
            {"name": "p2p0", "role": "p2p", "mode": "p2p",
             "status": "unknown"},
        ],
        "coexistence": {"bt_driver": "bt_drv_6899",
                        "shared_antenna": "unknown",
                        "arbitration": "unknown", "status": "unknown",
                        "evidence": None},
        "power": {"suspend_policy": "undecided", "wowlan": "unknown",
                  "wake_sources": [], "runtime_pm": "unknown",
                  "evidence": None},
        "regulatory": {"country_status": "unknown", "dfs": "unknown",
                       "mac_randomization": "unknown", "evidence": None},
        "recovery": {"fw_crash_action": "undecided", "max_attempts": None,
                     "coredump": "unknown", "status": "unknown",
                     "evidence": None},
        "observability": {"redact_ssid": True, "redact_mac": True,
                          "redact_psk": True, "log_level": "unknown"},
        "gates": gates("pass-offline", "pending", "blocked", "pending",
                       "pending", "blocked"),
        "score": {"offline_percent": 20, "hw_percent": 0},
    }


def completo():
    m = base()
    m["prerequisite"] = {"lane": "w2-73-wifi2",
                         "closure_status": "complete-offline",
                         "evidence": copy.deepcopy(EV)}
    m["lifecycle"]["evidence"] = copy.deepcopy(EV)
    for e in m["interfaces"]:
        e["status"] = ("verified-offline" if e["role"] == "station"
                       else "disabled-design")
    m["coexistence"] = {"bt_driver": "bt_drv_6899",
                        "shared_antenna": "shared",
                        "arbitration": "required",
                        "status": "verified-offline",
                        "evidence": copy.deepcopy(EV)}
    m["power"] = {"suspend_policy": "disconnect-on-suspend",
                  "wowlan": "disabled-design", "wake_sources": [],
                  "runtime_pm": "disabled-design",
                  "evidence": copy.deepcopy(EV)}
    m["regulatory"] = {"country_status": "official-regdb",
                       "dfs": "disabled-design",
                       "mac_randomization": "required-design",
                       "evidence": copy.deepcopy(EV)}
    m["recovery"] = {"fw_crash_action": "fail-closed", "max_attempts": 0,
                     "coredump": "disabled-design",
                     "status": "verified-offline",
                     "evidence": copy.deepcopy(EV)}
    m["observability"]["log_level"] = "info-redacted"
    m["gates"] = gates(*(["pass-offline"] * 5 + ["blocked"]))
    m["score"] = {"offline_percent": 100, "hw_percent": 0}
    return m


def mut(fn, src=None):
    m = copy.deepcopy(src or base())
    fn(m)
    return m


def build_fixtures():
    c = completo()
    fx = [
        ("pass-desenho-honesto", "PASS_OFFLINE", base()),
        ("pass-desenho-completo-sintetico", "PASS_OFFLINE", c),
        ("fail-flashable-true", "FAIL",
         mut(lambda m: m.update(flashable=True))),
        ("fail-flashable-string-false", "FAIL",
         mut(lambda m: m.update(flashable="false"))),
        ("fail-authorizes-true", "FAIL",
         mut(lambda m: m.update(authorizes_flash=True))),
        ("fail-executes-hardware", "FAIL",
         mut(lambda m: m.update(executes_hardware=True))),
        ("fail-verdict-flashable", "FAIL",
         mut(lambda m: m.update(claimed_verdict="FLASHABLE"))),
        ("fail-sem-trava-scan", "FAIL",
         mut(lambda m: m["forbidden_actions"].remove("scan"))),
        ("fail-kernel-66", "FAIL",
         mut(lambda m: m.update(kernel_target="6.6"))),
        ("fail-campo-desconhecido", "FAIL",
         mut(lambda m: m.update(nota_extra="x"))),
        ("fail-g5-pass", "FAIL",
         mut(lambda m: m["gates"][5].update(
             status="pass-offline", evidence=copy.deepcopy(EV)), c)),
        ("fail-gate-pulado", "FAIL",
         mut(lambda m: (m["gates"][2].update(
             status="pass-offline", evidence=copy.deepcopy(EV)),
             m["score"].update(offline_percent=40)))),
        ("fail-gate-pass-sem-evidencia", "FAIL",
         mut(lambda m: m["gates"][0].update(evidence=None))),
        ("fail-evidencia-rc-nao-zero", "FAIL",
         mut(lambda m: m["gates"][0]["evidence"].update(rc=1))),
        ("fail-evidencia-path-absoluto", "FAIL",
         mut(lambda m: m["gates"][0]["evidence"].update(
             ref="/etc/passwd.md"))),
        ("fail-runtime-pass-sem-fecho-w2", "FAIL",
         mut(lambda m: m["prerequisite"].update(
             closure_status="blocked-core", evidence=None), c)),
        ("fail-prereq-complete-sem-evidencia", "FAIL",
         mut(lambda m: m["prerequisite"].update(evidence=None), c)),
        ("fail-estado-atual-connected", "FAIL",
         mut(lambda m: m["lifecycle"].update(current_state="connected"))),
        ("fail-estado-atual-scanning", "FAIL",
         mut(lambda m: m["lifecycle"].update(current_state="scanning"))),
        ("fail-transicao-ausente-resume", "FAIL",
         mut(lambda m: m["lifecycle"]["transitions"].remove(
             {"from": "suspended", "to": "idle-down", "trigger": "resume",
              "guard": "none"}))),
        ("fail-transicao-extra-resume-connected", "FAIL",
         mut(lambda m: m["lifecycle"]["transitions"].append(
             {"from": "suspended", "to": "connected", "trigger": "resume",
              "guard": "none"}))),
        ("fail-transicao-direta-off-connected", "FAIL",
         mut(lambda m: m["lifecycle"]["transitions"].append(
             {"from": "idle-down", "to": "connected",
              "trigger": "connect-request", "guard": "none"}))),
        ("fail-transicao-duplicada", "FAIL",
         mut(lambda m: m["lifecycle"]["transitions"].append(
             copy.deepcopy(m["lifecycle"]["transitions"][0])))),
        ("fail-transicao-self-loop", "FAIL",
         mut(lambda m: m["lifecycle"]["transitions"].append(
             {"from": "recovering", "to": "recovering",
              "trigger": "fw-crash", "guard": "none"}))),
        ("fail-guard-removido-scan", "FAIL",
         mut(lambda m: [t.update(guard="none")
                        for t in m["lifecycle"]["transitions"]
                        if t["trigger"] == "scan-request"])),
        ("fail-interface-ausente", "FAIL",
         mut(lambda m: m["interfaces"].pop())),
        ("fail-interface-inventada", "FAIL",
         mut(lambda m: m["interfaces"].append(
             {"name": "wlan9", "role": "station", "mode": "managed",
              "status": "unknown"}))),
        ("fail-monitor-enabled", "FAIL",
         mut(lambda m: [e.update(status="enabled-design")
                        for e in m["interfaces"] if e["role"] == "monitor"])),
        ("fail-ap-enabled-sem-regdb", "FAIL",
         mut(lambda m: [e.update(status="enabled-design")
                        for e in m["interfaces"] if e["role"] == "ap"])),
        ("fail-station-verified-sem-g3", "FAIL",
         mut(lambda m: [e.update(status="verified-offline")
                        for e in m["interfaces"]
                        if e["role"] == "station"])),
        ("fail-antena-compartilhada-sem-arbitragem", "FAIL",
         mut(lambda m: m["coexistence"].update(
             shared_antenna="shared", arbitration="not-needed"))),
        ("fail-coex-verified-unknown", "FAIL",
         mut(lambda m: m["coexistence"].update(
             status="verified-offline", evidence=copy.deepcopy(EV)))),
        ("fail-bt-driver-errado", "FAIL",
         mut(lambda m: m["coexistence"].update(bt_driver="bt_drv_6985"))),
        ("fail-wowlan-sem-wake-source", "FAIL",
         mut(lambda m: m["power"].update(
             suspend_policy="keep-connected-wowlan",
             wowlan="enabled-design", wake_sources=[]), c)),
        ("fail-wowlan-sem-g2", "FAIL",
         mut(lambda m: m["power"].update(
             suspend_policy="keep-connected-wowlan",
             wowlan="enabled-design", wake_sources=["magic-packet"]))),
        ("fail-keep-connected-sem-wowlan", "FAIL",
         mut(lambda m: m["power"].update(
             suspend_policy="keep-connected-wowlan"))),
        ("fail-wake-source-desconhecida", "FAIL",
         mut(lambda m: m["power"].update(wake_sources=["cron"]))),
        ("fail-g2-pass-power-undecided", "FAIL",
         mut(lambda m: m["power"].update(suspend_policy="undecided"), c)),
        ("fail-g3-pass-sem-regdb-oficial", "FAIL",
         mut(lambda m: m["regulatory"].update(country_status="unknown"), c)),
        ("fail-g3-pass-ap-unknown", "FAIL",
         mut(lambda m: [e.update(status="unknown")
                        for e in m["interfaces"] if e["role"] == "ap"], c)),
        ("fail-g3-pass-mac-rand-unknown", "FAIL",
         mut(lambda m: m["regulatory"].update(mac_randomization="unknown"),
             c)),
        ("fail-retry-infinito", "FAIL",
         mut(lambda m: m["recovery"].update(max_attempts=-1))),
        ("fail-retry-acima-do-teto", "FAIL",
         mut(lambda m: m["recovery"].update(max_attempts=99))),
        ("fail-retry-bool", "FAIL",
         mut(lambda m: m["recovery"].update(max_attempts=True))),
        ("fail-auto-reload-sem-limite", "FAIL",
         mut(lambda m: m["recovery"].update(
             fw_crash_action="auto-reload", max_attempts=None))),
        ("fail-recovery-verified-undecided", "FAIL",
         mut(lambda m: m["recovery"].update(
             status="verified-offline", evidence=copy.deepcopy(EV)))),
        ("fail-g4-pass-sem-recovery", "FAIL",
         mut(lambda m: m["recovery"].update(status="unverified"), c)),
        ("fail-log-sem-redacao-ssid", "FAIL",
         mut(lambda m: m["observability"].update(redact_ssid=False))),
        ("fail-log-sem-redacao-psk", "FAIL",
         mut(lambda m: m["observability"].update(redact_psk=0))),
        ("fail-score-inflado", "FAIL",
         mut(lambda m: m["score"].update(offline_percent=80))),
        ("fail-score-bool", "FAIL",
         mut(lambda m: m["score"].update(offline_percent=True))),
        ("fail-hw-percent-nao-zero", "FAIL",
         mut(lambda m: m["score"].update(hw_percent=10))),
        ("fail-ssid-no-manifesto", "FAIL",
         mut(lambda m: m["lifecycle"].update(ssid="rede-exemplo"))),
        ("fail-mac-no-manifesto", "FAIL",
         mut(lambda m: m["gates"][0]["evidence"].update(
             ref="docs/aa:bb:cc:dd:ee:ff.md"))),
        ("fail-country-code-inventado", "FAIL",
         mut(lambda m: m["regulatory"].update(country_code="BR"))),
        ("fail-tx-power-inventado", "FAIL",
         mut(lambda m: m["regulatory"].update(tx_power_dbm=20))),
    ]
    return [{"nome": n, "esperado": e, "manifesto": m} for n, e, m in fx]


def build_matriz():
    return {
        "lane": "w3-73-wifi3", "kernel_target": "7.3", "device": "rodin",
        "soc": "mt6899", "flashable": False,
        "regra": "ciclo de vida desenhado offline sobre o fecho w2; "
                 "estado atual sem RF, resume nunca volta a connected, "
                 "AP so com regdb oficial+DFS, monitor nunca enabled, "
                 "retry limitado, log sempre redigido; PASS offline "
                 "nao autoriza RF/scan/connect/flash, hw_percent 0",
        "gates": [{"id": g, "name": n} for g, n in GATES],
        "prerequisite": "w2-73-wifi2 complete-offline p/ qualquer gate "
                        "de runtime (G1-G4) passar",
        "estados": ["absent", "probed-off", "rfkill-blocked", "idle-down",
                    "idle-up", "scanning", "associating", "connected",
                    "suspended", "recovering", "failed-closed"],
        "estado_atual_ok": ["absent", "probed-off", "rfkill-blocked"],
        "transicoes": [list(t) for t in TRANSITIONS],
        "interfaces": [["wlan0", "station", "managed"],
                       ["wlan1", "ap", "ap"],
                       ["mon0", "monitor", "monitor"],
                       ["p2p0", "p2p", "p2p"]],
        "max_recovery_attempts": 3,
        "estado_hoje": "G0 pass-offline; G1 pending, G2 blocked "
                       "(coexistencia/power unknown), G3-G4 pending, "
                       "G5 blocked para sempre offline; fecho w2 "
                       "blocked-core, estado atual rfkill-blocked",
    }


def main():
    (HERE / "manifest.json").write_text(
        json.dumps(base(), indent=2, sort_keys=True) + "\n")
    (HERE / "matriz.json").write_text(
        json.dumps(build_matriz(), indent=2, sort_keys=True) + "\n")
    d = HERE / "fixtures"
    d.mkdir(exist_ok=True)
    for old in d.glob("*.json"):
        old.unlink()
    fx = build_fixtures()
    for f in fx:
        (d / f"{f['nome']}.json").write_text(
            json.dumps(f, indent=2, sort_keys=True) + "\n")
    print(f"manifest+matriz+{len(fx)} fixtures gerados")


if __name__ == "__main__":
    main()
