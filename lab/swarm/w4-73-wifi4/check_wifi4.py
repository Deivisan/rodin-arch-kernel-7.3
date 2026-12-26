#!/usr/bin/env python3
"""Checker fail-closed da lane w4-73-wifi4 (seguranca/roaming Wi-Fi, rodin/MT6899, 7.3).

Eixo novo apos w1 (etapas 0-7), w2 (fecho gen4m/core/firmware/regdb) e
w3 (contrato de runtime/coexistencia/power/recovery): o contrato de
*seguranca e mobilidade* desenhado offline -- modos de autenticacao e
PMF, credenciais/supplicant, roaming 802.11r/k/v, politica de
banda/PHY/largura/DFS e privacidade de scan. Nada aqui foi executado:
nenhum scan, connect, roam ou uso de credencial; capacidade de banda/
PHY (6 GHz, HE/EHT, 160/320 MHz) nasce unknown e so vira desenho
decidido com evidencia, nunca claim de hardware. Gate G1-G4 so passa
com o pre-requisito w3 complete-offline. Mesmo o desenho completo
sintetico continua NAO-FLASHABLE, authorizes=false, hw_percent=0.
Qualquer duvida reprova: chaves exatas, tipos estritos (bool != int,
"false" != False), modo legado permitido, WPA3/OWE sem PMF required,
enterprise sem validacao de CA, WPS ligado, credencial em plaintext,
roaming sem histerese, largura sem PHY/banda que a sustente, probe
sem randomizacao, identidade/segredo no manifesto. Stdlib.
"""
import json
import re
import sys
from pathlib import Path

LANE = "w4-73-wifi4"
VERDICT = "NAO-FLASHABLE"
FORBIDDEN_ACTIONS = ["flash", "reboot", "ufs-write", "gpt-write",
                     "dl0-playback", "rf-on", "firmware-load", "scan",
                     "connect", "roam-test", "credential-use"]
TOP_KEYS = {"lane", "kernel_target", "device", "soc", "claimed_verdict",
            "flashable", "authorizes_flash", "executes_hardware",
            "forbidden_actions", "prerequisite", "auth", "credentials",
            "roaming", "band_policy", "scan_privacy", "gates", "score"}
PREREQ_KEYS = {"lane", "closure_status", "evidence"}
AUTH_KEYS = {"modes", "pmf", "wps", "enterprise_eap", "ca_validation",
             "downgrade_protection", "evidence"}
MODE_KEYS = {"mode", "status"}
CRED_KEYS = {"supplicant", "manager", "storage", "psk_in_manifest",
             "passphrase_policy", "cert_storage", "status", "evidence"}
ROAM_KEYS = {"ft_80211r", "neighbor_80211k", "bss_transition_80211v",
             "roam_trigger", "hysteresis", "pmk_cache", "evidence"}
BAND_KEYS = {"bands", "phy", "channel_width", "dfs_channels",
             "band_preference", "evidence"}
BAND_ENTRY_KEYS = {"band", "status"}
PHY_ENTRY_KEYS = {"phy", "status"}
SCAN_KEYS = {"probe_mac_randomization", "directed_probes", "scan_throttle",
             "max_scan_interval_s", "bssid_pinning", "status", "evidence"}
GATE_KEYS = {"id", "name", "status", "evidence"}
EVIDENCE_KEYS = {"kind", "ref", "rc", "sha256"}
SCORE_KEYS = {"offline_percent", "hw_percent"}

PREREQ_STATUS = {"blocked-runtime", "pending", "complete-offline"}
# conjunto EXATO de modos: legado (open/wep/tkip) so forbidden-design
AUTH_MODES = {"open", "wep", "tkip", "wpa2-psk", "wpa3-sae",
              "wpa2-wpa3-transition", "owe", "wpa2-enterprise",
              "wpa3-enterprise"}
LEGACY_MODES = {"open", "wep", "tkip"}
ENTERPRISE_MODES = {"wpa2-enterprise", "wpa3-enterprise"}
# modos que exigem PMF (802.11w) required quando allowed/verified
PMF_REQUIRED_MODES = {"wpa3-sae", "wpa3-enterprise", "owe"}
MODE_STATUS = {"forbidden-design", "unknown", "allowed-design",
               "verified-offline"}
PMF = {"unknown", "optional-design", "required-design"}
WPS = {"unknown", "disabled-design", "enabled-design"}
EAP = {"unknown", "tls-only-design", "ttls-peap-ca-validated-design",
       "insecure-design"}
CA_VALIDATION = {"unknown", "required-design", "disabled-design"}
DOWNGRADE = {"unknown", "required-design", "disabled-design"}
SUPPLICANT = {"unknown", "wpa-supplicant-design", "iwd-design"}
MANAGER = {"unknown", "networkmanager-design", "systemd-networkd-design",
           "none-design"}
STORAGE = {"unknown", "keyring-design", "encrypted-file-design",
           "plaintext-design"}
PASSPHRASE_POLICY = {"unknown", "required-design", "disabled-design"}
CERT_STORAGE = {"unknown", "system-ca-design", "user-ca-design",
                "insecure-ignore-design"}
SECTION_STATUS = {"unknown", "unverified", "verified-offline"}
ROAM_FEATURE = {"unknown", "disabled-design", "enabled-design",
                "verified-offline"}
ROAM_TRIGGER = {"unknown", "signal-and-failure-design",
                "manual-only-design", "timer-only-design"}
HYSTERESIS = {"unknown", "required-design", "disabled-design"}
PMK_CACHE = {"unknown", "enabled-design", "disabled-design"}
BANDS = {"2.4ghz", "5ghz", "6ghz"}
PHYS = {"ht", "vht", "he", "eht"}
ENTRY_STATUS = {"unknown", "allowed-design", "forbidden-design",
                "verified-offline"}
CHANNEL_WIDTH = {"unknown", "20-40-design", "20-40-80-design",
                 "160-design", "320-design"}
DFS_CHANNELS = {"unknown", "disabled-design", "enabled-design"}
BAND_PREFERENCE = {"unknown", "prefer-5ghz-design",
                   "no-preference-design", "prefer-2.4ghz-design"}
PROBE_RAND = {"unknown", "required-design", "disabled-design"}
DIRECTED_PROBES = {"unknown", "broadcast-only-design",
                   "hidden-ssid-only-design", "unrestricted-design"}
SCAN_THROTTLE = {"unknown", "required-design", "disabled-design"}
BSSID_PINNING = {"unknown", "forbidden-design", "allowed-design"}
GATES = [("G0", "security-inventory"), ("G1", "auth-pmf-policy"),
         ("G2", "credential-supplicant"), ("G3", "roaming-band-policy"),
         ("G4", "scan-privacy"), ("G5", "flash-authorization")]
GATE_STATUS = {"pass-offline", "pending", "blocked"}
EVIDENCE_KINDS = {"doc", "source", "log"}
REF_SUFFIXES = (".md", ".txt", ".log", ".json", ".dts", ".dtsi", ".h", ".c")
FORBIDDEN_KEYS = {"ssid", "bssid", "mac", "mac_address", "bd_addr", "psk",
                  "password", "passphrase", "channel", "tx_power_dbm",
                  "throughput_mbps", "regulatory_domain", "country_code",
                  "rssi_dbm", "roam_threshold_dbm", "ip_address",
                  "scan_results", "connected_ap", "identity",
                  "eap_identity", "certificate", "private_key",
                  "ca_cert_path", "pmk", "gtk"}
SHA_RE = re.compile(r"^[0-9a-f]{64}$")
MAC_RE = re.compile(r"\b(?:[0-9a-fA-F]{2}[:-]){5}[0-9a-fA-F]{2}\b")
IP_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
DOC_IP = ("192.0.2.", "198.51.100.", "203.0.113.")  # RFC 5737
LEAK_RE = re.compile(
    r"(/home/|~/|BEGIN [A-Z ]*PRIVATE KEY|"
    r"(?i:\b(password|passwd|secret|api[_-]?key|access[_-]?token)\b\s*[:=]))")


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
        for ip in IP_RE.findall(obj):
            check(ip.startswith(DOC_IP), f"{where}: ip nao-documentacao")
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
    """Lista de entradas {field,status} cobrindo exatamente `allowed`."""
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


def avaliar(m):
    """-> dict(veredito, motivos); levanta Fail com motivo (sem ecoar segredo)."""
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
    check(pre["lane"] == "w3-73-wifi3", "prerequisite.lane != w3-73-wifi3")
    check(pre["closure_status"] in PREREQ_STATUS,
          "prerequisite.closure_status invalido")
    check_evidence(pre["evidence"], "prerequisite",
                   required=pre["closure_status"] == "complete-offline")
    if any(gate_status[g] == "pass-offline"
           for g in ("G1", "G2", "G3", "G4")):
        # sem o runtime da w3 (que por sua vez exige o fecho da w2) nao
        # ha politica de seguranca/mobildade validada sobre base aberta
        check(pre["closure_status"] == "complete-offline",
              "gate G1-G4 pass sem pre-requisito w3 complete-offline")

    au = m["auth"]
    exact_keys(au, AUTH_KEYS, "auth")
    modes = entries(au["modes"], MODE_KEYS, "mode", AUTH_MODES,
                    MODE_STATUS, "auth.modes")
    check(au["pmf"] in PMF, "auth.pmf invalido")
    check(au["wps"] in WPS, "auth.wps invalido")
    check(au["enterprise_eap"] in EAP, "auth.enterprise_eap invalido")
    check(au["ca_validation"] in CA_VALIDATION, "auth.ca_validation invalida")
    check(au["downgrade_protection"] in DOWNGRADE,
          "auth.downgrade_protection invalida")
    # invariantes de desenho: valem mesmo com todos os gates pendentes
    for mode in LEGACY_MODES:
        check(modes[mode] == "forbidden-design",
              f"modo legado {mode} nao pode sair de forbidden-design")
    check(au["wps"] != "enabled-design",
          "WPS enabled-design reprova sempre nesta lane")
    check(au["enterprise_eap"] != "insecure-design",
          "EAP insecure-design reprova sempre")
    check(au["ca_validation"] != "disabled-design",
          "ca_validation disabled-design reprova sempre")
    check(au["downgrade_protection"] != "disabled-design",
          "downgrade_protection disabled-design reprova sempre")
    for mode in PMF_REQUIRED_MODES:
        if modes[mode] in ("allowed-design", "verified-offline"):
            check(au["pmf"] == "required-design",
                  f"{mode} allowed/verified exige pmf required-design")
    if modes["wpa2-wpa3-transition"] in ("allowed-design",
                                         "verified-offline"):
        # transition e o vetor classico de downgrade: sem PMF ao menos
        # optional e protecao anti-downgrade, nao entra no desenho
        check(au["pmf"] in ("optional-design", "required-design"),
              "transition allowed exige pmf optional/required")
        check(au["downgrade_protection"] == "required-design",
              "transition allowed exige downgrade_protection required")
    for mode in ENTERPRISE_MODES:
        if modes[mode] in ("allowed-design", "verified-offline"):
            check(au["enterprise_eap"] in
                  ("tls-only-design", "ttls-peap-ca-validated-design"),
                  f"{mode} allowed exige EAP seguro decidido")
            check(au["ca_validation"] == "required-design",
                  f"{mode} allowed exige ca_validation required-design")
    for mode, st in modes.items():
        if st == "verified-offline":
            check(gate_status["G1"] == "pass-offline",
                  f"modo {mode} verified-offline sem G1 pass")
    if gate_status["G1"] == "pass-offline":
        for mode in ("wpa2-psk", "wpa3-sae"):
            check(modes[mode] in ("allowed-design", "verified-offline"),
                  f"G1 pass exige {mode} allowed/verified")
        check("verified-offline" in modes.values(),
              "G1 pass sem nenhum modo verified-offline")
        check(au["pmf"] == "required-design", "G1 pass exige pmf required")
        check(au["wps"] == "disabled-design", "G1 pass exige wps disabled")
        check(au["downgrade_protection"] == "required-design",
              "G1 pass exige downgrade_protection required")
        for mode in ENTERPRISE_MODES:
            check(modes[mode] != "unknown",
                  f"G1 pass com {mode} unknown (decidir: forbidden ou allowed)")
    check_evidence(au["evidence"], "auth",
                   required=gate_status["G1"] == "pass-offline")

    cr = m["credentials"]
    exact_keys(cr, CRED_KEYS, "credentials")
    check(cr["supplicant"] in SUPPLICANT, "credentials.supplicant invalido")
    check(cr["manager"] in MANAGER, "credentials.manager invalido")
    check(cr["storage"] in STORAGE, "credentials.storage invalido")
    check(cr["psk_in_manifest"] is False,
          "credentials.psk_in_manifest deve ser false exato")
    check(cr["passphrase_policy"] in PASSPHRASE_POLICY,
          "credentials.passphrase_policy invalida")
    check(cr["cert_storage"] in CERT_STORAGE,
          "credentials.cert_storage invalido")
    check(cr["status"] in SECTION_STATUS, "credentials.status invalido")
    check(cr["storage"] != "plaintext-design",
          "storage plaintext-design reprova sempre")
    check(cr["passphrase_policy"] != "disabled-design",
          "passphrase_policy disabled-design reprova sempre")
    check(cr["cert_storage"] != "insecure-ignore-design",
          "cert_storage insecure-ignore-design reprova sempre")
    if cr["status"] == "verified-offline":
        check(gate_status["G2"] == "pass-offline",
              "credentials verified-offline sem G2 pass")
    if gate_status["G2"] == "pass-offline":
        check(cr["supplicant"] != "unknown",
              "G2 pass com supplicant unknown")
        check(cr["manager"] != "unknown", "G2 pass com manager unknown")
        check(cr["storage"] in ("keyring-design", "encrypted-file-design"),
              "G2 pass exige storage keyring/encrypted-file")
        check(cr["passphrase_policy"] == "required-design",
              "G2 pass exige passphrase_policy required")
        check(cr["cert_storage"] in ("system-ca-design", "user-ca-design"),
              "G2 pass exige cert_storage decidido")
        check(cr["status"] == "verified-offline",
              "G2 pass sem credentials verified-offline")
    check_evidence(cr["evidence"], "credentials",
                   required=cr["status"] == "verified-offline")

    ro = m["roaming"]
    exact_keys(ro, ROAM_KEYS, "roaming")
    for k in ("ft_80211r", "neighbor_80211k", "bss_transition_80211v"):
        check(ro[k] in ROAM_FEATURE, f"roaming.{k} invalido")
    check(ro["roam_trigger"] in ROAM_TRIGGER, "roaming.roam_trigger invalido")
    check(ro["hysteresis"] in HYSTERESIS, "roaming.hysteresis invalida")
    check(ro["pmk_cache"] in PMK_CACHE, "roaming.pmk_cache invalido")
    roam_on = [k for k in ("ft_80211r", "neighbor_80211k",
                           "bss_transition_80211v")
               if ro[k] in ("enabled-design", "verified-offline")]
    if roam_on:
        # roaming sem histerese e ping-pong entre APs; timer-only idem
        check(ro["hysteresis"] == "required-design",
              "roaming enabled exige hysteresis required-design")
        check(ro["roam_trigger"] in ("signal-and-failure-design",
                                     "manual-only-design"),
              "roaming enabled exige roam_trigger decidido (nao timer-only)")
    if ro["ft_80211r"] in ("enabled-design", "verified-offline"):
        check(ro["neighbor_80211k"] in ("enabled-design",
                                        "verified-offline"),
              "802.11r enabled exige 802.11k enabled (lista de vizinhos)")
        check(au["pmf"] == "required-design",
              "802.11r enabled exige pmf required-design")
    if ro["bss_transition_80211v"] in ("enabled-design",
                                       "verified-offline"):
        check(ro["neighbor_80211k"] in ("enabled-design",
                                        "verified-offline"),
              "802.11v enabled exige 802.11k enabled")
    for k in ("ft_80211r", "neighbor_80211k", "bss_transition_80211v"):
        if ro[k] == "verified-offline":
            check(gate_status["G3"] == "pass-offline",
                  f"roaming.{k} verified-offline sem G3 pass")

    bp = m["band_policy"]
    exact_keys(bp, BAND_KEYS, "band_policy")
    bands = entries(bp["bands"], BAND_ENTRY_KEYS, "band", BANDS,
                    ENTRY_STATUS, "band_policy.bands")
    phys = entries(bp["phy"], PHY_ENTRY_KEYS, "phy", PHYS,
                   ENTRY_STATUS, "band_policy.phy")
    check(bp["channel_width"] in CHANNEL_WIDTH,
          "band_policy.channel_width invalida")
    check(bp["dfs_channels"] in DFS_CHANNELS,
          "band_policy.dfs_channels invalido")
    check(bp["band_preference"] in BAND_PREFERENCE,
          "band_policy.band_preference invalida")
    # largura so com PHY/banda que a sustente no desenho: 320 e EHT+6GHz,
    # 160 e HE/EHT; declarar largura sobre PHY unknown e claim inventado
    if bp["channel_width"] == "320-design":
        check(phys["eht"] in ("allowed-design", "verified-offline"),
              "channel_width 320 exige phy eht allowed/verified")
        check(bands["6ghz"] in ("allowed-design", "verified-offline"),
              "channel_width 320 exige banda 6ghz allowed/verified")
    if bp["channel_width"] == "160-design":
        check(phys["he"] in ("allowed-design", "verified-offline")
              or phys["eht"] in ("allowed-design", "verified-offline"),
              "channel_width 160 exige phy he/eht allowed/verified")
    if bp["channel_width"] == "20-40-80-design":
        check(phys["vht"] in ("allowed-design", "verified-offline")
              or phys["he"] in ("allowed-design", "verified-offline")
              or phys["eht"] in ("allowed-design", "verified-offline"),
              "channel_width 80 exige phy vht/he/eht allowed/verified")
    if bp["dfs_channels"] == "enabled-design":
        check(bands["5ghz"] in ("allowed-design", "verified-offline"),
              "dfs_channels enabled exige banda 5ghz allowed/verified")
        check(gate_status["G3"] == "pass-offline",
              "dfs_channels enabled sem G3 pass")
    if bp["band_preference"] == "prefer-5ghz-design":
        check(bands["5ghz"] in ("allowed-design", "verified-offline"),
              "prefer-5ghz exige banda 5ghz allowed/verified")
    if bp["band_preference"] == "prefer-2.4ghz-design":
        check(bands["2.4ghz"] in ("allowed-design", "verified-offline"),
              "prefer-2.4ghz exige banda 2.4ghz allowed/verified")
    for name, st in list(bands.items()) + list(phys.items()):
        if st == "verified-offline":
            check(gate_status["G3"] == "pass-offline",
                  f"banda/phy {name} verified-offline sem G3 pass")
    if gate_status["G3"] == "pass-offline":
        for k in ("ft_80211r", "neighbor_80211k", "bss_transition_80211v"):
            check(ro[k] != "unknown",
                  f"G3 pass com roaming.{k} unknown (decidir)")
        check(ro["roam_trigger"] != "unknown"
              and ro["hysteresis"] != "unknown"
              and ro["pmk_cache"] != "unknown",
              "G3 pass com roaming trigger/hysteresis/pmk_cache unknown")
        for name, st in list(bands.items()) + list(phys.items()):
            check(st != "unknown",
                  f"G3 pass com banda/phy {name} unknown (decidir)")
        check(bp["channel_width"] != "unknown"
              and bp["dfs_channels"] != "unknown"
              and bp["band_preference"] != "unknown",
              "G3 pass com largura/dfs/preferencia unknown")
    check_evidence(ro["evidence"], "roaming",
                   required=gate_status["G3"] == "pass-offline")
    check_evidence(bp["evidence"], "band_policy",
                   required=gate_status["G3"] == "pass-offline")

    sc = m["scan_privacy"]
    exact_keys(sc, SCAN_KEYS, "scan_privacy")
    check(sc["probe_mac_randomization"] in PROBE_RAND,
          "scan_privacy.probe_mac_randomization invalida")
    check(sc["directed_probes"] in DIRECTED_PROBES,
          "scan_privacy.directed_probes invalido")
    check(sc["scan_throttle"] in SCAN_THROTTLE,
          "scan_privacy.scan_throttle invalido")
    check(sc["bssid_pinning"] in BSSID_PINNING,
          "scan_privacy.bssid_pinning invalido")
    check(sc["status"] in SECTION_STATUS, "scan_privacy.status invalido")
    interval = sc["max_scan_interval_s"]
    check(interval is None or (is_int(interval) and 10 <= interval <= 3600),
          "max_scan_interval_s deve ser null ou inteiro 10..3600")
    check(sc["probe_mac_randomization"] != "disabled-design",
          "probe_mac_randomization disabled-design reprova sempre")
    check(sc["directed_probes"] != "unrestricted-design",
          "directed_probes unrestricted-design reprova sempre")
    check(sc["scan_throttle"] != "disabled-design",
          "scan_throttle disabled-design reprova sempre")
    if sc["scan_throttle"] == "required-design":
        check(is_int(interval),
              "scan_throttle required exige max_scan_interval_s inteiro")
    if roam_on:
        check(sc["bssid_pinning"] != "allowed-design",
              "bssid_pinning allowed e incompativel com roaming enabled")
    if sc["status"] == "verified-offline":
        check(gate_status["G4"] == "pass-offline",
              "scan_privacy verified-offline sem G4 pass")
    if gate_status["G4"] == "pass-offline":
        check(sc["probe_mac_randomization"] == "required-design",
              "G4 pass exige probe_mac_randomization required")
        check(sc["directed_probes"] in ("broadcast-only-design",
                                        "hidden-ssid-only-design"),
              "G4 pass exige directed_probes broadcast/hidden-only")
        check(sc["scan_throttle"] == "required-design",
              "G4 pass exige scan_throttle required")
        check(sc["bssid_pinning"] == "forbidden-design",
              "G4 pass exige bssid_pinning forbidden")
        check(sc["status"] == "verified-offline",
              "G4 pass sem scan_privacy verified-offline")
    check_evidence(sc["evidence"], "scan_privacy",
                   required=sc["status"] == "verified-offline")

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
