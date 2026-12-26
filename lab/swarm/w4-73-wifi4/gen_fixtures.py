#!/usr/bin/env python3
"""Gera manifest.json, matriz.json e fixtures/ da lane w4-73-wifi4.

Deterministico, offline, NAO-FLASHABLE. Manifesto = desenho honesto de
hoje: legado (open/wep/tkip) proibido por desenho e invariantes de
privacidade/credencial fixadas, mas PMF/WPS/EAP, supplicant, roaming
802.11r/k/v, banda/PHY (incl. 6 GHz e EHT) e scan seguem unknown e o
pre-requisito w3 segue blocked-runtime -- so G0 passa. Fixtures
sinteticas: 2 PASS (honesto; completo hipotetico com w3
complete-offline) e negativos, um por regra do checker.
"""
import copy
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SHA = "a" * 64
EV = {"kind": "doc", "ref": "docs/swarm/w4-73-wifi4.md", "rc": 0,
      "sha256": SHA}
GATES = [("G0", "security-inventory"), ("G1", "auth-pmf-policy"),
         ("G2", "credential-supplicant"), ("G3", "roaming-band-policy"),
         ("G4", "scan-privacy"), ("G5", "flash-authorization")]
MODES = ["open", "wep", "tkip", "wpa2-psk", "wpa3-sae",
         "wpa2-wpa3-transition", "owe", "wpa2-enterprise",
         "wpa3-enterprise"]
BANDS = ["2.4ghz", "5ghz", "6ghz"]
PHYS = ["ht", "vht", "he", "eht"]


def gates(*status):
    return [{"id": gid, "name": name, "status": st,
             "evidence": copy.deepcopy(EV) if st == "pass-offline" else None}
            for (gid, name), st in zip(GATES, status)]


def base():
    return {
        "lane": "w4-73-wifi4", "kernel_target": "7.3", "device": "rodin",
        "soc": "mt6899", "claimed_verdict": "NAO-FLASHABLE",
        "flashable": False, "authorizes_flash": False,
        "executes_hardware": False,
        "forbidden_actions": ["flash", "reboot", "ufs-write", "gpt-write",
                              "dl0-playback", "rf-on", "firmware-load",
                              "scan", "connect", "roam-test",
                              "credential-use"],
        "prerequisite": {"lane": "w3-73-wifi3",
                         "closure_status": "blocked-runtime",
                         "evidence": None},
        "auth": {
            "modes": [{"mode": m,
                       "status": ("forbidden-design"
                                  if m in ("open", "wep", "tkip")
                                  else "unknown")} for m in MODES],
            "pmf": "unknown", "wps": "unknown",
            "enterprise_eap": "unknown", "ca_validation": "unknown",
            "downgrade_protection": "unknown", "evidence": None},
        "credentials": {
            "supplicant": "unknown", "manager": "unknown",
            "storage": "unknown", "psk_in_manifest": False,
            "passphrase_policy": "unknown", "cert_storage": "unknown",
            "status": "unknown", "evidence": None},
        "roaming": {
            "ft_80211r": "unknown", "neighbor_80211k": "unknown",
            "bss_transition_80211v": "unknown", "roam_trigger": "unknown",
            "hysteresis": "unknown", "pmk_cache": "unknown",
            "evidence": None},
        "band_policy": {
            "bands": [{"band": b, "status": "unknown"} for b in BANDS],
            "phy": [{"phy": p, "status": "unknown"} for p in PHYS],
            "channel_width": "unknown", "dfs_channels": "unknown",
            "band_preference": "unknown", "evidence": None},
        "scan_privacy": {
            "probe_mac_randomization": "unknown",
            "directed_probes": "unknown", "scan_throttle": "unknown",
            "max_scan_interval_s": None, "bssid_pinning": "unknown",
            "status": "unknown", "evidence": None},
        "gates": gates("pass-offline", "pending", "blocked", "pending",
                       "pending", "blocked"),
        "score": {"offline_percent": 20, "hw_percent": 0},
    }


def set_mode(m, mode, status):
    for e in m["auth"]["modes"]:
        if e["mode"] == mode:
            e["status"] = status


def set_band(m, band, status):
    for e in m["band_policy"]["bands"]:
        if e["band"] == band:
            e["status"] = status


def set_phy(m, phy, status):
    for e in m["band_policy"]["phy"]:
        if e["phy"] == phy:
            e["status"] = status


def completo():
    """Desenho completo SINTETICO: prova o caminho PASS, nao e claim."""
    m = base()
    m["prerequisite"].update(closure_status="complete-offline",
                             evidence=copy.deepcopy(EV))
    for mode, st in [("wpa2-psk", "allowed-design"),
                     ("wpa3-sae", "verified-offline"),
                     ("wpa2-wpa3-transition", "allowed-design"),
                     ("owe", "allowed-design"),
                     ("wpa2-enterprise", "allowed-design"),
                     ("wpa3-enterprise", "allowed-design")]:
        set_mode(m, mode, st)
    m["auth"].update(pmf="required-design", wps="disabled-design",
                     enterprise_eap="tls-only-design",
                     ca_validation="required-design",
                     downgrade_protection="required-design",
                     evidence=copy.deepcopy(EV))
    m["credentials"].update(
        supplicant="wpa-supplicant-design",
        manager="networkmanager-design", storage="keyring-design",
        passphrase_policy="required-design",
        cert_storage="system-ca-design", status="verified-offline",
        evidence=copy.deepcopy(EV))
    m["roaming"].update(
        ft_80211r="enabled-design", neighbor_80211k="verified-offline",
        bss_transition_80211v="enabled-design",
        roam_trigger="signal-and-failure-design",
        hysteresis="required-design", pmk_cache="enabled-design",
        evidence=copy.deepcopy(EV))
    # 6 GHz/EHT decididos como forbidden no sintetico: nao inventa
    # capacidade que o inventario offline nao provou
    for band, st in [("2.4ghz", "allowed-design"),
                     ("5ghz", "verified-offline"),
                     ("6ghz", "forbidden-design")]:
        set_band(m, band, st)
    for phy, st in [("ht", "allowed-design"), ("vht", "allowed-design"),
                    ("he", "allowed-design"), ("eht", "forbidden-design")]:
        set_phy(m, phy, st)
    m["band_policy"].update(channel_width="20-40-80-design",
                            dfs_channels="disabled-design",
                            band_preference="prefer-5ghz-design",
                            evidence=copy.deepcopy(EV))
    m["scan_privacy"].update(
        probe_mac_randomization="required-design",
        directed_probes="broadcast-only-design",
        scan_throttle="required-design", max_scan_interval_s=300,
        bssid_pinning="forbidden-design", status="verified-offline",
        evidence=copy.deepcopy(EV))
    m["gates"] = gates("pass-offline", "pass-offline", "pass-offline",
                       "pass-offline", "pass-offline", "blocked")
    m["score"] = {"offline_percent": 100, "hw_percent": 0}
    return m


def build_matriz():
    return {
        "lane": "w4-73-wifi4", "kernel_target": "7.3",
        "verdict": "NAO-FLASHABLE", "flashable": False,
        "authorizes": False, "hw_percent": 0,
        "pre_requisito": {"lane": "w3-73-wifi3",
                          "estado_hoje": "blocked-runtime"},
        "gates": [{"id": g, "name": n} for g, n in GATES],
        "modos_auth": MODES,
        "modos_legado_proibidos": ["open", "wep", "tkip"],
        "modos_exigem_pmf_required": ["owe", "wpa3-enterprise",
                                      "wpa3-sae"],
        "bandas": BANDS, "phy": PHYS,
        "invariantes": [
            "wps nunca enabled-design",
            "enterprise_eap nunca insecure-design",
            "ca_validation nunca disabled-design",
            "downgrade_protection nunca disabled-design",
            "storage nunca plaintext-design; psk_in_manifest=false",
            "probe_mac_randomization nunca disabled-design",
            "directed_probes nunca unrestricted-design",
            "scan_throttle nunca disabled-design",
            "transition allowed exige pmf + anti-downgrade",
            "802.11r/v enabled exige 802.11k; 802.11r exige pmf required",
            "roaming enabled exige hysteresis + trigger nao-timer",
            "320MHz exige eht+6ghz; 160 exige he/eht; 80 exige vht+",
            "dfs enabled exige 5ghz + G3 pass",
            "G1-G4 pass exige w3 complete-offline com evidencia",
            "G5 nunca passa offline; hw_percent sempre 0",
        ],
        "estado_honesto": {"offline_percent": 20, "gates_pass": "1/5",
                           "desconhecido": ["pmf", "wps", "enterprise_eap",
                                            "supplicant", "roaming-rkv",
                                            "banda-6ghz", "phy-he-eht",
                                            "largura-canal", "dfs",
                                            "scan-privacy"]},
    }


def build_fixtures():
    fx = []

    def add(nome, manifesto, esperado="FAIL"):
        fx.append({"nome": nome, "esperado": esperado,
                   "manifesto": manifesto})

    def mut(nome, fn, de=None):
        m = copy.deepcopy(de if de is not None else base())
        fn(m)
        add(nome, m)

    add("pass-desenho-honesto", base(), "PASS_OFFLINE")
    add("pass-desenho-completo-sintetico", completo(), "PASS_OFFLINE")
    c = completo()
    mut("fail-flashable-true", lambda m: m.update(flashable=True))
    mut("fail-flashable-string-false", lambda m: m.update(flashable="false"))
    mut("fail-authorizes-true", lambda m: m.update(authorizes_flash=True))
    mut("fail-executes-hardware", lambda m: m.update(executes_hardware=0))
    mut("fail-verdict-flashable",
        lambda m: m.update(claimed_verdict="FLASHABLE"))
    mut("fail-sem-trava-connect",
        lambda m: m.update(forbidden_actions=[
            a for a in m["forbidden_actions"] if a != "connect"]))
    mut("fail-kernel-66", lambda m: m.update(kernel_target="6.6"))
    mut("fail-campo-desconhecido", lambda m: m.update(extra=1))
    mut("fail-g5-pass", lambda m: m["gates"][5].update(
        status="pass-offline", evidence=copy.deepcopy(EV)), de=c)
    mut("fail-gate-pulado", lambda m: m["gates"][1].update(
        status="pending", evidence=None), de=c)
    mut("fail-gate-pass-sem-evidencia",
        lambda m: m["gates"][0].update(evidence=None))
    mut("fail-evidencia-rc-nao-zero",
        lambda m: m["gates"][0]["evidence"].update(rc=1))
    mut("fail-evidencia-path-absoluto",
        lambda m: m["gates"][0]["evidence"].update(ref="/tmp/x.md"))
    mut("fail-g1-pass-sem-fecho-w3", lambda m: m["prerequisite"].update(
        closure_status="pending", evidence=None), de=c)
    mut("fail-prereq-complete-sem-evidencia",
        lambda m: m["prerequisite"].update(
            closure_status="complete-offline", evidence=None))
    mut("fail-modo-legado-open-allowed",
        lambda m: set_mode(m, "open", "allowed-design"))
    mut("fail-modo-legado-wep-unknown",
        lambda m: set_mode(m, "wep", "unknown"))
    mut("fail-modo-ausente", lambda m: m["auth"].update(
        modes=[e for e in m["auth"]["modes"] if e["mode"] != "owe"]))
    mut("fail-modo-inventado",
        lambda m: set_mode(m, "owe", "allowed-design") or
        m["auth"]["modes"].append({"mode": "wpa4-psk",
                                   "status": "allowed-design"}))
    mut("fail-modo-duplicado",
        lambda m: m["auth"]["modes"].append(
            {"mode": "owe", "status": "unknown"}))
    mut("fail-wpa3-sem-pmf", lambda m: (
        set_mode(m, "wpa3-sae", "allowed-design"),
        m["auth"].update(pmf="optional-design")))
    mut("fail-owe-sem-pmf", lambda m: set_mode(m, "owe", "allowed-design"))
    mut("fail-transition-sem-anti-downgrade", lambda m: (
        set_mode(m, "wpa2-wpa3-transition", "allowed-design"),
        m["auth"].update(pmf="required-design")))
    mut("fail-enterprise-sem-ca", lambda m: (
        set_mode(m, "wpa2-enterprise", "allowed-design"),
        m["auth"].update(enterprise_eap="tls-only-design")))
    mut("fail-enterprise-eap-unknown", lambda m: (
        set_mode(m, "wpa3-enterprise", "allowed-design"),
        m["auth"].update(pmf="required-design",
                         ca_validation="required-design")))
    mut("fail-wps-enabled", lambda m: m["auth"].update(wps="enabled-design"))
    mut("fail-eap-inseguro",
        lambda m: m["auth"].update(enterprise_eap="insecure-design"))
    mut("fail-ca-validation-desligada",
        lambda m: m["auth"].update(ca_validation="disabled-design"))
    mut("fail-downgrade-desligado",
        lambda m: m["auth"].update(downgrade_protection="disabled-design"))
    mut("fail-modo-verified-sem-g1",
        lambda m: set_mode(m, "wpa2-psk", "verified-offline"))
    mut("fail-g1-pass-enterprise-unknown",
        lambda m: set_mode(m, "wpa3-enterprise", "unknown"), de=c)
    mut("fail-g1-pass-sem-modo-verified",
        lambda m: set_mode(m, "wpa3-sae", "allowed-design"), de=c)
    mut("fail-storage-plaintext",
        lambda m: m["credentials"].update(storage="plaintext-design"))
    mut("fail-psk-no-manifesto-flag",
        lambda m: m["credentials"].update(psk_in_manifest=True))
    mut("fail-passphrase-policy-desligada",
        lambda m: m["credentials"].update(
            passphrase_policy="disabled-design"))
    mut("fail-cert-storage-inseguro",
        lambda m: m["credentials"].update(
            cert_storage="insecure-ignore-design"))
    mut("fail-credentials-verified-sem-g2", lambda m: m["credentials"].update(
        status="verified-offline", evidence=copy.deepcopy(EV)))
    mut("fail-g2-pass-supplicant-unknown",
        lambda m: m["credentials"].update(supplicant="unknown"), de=c)
    mut("fail-g2-pass-storage-unknown",
        lambda m: m["credentials"].update(storage="unknown"), de=c)
    mut("fail-roaming-sem-histerese",
        lambda m: m["roaming"].update(
            neighbor_80211k="enabled-design",
            roam_trigger="signal-and-failure-design"))
    mut("fail-roaming-timer-only", lambda m: m["roaming"].update(
        neighbor_80211k="enabled-design", hysteresis="required-design",
        roam_trigger="timer-only-design"))
    mut("fail-ft-sem-neighbor", lambda m: (
        m["roaming"].update(ft_80211r="enabled-design",
                            hysteresis="required-design",
                            roam_trigger="signal-and-failure-design"),
        m["auth"].update(pmf="required-design")))
    mut("fail-ft-sem-pmf", lambda m: m["roaming"].update(
        ft_80211r="enabled-design", neighbor_80211k="enabled-design",
        hysteresis="required-design",
        roam_trigger="signal-and-failure-design"))
    mut("fail-bss-transition-sem-neighbor", lambda m: m["roaming"].update(
        bss_transition_80211v="enabled-design",
        hysteresis="required-design",
        roam_trigger="signal-and-failure-design"))
    mut("fail-roaming-verified-sem-g3", lambda m: m["roaming"].update(
        neighbor_80211k="verified-offline", hysteresis="required-design",
        roam_trigger="signal-and-failure-design"))
    mut("fail-g3-pass-roaming-unknown",
        lambda m: m["roaming"].update(pmk_cache="unknown"), de=c)
    mut("fail-largura-320-sem-eht-6ghz",
        lambda m: m["band_policy"].update(channel_width="320-design"))
    mut("fail-largura-160-sem-he",
        lambda m: m["band_policy"].update(channel_width="160-design"))
    mut("fail-largura-80-sem-vht",
        lambda m: m["band_policy"].update(
            channel_width="20-40-80-design"))
    mut("fail-dfs-enabled-sem-5ghz-g3",
        lambda m: m["band_policy"].update(dfs_channels="enabled-design"))
    mut("fail-prefer-5ghz-sem-banda",
        lambda m: m["band_policy"].update(
            band_preference="prefer-5ghz-design"))
    mut("fail-banda-verified-sem-g3",
        lambda m: set_band(m, "5ghz", "verified-offline"))
    mut("fail-banda-ausente", lambda m: m["band_policy"].update(
        bands=[e for e in m["band_policy"]["bands"]
               if e["band"] != "6ghz"]))
    mut("fail-g3-pass-banda-unknown",
        lambda m: set_band(m, "6ghz", "unknown"), de=c)
    mut("fail-probe-rand-desligada", lambda m: m["scan_privacy"].update(
        probe_mac_randomization="disabled-design"))
    mut("fail-directed-probes-irrestrito",
        lambda m: m["scan_privacy"].update(
            directed_probes="unrestricted-design"))
    mut("fail-scan-throttle-desligado",
        lambda m: m["scan_privacy"].update(scan_throttle="disabled-design"))
    mut("fail-throttle-sem-intervalo", lambda m: m["scan_privacy"].update(
        scan_throttle="required-design"))
    mut("fail-intervalo-zero", lambda m: m["scan_privacy"].update(
        scan_throttle="required-design", max_scan_interval_s=0))
    mut("fail-intervalo-bool", lambda m: m["scan_privacy"].update(
        scan_throttle="required-design", max_scan_interval_s=True))
    mut("fail-intervalo-acima-do-teto", lambda m: m["scan_privacy"].update(
        scan_throttle="required-design", max_scan_interval_s=86400))
    mut("fail-bssid-pinning-com-roaming",
        lambda m: m["scan_privacy"].update(bssid_pinning="allowed-design"),
        de=c)
    mut("fail-scan-verified-sem-g4", lambda m: m["scan_privacy"].update(
        status="verified-offline", evidence=copy.deepcopy(EV)))
    mut("fail-g4-pass-probe-unknown",
        lambda m: m["scan_privacy"].update(
            probe_mac_randomization="unknown"), de=c)
    mut("fail-score-inflado",
        lambda m: m["score"].update(offline_percent=100))
    mut("fail-score-bool", lambda m: m["score"].update(offline_percent=True))
    mut("fail-hw-percent-nao-zero",
        lambda m: m["score"].update(hw_percent=10))
    mut("fail-ssid-no-manifesto", lambda m: m.update(ssid="rede-exemplo"))
    mut("fail-psk-no-manifesto", lambda m: m["auth"].update(psk="x"))
    mut("fail-mac-no-manifesto", lambda m: m.update(
        claimed_verdict="NAO-FLASHABLE aa:bb:cc:dd:ee:ff"))
    mut("fail-roam-threshold-inventado",
        lambda m: m["roaming"].update(roam_threshold_dbm=-70))
    mut("fail-country-code-inventado",
        lambda m: m["band_policy"].update(country_code="BR"))
    mut("fail-tx-power-inventado",
        lambda m: m["band_policy"].update(tx_power_dbm=20))
    return fx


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
            json.dumps({"esperado": f["esperado"],
                        "manifesto": f["manifesto"]},
                       indent=2, sort_keys=True) + "\n")
    print(f"manifest+matriz+{len(fx)} fixtures gerados (NAO-FLASHABLE)")


if __name__ == "__main__":
    main()
