#!/usr/bin/env python3
"""Checker fail-closed da lane w2-73-wifi2 (closure Wi-Fi gen4m, rodin/MT6899, 7.3).

Aprofunda a w1-73-wifi (etapas 0-7) no eixo que ela deixou aberto:
fecho de modulos do wlan_drv_gen4m_6899, empacotamento do core
cfg80211/mac80211/rfkill/libarc4, configs OS3 pinadas por tamanho,
regulatory.db assinado e ordem topologica de carga (conninfra ->
wmt_chrdev_wifi_connac2 -> gen4m -> bt_drv_6899). Fatos pinados vem do
inventario offline do 6.6.166 (bloco K/T): NAO provam o 7.3 e nao
transferem. Desenho offline NAO-FLASHABLE: nao abre radio, nao carrega
firmware/modulo, nao autoriza flash/reboot/UFS/DL0. Qualquer duvida
reprova: chaves exatas, tipos estritos (bool != int, "false" != False),
variante proibida, tamanho divergente do pin, gate pulado, G5 nunca
passa, score recalculado, vazamento de identidade/segredo. Stdlib.
"""
import json
import re
import sys
from pathlib import Path

LANE = "w2-73-wifi2"
VERDICT = "NAO-FLASHABLE"
FORBIDDEN_ACTIONS = ["flash", "reboot", "ufs-write", "gpt-write",
                     "dl0-playback", "rf-on", "firmware-load"]
TOP_KEYS = {"lane", "kernel_target", "device", "soc", "claimed_verdict",
            "flashable", "authorizes_flash", "executes_hardware",
            "forbidden_actions", "driver", "core_stack", "load_order",
            "firmware", "regdb", "gates", "score"}
DRIVER_KEYS = {"candidate", "status", "wlan_vendor_mediatek", "evidence"}
REGDB_KEYS = {"require_signed_regdb", "regulatory_db_present",
              "regulatory_p7s_present", "source"}
FW_KEYS = {"name", "size_bytes", "sha256", "status"}
GATE_KEYS = {"id", "name", "status", "evidence"}
EVIDENCE_KEYS = {"kind", "ref", "rc", "sha256"}
SCORE_KEYS = {"offline_percent", "hw_percent"}

CANDIDATES = {"wlan_drv_gen4m_6899", "undecided"}
DRIVER_STATUS = {"unknown", "unverified", "verified-offline"}
CORE = ("cfg80211", "mac80211", "rfkill", "libarc4")
CORE_STATE = {"y", "m-packaged", "m-unpackaged", "absent", "unknown"}
CORE_OK = {"y", "m-packaged"}  # m-unpackaged = .ko core fora do pacote (bloco K)
# fecho presente no inventario 6.6.166 (bloco K) + core upstream
MODULES = {
    "pmic_lbat_service", "pmic_lvsys_notify", "mtk_low_battery_throttling",
    "connadp", "connfem", "rps_perf", "ccmni", "ccci_util_lib",
    "ccci_auxadc", "emi-mpu", "smpu", "mtk_mdpm",
    "mtk_dynamic_loading_throttling", "mtk_pbm", "ufs-mediatek-dbg",
    "ccci_md_all", "mddp", "connscp", "wifi_cooling", "conninfra",
    "wmt_chrdev_wifi_connac2", "wlan_drv_gen4m_6899", "bt_drv_6899",
    "scp", "cfg80211", "mac80211", "rfkill", "libarc4", "bluetooth",
}
# variantes de outro SoC/connac presentes no dir: nunca carregar (bloco K)
FORBIDDEN_VARIANTS = {
    "wlan_drv_gen4m_6897", "wlan_drv_gen4m_6985", "wlan_drv_gen4m_6989",
    "wlan_drv_gen4m_6991", "wmt_chrdev_wifi_connac3", "wmt_drv",
}
# precedencia topologica (antes, depois) — bloco K
PRECEDENCE = [
    ("conninfra", "wmt_chrdev_wifi_connac2"),
    ("wmt_chrdev_wifi_connac2", "wlan_drv_gen4m_6899"),
    ("cfg80211", "wlan_drv_gen4m_6899"),
    ("mac80211", "wlan_drv_gen4m_6899"),
    ("rfkill", "cfg80211"),
    ("connscp", "conninfra"),
    ("connfem", "conninfra"),
    ("wlan_drv_gen4m_6899", "bt_drv_6899"),
    ("bluetooth", "bt_drv_6899"),
]
GEN4M_REQUIRES = ("conninfra", "wmt_chrdev_wifi_connac2",
                  "cfg80211", "mac80211", "rfkill")
# configs OS3 pinadas por tamanho (bloco T); wifi.cfg OS4=2334 difere: reprova
PINNED_FW = {"BT_FW.cfg": 999, "connfem.cfg": 0, "conninfra.cfg": 31,
             "wifi.cfg": 2282}
FW_STATUS = {"pinned", "pending"}
REGDB_SOURCE = {"official", "unknown", "vendor-extract"}
GATES = [("G0", "inventory-closure"), ("G1", "core-stack-packaging"),
         ("G2", "driver-variant"), ("G3", "firmware-regdb"),
         ("G4", "load-order-lbat"), ("G5", "flash-authorization")]
GATE_STATUS = {"pass-offline", "pending", "blocked"}
EVIDENCE_KINDS = {"doc", "source", "log"}
REF_SUFFIXES = (".md", ".txt", ".log", ".json", ".dts", ".dtsi", ".h", ".c")
# claim numerico/identidade de RF nao entra em desenho offline
FORBIDDEN_KEYS = {"ssid", "bssid", "mac", "mac_address", "bd_addr", "psk",
                  "password", "channel", "tx_power_dbm", "throughput_mbps",
                  "regulatory_domain", "rssi_dbm", "ip_address"}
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

    drv = m["driver"]
    exact_keys(drv, DRIVER_KEYS, "driver")
    check(drv["candidate"] in CANDIDATES, "driver.candidate desconhecido")
    check(drv["status"] in DRIVER_STATUS, "driver.status invalido")
    check(isinstance(drv["wlan_vendor_mediatek"], bool),
          "driver.wlan_vendor_mediatek nao-bool")
    if drv["candidate"] == "wlan_drv_gen4m_6899":
        # gen4m e device-module externo: WLAN_VENDOR_MEDIATEK=n (bloco K)
        check(drv["wlan_vendor_mediatek"] is False,
              "gen4m externo exige wlan_vendor_mediatek=false")
    if drv["status"] == "verified-offline":
        check(drv["candidate"] != "undecided",
              "verified-offline sem candidato")
        check(gate_status["G2"] == "pass-offline",
              "driver verificado sem G2 pass")
    check_evidence(drv["evidence"], "driver",
                   required=drv["status"] == "verified-offline")

    core = m["core_stack"]
    exact_keys(core, set(CORE), "core_stack")
    for k in CORE:
        check(core[k] in CORE_STATE, f"core_stack.{k} estado invalido")
    if gate_status["G1"] == "pass-offline":
        # cfg80211/mac80211/rfkill/libarc4 =m sem .ko empacotado nao resolve
        for k in CORE:
            check(core[k] in CORE_OK,
                  f"G1 pass mas core_stack.{k}={core[k]} (nao empacotado)")

    order = m["load_order"]
    check(isinstance(order, list) and order
          and all(isinstance(x, str) for x in order),
          "load_order invalida")
    check(len(order) == len(set(order)), "load_order com duplicado")
    for mod in order:
        check(mod not in FORBIDDEN_VARIANTS,
              f"variante proibida na ordem: {mod}")
        check(mod in MODULES, f"modulo fora do fecho conhecido: {mod}")
    pos = {mod: i for i, mod in enumerate(order)}
    for antes, depois in PRECEDENCE:
        if antes in pos and depois in pos:
            check(pos[antes] < pos[depois],
                  f"ordem topologica violada: {antes} deve vir antes de {depois}")
    if "wlan_drv_gen4m_6899" in pos:
        for req in GEN4M_REQUIRES:
            check(req in pos, f"gen4m na ordem sem {req} antes")
        check(drv["candidate"] == "wlan_drv_gen4m_6899",
              "gen4m na ordem mas candidato divergente")
    if gate_status["G4"] == "pass-offline":
        check("pmic_lbat_service" in pos,
              "G4 pass sem pmic_lbat_service (gate LBAT) na ordem")
        check(pos.get("pmic_lbat_service", 10**9)
              < pos.get("wlan_drv_gen4m_6899", 10**9),
              "LBAT deve preceder o gen4m")

    fw = m["firmware"]
    check(isinstance(fw, list), "firmware nao-lista")
    names = []
    for e in fw:
        exact_keys(e, FW_KEYS, "firmware[]")
        names.append(e["name"])
    check(len(names) == len(set(names)), "firmware duplicado")
    check(set(names) == set(PINNED_FW) | {"WIFI_RAM_CODE"},
          "firmware: conjunto divergente do pin (4 configs + WIFI_RAM_CODE)")
    for e in fw:
        if e["name"] == "WIFI_RAM_CODE":
            # ausente em vendor/odm: caminho EMI (bloco K/T); presente = claim falso
            check(e["status"] == "absent-emi" and e["size_bytes"] is None
                  and e["sha256"] is None,
                  "WIFI_RAM_CODE deve ser absent-emi sem tamanho/sha")
            continue
        check(e["status"] in FW_STATUS, f"{e['name']}: status invalido")
        check(is_int(e["size_bytes"])
              and e["size_bytes"] == PINNED_FW[e["name"]],
              f"{e['name']}: tamanho divergente do pin OS3 "
              f"({PINNED_FW[e['name']]} B)")
        check(e["sha256"] is None
              or (isinstance(e["sha256"], str) and SHA_RE.match(e["sha256"])),
              f"{e['name']}: sha256 invalido")
        if e["status"] == "pinned":
            check(e["sha256"] is not None,
                  f"{e['name']}: pinned sem sha256")
    if gate_status["G3"] == "pass-offline":
        for e in fw:
            if e["name"] in PINNED_FW:
                check(e["status"] == "pinned",
                      f"G3 pass mas {e['name']} nao-pinned")

    reg = m["regdb"]
    exact_keys(reg, REGDB_KEYS, "regdb")
    for k in ("require_signed_regdb", "regulatory_db_present",
              "regulatory_p7s_present"):
        check(isinstance(reg[k], bool), f"regdb.{k} nao-bool")
    check(reg["source"] in REGDB_SOURCE, "regdb.source invalido")
    if reg["regulatory_db_present"]:
        check(reg["regulatory_p7s_present"],
              "regulatory.db sem .p7s (assinatura ausente)")
        check(reg["source"] == "official",
              "regulatory.db presente exige fonte oficial")
    if gate_status["G3"] == "pass-offline" and reg["require_signed_regdb"]:
        check(reg["regulatory_db_present"] and reg["regulatory_p7s_present"],
              "G3 pass com REQUIRE_SIGNED_REGDB sem db+p7s oficiais")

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
