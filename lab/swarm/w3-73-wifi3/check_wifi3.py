#!/usr/bin/env python3
"""Checker fail-closed da lane w3-73-wifi3 (ciclo de vida Wi-Fi, rodin/MT6899, 7.3).

Eixo novo apos a w1 (etapas 0-7) e a w2 (fecho gen4m/core/firmware/regdb):
contrato de runtime *desenhado* offline -- maquina de estados da interface,
coexistencia BT/Wi-Fi, suspend/resume/WoWLAN, modos de interface/regulatorio
e recuperacao pos-crash de firmware com observabilidade redigida. Nada aqui
foi executado: estado atual so pode ser sem RF (absent/probed-off/
rfkill-blocked), scan/connect sao estados de desenho, nao claims. A lane
depende do fecho da w2: gate de runtime so passa com o pre-requisito
complete-offline, e mesmo o desenho completo sintetico continua
NAO-FLASHABLE, authorizes=false, hw_percent=0. Qualquer duvida reprova:
chaves exatas, tipos estritos (bool != int, "false" != False), transicao
fora do conjunto exato, resume direto p/ connected, AP sem DFS/regdb,
monitor ligado, retry infinito, log sem redacao, identidade/segredo. Stdlib.
"""
import json
import re
import sys
from pathlib import Path

LANE = "w3-73-wifi3"
VERDICT = "NAO-FLASHABLE"
FORBIDDEN_ACTIONS = ["flash", "reboot", "ufs-write", "gpt-write",
                     "dl0-playback", "rf-on", "firmware-load", "scan",
                     "connect"]
TOP_KEYS = {"lane", "kernel_target", "device", "soc", "claimed_verdict",
            "flashable", "authorizes_flash", "executes_hardware",
            "forbidden_actions", "prerequisite", "lifecycle", "interfaces",
            "coexistence", "power", "regulatory", "recovery",
            "observability", "gates", "score"}
PREREQ_KEYS = {"lane", "closure_status", "evidence"}
LIFECYCLE_KEYS = {"current_state", "transitions", "evidence"}
TRANSITION_KEYS = {"from", "to", "trigger", "guard"}
INTERFACE_KEYS = {"name", "role", "mode", "status"}
COEX_KEYS = {"bt_driver", "shared_antenna", "arbitration", "status",
             "evidence"}
POWER_KEYS = {"suspend_policy", "wowlan", "wake_sources", "runtime_pm",
              "evidence"}
REG_KEYS = {"country_status", "dfs", "mac_randomization", "evidence"}
RECOVERY_KEYS = {"fw_crash_action", "max_attempts", "coredump", "status",
                 "evidence"}
OBS_KEYS = {"redact_ssid", "redact_mac", "redact_psk", "log_level"}
GATE_KEYS = {"id", "name", "status", "evidence"}
EVIDENCE_KEYS = {"kind", "ref", "rc", "sha256"}
SCORE_KEYS = {"offline_percent", "hw_percent"}

PREREQ_STATUS = {"blocked-core", "pending", "complete-offline"}
STATES = {"absent", "probed-off", "rfkill-blocked", "idle-down", "idle-up",
          "scanning", "associating", "connected", "suspended", "recovering",
          "failed-closed"}
# offline/HW0: estado atual com RF e claim impossivel nesta lane
CURRENT_OK = {"absent", "probed-off", "rfkill-blocked"}
# conjunto EXATO de transicoes do desenho: faltar ou sobrar reprova.
# Invariantes embutidos: connected so via associating; resume cai em
# idle-down (reassociar, nunca voltar direto a connected); recovering
# nunca volta a connected; failed-closed so sai por remove.
TRANSITIONS = {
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
}
# interfaces do desenho: station e a unica role primaria; ap/monitor/
# ibss/mesh/p2p nascem unknown ou disabled-design, nunca assumidos
INTERFACES = {("wlan0", "station", "managed"),
              ("wlan1", "ap", "ap"),
              ("mon0", "monitor", "monitor"),
              ("p2p0", "p2p", "p2p")}
IFACE_STATUS = {"unknown", "disabled-design", "enabled-design",
                "verified-offline"}
COEX_SHARED = {"unknown", "shared", "separate"}
COEX_ARB = {"unknown", "required", "not-needed"}
SECTION_STATUS = {"unknown", "unverified", "verified-offline"}
SUSPEND_POLICY = {"undecided", "disconnect-on-suspend",
                  "keep-connected-wowlan"}
WOWLAN = {"unknown", "disabled-design", "enabled-design"}
WAKE_SOURCES = {"magic-packet", "disconnect", "gtk-rekey", "rfkill"}
RUNTIME_PM = {"unknown", "disabled-design", "enabled-design"}
COUNTRY_STATUS = {"unknown", "official-regdb"}
DFS = {"unknown", "disabled-design", "enabled-design"}
MAC_RAND = {"unknown", "required-design"}
CRASH_ACTION = {"undecided", "fail-closed", "auto-reload"}
COREDUMP = {"unknown", "disabled-design", "redacted-design"}
LOG_LEVEL = {"unknown", "info-redacted", "debug-redacted"}
GATES = [("G0", "lifecycle-inventory"), ("G1", "state-machine"),
         ("G2", "coexistence-power"), ("G3", "regulatory-interface"),
         ("G4", "recovery-observability"),
         ("G5", "flash-authorization")]
GATE_STATUS = {"pass-offline", "pending", "blocked"}
EVIDENCE_KINDS = {"doc", "source", "log"}
REF_SUFFIXES = (".md", ".txt", ".log", ".json", ".dts", ".dtsi", ".h", ".c")
FORBIDDEN_KEYS = {"ssid", "bssid", "mac", "mac_address", "bd_addr", "psk",
                  "password", "channel", "tx_power_dbm", "throughput_mbps",
                  "regulatory_domain", "country_code", "rssi_dbm",
                  "ip_address", "scan_results", "connected_ap"}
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
    check(pre["lane"] == "w2-73-wifi2", "prerequisite.lane != w2-73-wifi2")
    check(pre["closure_status"] in PREREQ_STATUS,
          "prerequisite.closure_status invalido")
    check_evidence(pre["evidence"], "prerequisite",
                   required=pre["closure_status"] == "complete-offline")
    runtime_pass = [g for g in ("G1", "G2", "G3", "G4")
                    if gate_status[g] == "pass-offline"]
    if runtime_pass:
        # sem o fecho da w2 (core empacotado/driver/fw/regdb) nao ha
        # contrato de runtime validado: desenho sobre base aberta reprova
        check(pre["closure_status"] == "complete-offline",
              "gate de runtime pass sem fecho w2 complete-offline")

    lc = m["lifecycle"]
    exact_keys(lc, LIFECYCLE_KEYS, "lifecycle")
    check(lc["current_state"] in CURRENT_OK,
          "lifecycle.current_state com RF e claim impossivel offline")
    trs = lc["transitions"]
    check(isinstance(trs, list) and trs, "lifecycle.transitions invalida")
    seen = []
    for t in trs:
        exact_keys(t, TRANSITION_KEYS, "transitions[]")
        check(t["from"] in STATES and t["to"] in STATES,
              "transicao com estado desconhecido")
        check(t["from"] != t["to"], "transicao self-loop proibida")
        seen.append((t["from"], t["to"], t["trigger"], t["guard"]))
    check(len(seen) == len(set(seen)), "transicao duplicada")
    check(set(seen) == TRANSITIONS,
          "transicoes divergem do conjunto exato do desenho "
          f"(faltam {sorted(TRANSITIONS - set(seen))[:2]} "
          f"sobram {sorted(set(seen) - TRANSITIONS)[:2]})")
    check_evidence(lc["evidence"], "lifecycle",
                   required=gate_status["G1"] == "pass-offline")

    ifs = m["interfaces"]
    check(isinstance(ifs, list), "interfaces nao-lista")
    tuples = []
    by_role = {}
    for e in ifs:
        exact_keys(e, INTERFACE_KEYS, "interfaces[]")
        check(e["status"] in IFACE_STATUS, "interfaces[].status invalido")
        tuples.append((e["name"], e["role"], e["mode"]))
        by_role[e["role"]] = e["status"]
    check(len(tuples) == len(set(tuples)), "interface duplicada")
    check(set(tuples) == INTERFACES,
          "interfaces divergem do desenho (wlan0/wlan1/mon0/p2p0)")
    # monitor/promiscuo ligado nao entra em desenho offline (privacidade)
    check(by_role["monitor"] in ("unknown", "disabled-design"),
          "monitor nao pode estar enabled/verified nesta lane")
    if by_role["station"] == "verified-offline":
        check(gate_status["G3"] == "pass-offline",
              "station verified-offline sem G3 pass")

    co = m["coexistence"]
    exact_keys(co, COEX_KEYS, "coexistence")
    check(co["bt_driver"] == "bt_drv_6899", "coexistence.bt_driver divergente")
    check(co["shared_antenna"] in COEX_SHARED, "shared_antenna invalido")
    check(co["arbitration"] in COEX_ARB, "arbitration invalido")
    check(co["status"] in SECTION_STATUS, "coexistence.status invalido")
    if co["shared_antenna"] == "shared":
        check(co["arbitration"] == "required",
              "antena compartilhada exige arbitration=required")
    if co["status"] == "verified-offline":
        check(co["shared_antenna"] != "unknown"
              and co["arbitration"] != "unknown",
              "coexistencia verified com unknown")
    check_evidence(co["evidence"], "coexistence",
                   required=co["status"] == "verified-offline")

    pw = m["power"]
    exact_keys(pw, POWER_KEYS, "power")
    check(pw["suspend_policy"] in SUSPEND_POLICY, "suspend_policy invalida")
    check(pw["wowlan"] in WOWLAN, "wowlan invalido")
    check(pw["runtime_pm"] in RUNTIME_PM, "runtime_pm invalido")
    ws = pw["wake_sources"]
    check(isinstance(ws, list) and all(isinstance(x, str) for x in ws),
          "wake_sources invalida")
    check(len(ws) == len(set(ws)), "wake_source duplicada")
    for x in ws:
        check(x in WAKE_SOURCES, f"wake_source desconhecida: {x}")
    if pw["wowlan"] == "enabled-design":
        check(pw["suspend_policy"] == "keep-connected-wowlan",
              "wowlan enabled exige keep-connected-wowlan")
        check(bool(ws), "wowlan enabled sem wake_source")
        check(gate_status["G2"] == "pass-offline",
              "wowlan enabled sem G2 pass")
    if pw["suspend_policy"] == "keep-connected-wowlan":
        check(pw["wowlan"] == "enabled-design",
              "keep-connected sem wowlan enabled e incoerente")
    if gate_status["G2"] == "pass-offline":
        check(co["status"] == "verified-offline",
              "G2 pass sem coexistencia verified-offline")
        check(pw["suspend_policy"] != "undecided"
              and pw["wowlan"] != "unknown"
              and pw["runtime_pm"] != "unknown",
              "G2 pass com power unknown/undecided")
    check_evidence(pw["evidence"], "power",
                   required=gate_status["G2"] == "pass-offline")

    rg = m["regulatory"]
    exact_keys(rg, REG_KEYS, "regulatory")
    check(rg["country_status"] in COUNTRY_STATUS, "country_status invalido")
    check(rg["dfs"] in DFS, "dfs invalido")
    check(rg["mac_randomization"] in MAC_RAND, "mac_randomization invalida")
    if by_role["ap"] in ("enabled-design", "verified-offline"):
        # AP sem dominio regulatorio oficial + decisao DFS e claim de RF
        check(rg["country_status"] == "official-regdb",
              "AP enabled sem country_status official-regdb")
        check(rg["dfs"] != "unknown", "AP enabled com dfs unknown")
        check(gate_status["G3"] == "pass-offline", "AP enabled sem G3 pass")
    if gate_status["G3"] == "pass-offline":
        check(rg["country_status"] == "official-regdb",
              "G3 pass sem regdb oficial")
        check(rg["dfs"] != "unknown"
              and rg["mac_randomization"] == "required-design",
              "G3 pass com dfs/mac_randomization nao decididos")
        check(by_role["station"] == "verified-offline",
              "G3 pass sem station verified-offline")
        for role in ("ap", "p2p"):
            check(by_role[role] != "unknown",
                  f"G3 pass com {role} unknown (decidir: disabled ou verified)")
    check_evidence(rg["evidence"], "regulatory",
                   required=gate_status["G3"] == "pass-offline")

    rc = m["recovery"]
    exact_keys(rc, RECOVERY_KEYS, "recovery")
    check(rc["fw_crash_action"] in CRASH_ACTION, "fw_crash_action invalida")
    check(rc["coredump"] in COREDUMP, "coredump invalido")
    check(rc["status"] in SECTION_STATUS, "recovery.status invalido")
    ma = rc["max_attempts"]
    check(ma is None or (is_int(ma) and 0 <= ma <= 3),
          "max_attempts deve ser null ou inteiro 0..3 (retry infinito reprova)")
    if rc["fw_crash_action"] == "auto-reload":
        check(is_int(ma) and ma >= 1,
              "auto-reload exige max_attempts limitado >=1")
    if rc["status"] == "verified-offline":
        check(rc["fw_crash_action"] != "undecided"
              and rc["coredump"] != "unknown" and ma is not None,
              "recovery verified com campo undecided/unknown/null")
    check_evidence(rc["evidence"], "recovery",
                   required=rc["status"] == "verified-offline")

    ob = m["observability"]
    exact_keys(ob, OBS_KEYS, "observability")
    for k in ("redact_ssid", "redact_mac", "redact_psk"):
        # redacao e invariante, nao opcao: log com identidade reprova sempre
        check(ob[k] is True, f"observability.{k} deve ser true exato")
    check(ob["log_level"] in LOG_LEVEL, "log_level invalido")
    if gate_status["G4"] == "pass-offline":
        check(rc["status"] == "verified-offline",
              "G4 pass sem recovery verified-offline")
        check(ob["log_level"] != "unknown", "G4 pass com log_level unknown")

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
