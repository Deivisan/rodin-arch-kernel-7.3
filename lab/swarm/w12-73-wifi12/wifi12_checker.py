#!/usr/bin/env python3
"""w12-73-wifi12: desenho cfg80211, canais/regdom null (rodin/MT6899, 7.3).

NAO-FLASHABLE, HW=0, authorizes=false. Offline apenas: nenhum scan,
connect, set regdom/canal/tx-power, carga de modulo/firmware, RF,
flash, reboot ou UFS. Canal, frequencia, potencia e regdom reais
NUNCA entram no manifesto: os campos existem e valem null ate
inventario offline provado + janela HW autorizada. Fechar o desenho
(G1-G4 pass sintetico) nao inventa canal nem pais.
"""
import copy, json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SHA = re.compile(r"^[0-9a-f]{64}$")
OPS = ["scan","connect","disconnect","auth","assoc","deauth","disassoc",
       "set_wiphy_params","set_tx_power","get_station","dump_survey",
       "remain_on_channel","mgmt_tx","start_ap","join_ibss","join_mesh"]
FORBIDDEN_OPS = {"start_ap","join_ibss","join_mesh"}  # station-only no desenho
BANDS = ["band-2ghz","band-5ghz","band-6ghz"]
IFACES = ["managed","ap","adhoc","mesh","monitor","p2p-client","p2p-go"]
FORBIDDEN_IFACES = {"ap","adhoc","mesh","monitor","p2p-go"}
STATUS = {"unknown","enabled-design","disabled-design","verified","forbidden-design"}
DECIDED = STATUS - {"unknown"}
LOCKS = {"rf-on","scan","connect","regdom-set","channel-set","tx-power-set",
         "module-load","firmware-load","flash","reboot","ufs-write"}
# identidade/segredo: presenca reprova sem ecoar valor (null tambem: campo nao existe)
FORBIDDEN_KEYS = {"ssid","bssid","mac","mac_address","station_address","psk",
                  "password","permanent_addr","calibration","efuse","country_name"}
TOP = {"schema","kernel","device","soc","flashable","authorizes","executes",
       "verdict","hw_percent","offline_percent","locks","prerequisite",
       "gates","cfg80211","bands","regdom","interfaces"}
GATES = ["G0","G1","G2","G3","G4","G5"]

def is_int(v): return type(v) is int  # bool != int

def evidence_ok(ev):
    return (isinstance(ev, dict) and set(ev) == {"rc","sha256","ref"}
            and is_int(ev["rc"]) and ev["rc"] == 0
            and isinstance(ev["sha256"], str) and SHA.match(ev["sha256"]) is not None
            and isinstance(ev["ref"], str) and ev["ref"]
            and not ev["ref"].startswith(("/", "~")) and ".." not in ev["ref"].split("/")
            and "://" not in ev["ref"])

def scan_forbidden(obj, errs, path=""):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in FORBIDDEN_KEYS:
                errs.append(f"chave proibida em {path or '.'}: {k} (valor omitido)")
            scan_forbidden(v, errs, f"{path}/{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj): scan_forbidden(v, errs, f"{path}[{i}]")

def exact_items(items, expected, errs, label):
    """Lista de {name,status} com conjunto exato, sem dup/inventado/ausente."""
    out = {}
    if not isinstance(items, list):
        errs.append(f"{label}: nao e lista"); return out
    for it in items:
        if not isinstance(it, dict) or set(it) != {"name","status"}:
            errs.append(f"{label}: item malformado"); continue
        if it["name"] in out: errs.append(f"{label}: duplicado {it['name']}")
        if it["status"] not in STATUS: errs.append(f"{label}: status invalido {it['name']}")
        out[it["name"]] = it["status"]
    if set(out) != set(expected):
        errs.append(f"{label}: conjunto != exato (ausente/inventado)")
    return out

def section(m, name, keys, errs):
    s = m.get(name)
    if not isinstance(s, dict) or set(s) != keys:
        errs.append(f"{name}: chaves != exatas"); return {}
    return s

def null_field(s, key, errs, label):
    if s.get(key) is not None:
        errs.append(f"{label}.{key}: deve ser null (valor omitido)")

def check(m):
    errs = []
    if not isinstance(m, dict): return ["manifesto nao e objeto"]
    scan_forbidden(m, errs)
    if set(m) != TOP: errs.append("chaves top-level != exatas")
    if m.get("schema") != "w12-73-wifi12/v1": errs.append("schema invalido")
    if m.get("kernel") != "7.3": errs.append("kernel != 7.3")
    if m.get("device") != "rodin" or m.get("soc") != "mt6899": errs.append("device/soc invalido")
    for k in ("flashable","authorizes","executes"):
        if m.get(k) is not False: errs.append(f"{k} deve ser false exato")
    if m.get("verdict") != "NAO-FLASHABLE": errs.append("verdict != NAO-FLASHABLE")
    if not is_int(m.get("hw_percent")) or m.get("hw_percent") != 0:
        errs.append("hw_percent deve ser int 0")
    locks = m.get("locks")
    if not isinstance(locks, list) or not LOCKS <= set(locks) or len(locks) != len(set(locks)):
        errs.append("locks: trava obrigatoria ausente/duplicada")

    # prerequisito: fecho w6 (cadeia w1..w6) p/ qualquer G1-G4 pass
    pre = m.get("prerequisite")
    pre_complete = False
    if not isinstance(pre, dict) or set(pre) != {"lane","closure_status","evidence"}:
        errs.append("prerequisite malformado")
    else:
        if pre["lane"] != "w6-73-wifi6": errs.append("prerequisite.lane != w6-73-wifi6")
        if pre["closure_status"] not in {"blocked-l3","complete-offline"}:
            errs.append("prerequisite.closure_status invalido")
        if pre["closure_status"] == "complete-offline":
            if not evidence_ok(pre["evidence"]): errs.append("prerequisite sem evidencia valida")
            else: pre_complete = True
        elif pre["evidence"] is not None:
            errs.append("prerequisite bloqueado com evidencia (claim solto)")

    gates = m.get("gates")
    gstat = {}
    if not isinstance(gates, dict) or set(gates) != set(GATES):
        errs.append("gates != G0..G5")
    else:
        seen_nonpass = False
        for g in GATES:
            gv = gates[g]
            if not isinstance(gv, dict) or set(gv) != {"status","evidence"}:
                errs.append(f"{g} malformado"); continue
            st = gv["status"]; gstat[g] = st
            if st not in {"pass","pending","blocked"}: errs.append(f"{g} status invalido")
            if st == "pass":
                if seen_nonpass: errs.append(f"{g} pass apos pending/blocked (gate pulado)")
                if not evidence_ok(gv["evidence"]): errs.append(f"{g} pass sem evidencia rc=0/sha/ref")
                if g == "G5": errs.append("G5 nunca passa offline")
                if g in {"G1","G2","G3","G4"} and not pre_complete:
                    errs.append(f"{g} pass sem fecho w6 complete-offline")
            else:
                seen_nonpass = True
                if gv["evidence"] is not None: errs.append(f"{g} nao-pass com evidencia")
    passes = sum(1 for g in GATES[:5] if gstat.get(g) == "pass")
    if not is_int(m.get("offline_percent")) or m.get("offline_percent") != passes * 20:
        errs.append("offline_percent != recalculado de G0-G4")

    # G1 cfg80211 ops
    c = section(m, "cfg80211",
        {"ops","wiphy_name","scan_privacy","rfkill_policy","mgmt_tx_policy",
         "remain_on_channel_policy","survey_redaction"}, errs)
    ops = exact_items(c.get("ops"), OPS, errs, "cfg80211.ops") if c else {}
    if c:
        null_field(c, "wiphy_name", errs, "cfg80211")  # nome real nao se afirma
        for op in FORBIDDEN_OPS:
            if ops.get(op) != "forbidden-design":
                errs.append(f"op {op} so pode ser forbidden-design (station-only)")
        if c["scan_privacy"] not in {"unknown","required","disabled-design"}:
            errs.append("scan_privacy invalido")
        if c["scan_privacy"] == "disabled-design": errs.append("scan_privacy disabled reprova sempre")
        if ops.get("scan") in {"enabled-design","verified"} and c["scan_privacy"] != "required":
            errs.append("scan enabled exige scan_privacy=required")
        if c["rfkill_policy"] not in {"unknown","required","disabled-design"}:
            errs.append("rfkill_policy invalido")
        if c["rfkill_policy"] == "disabled-design": errs.append("rfkill disabled reprova sempre")
        if c["mgmt_tx_policy"] not in {"unknown","bounded-required","unrestricted-design"}:
            errs.append("mgmt_tx_policy invalido")
        if c["mgmt_tx_policy"] == "unrestricted-design": errs.append("mgmt_tx irrestrito reprova sempre")
        if ops.get("mgmt_tx") in {"enabled-design","verified"} and c["mgmt_tx_policy"] != "bounded-required":
            errs.append("mgmt_tx enabled exige bounded-required")
        if c["remain_on_channel_policy"] not in {"unknown","bounded-required","unbounded-design"}:
            errs.append("remain_on_channel_policy invalido")
        if c["remain_on_channel_policy"] == "unbounded-design":
            errs.append("remain_on_channel unbounded reprova sempre")
        if ops.get("remain_on_channel") in {"enabled-design","verified"} \
                and c["remain_on_channel_policy"] != "bounded-required":
            errs.append("remain_on_channel enabled exige bounded-required")
        if c["survey_redaction"] is not True: errs.append("survey_redaction deve ser true exato")
        if "verified" in ops.values() and gstat.get("G1") != "pass":
            errs.append("op verified sem G1 pass")
        if gstat.get("G1") == "pass":
            if any(ops.get(o) not in DECIDED for o in OPS): errs.append("G1 pass com op unknown")
            for o in ("scan","connect","disconnect"):
                if ops.get(o) not in {"enabled-design","verified"}:
                    errs.append(f"G1 pass exige {o} enabled/verified")
            if "verified" not in ops.values(): errs.append("G1 pass sem op verified")
            if c["scan_privacy"] != "required" or c["rfkill_policy"] != "required":
                errs.append("G1 pass exige scan_privacy+rfkill required")

    # G2 bandas/canais: canais SEMPRE null nesta lane
    b = section(m, "bands",
        {"bands","channels","channel_list","center_freq_mhz","bandwidth_mhz",
         "tx_power_dbm","dfs_policy","cac_policy","channel_switch_policy"}, errs)
    bands = exact_items(b.get("bands"), BANDS, errs, "bands.bands") if b else {}
    if b:
        for k in ("channels","channel_list","center_freq_mhz","bandwidth_mhz","tx_power_dbm"):
            null_field(b, k, errs, "bands")
        if b["dfs_policy"] not in {"unknown","required","disabled-design"}: errs.append("dfs_policy invalido")
        if b["dfs_policy"] == "disabled-design": errs.append("dfs disabled reprova sempre")
        if b["cac_policy"] not in {"unknown","required","skip-design"}: errs.append("cac_policy invalido")
        if b["cac_policy"] == "skip-design": errs.append("cac skip reprova sempre")
        if bands.get("band-5ghz") in {"enabled-design","verified"} and b["dfs_policy"] != "required":
            errs.append("5GHz enabled exige dfs_policy=required (canal segue null)")
        if b["channel_switch_policy"] not in {"unknown","forbidden-design","allowed-design"}:
            errs.append("channel_switch_policy invalido")
        if b["channel_switch_policy"] == "allowed-design":
            errs.append("channel_switch allowed reprova (station nao anuncia CSA)")
        if "verified" in bands.values() and gstat.get("G2") != "pass":
            errs.append("banda verified sem G2 pass")
        if gstat.get("G2") == "pass":
            if any(bands.get(x) not in DECIDED for x in BANDS): errs.append("G2 pass com banda unknown")
            if bands.get("band-2ghz") not in {"enabled-design","verified"}:
                errs.append("G2 pass exige band-2ghz enabled/verified")
            if "verified" not in bands.values(): errs.append("G2 pass sem banda verified")
            if b["dfs_policy"] != "required" or b["cac_policy"] != "required":
                errs.append("G2 pass exige dfs+cac required")
            if b["channel_switch_policy"] != "forbidden-design":
                errs.append("G2 pass exige channel_switch forbidden-design")

    # G3 regdom: regdom/pais/dfs_region SEMPRE null nesta lane
    r = section(m, "regdom",
        {"regdom","country_code","alpha2","dfs_region","regdom_source",
         "hint_policy","custom_regdom","regdb_signature","reg_change_policy",
         "fallback_policy"}, errs)
    if r:
        for k in ("regdom","country_code","alpha2","dfs_region"):
            null_field(r, k, errs, "regdom")
        if r["regdom_source"] not in {"unknown","kernel-regdb","userspace-hint","manual-country-design"}:
            errs.append("regdom_source invalido")
        if r["regdom_source"] == "manual-country-design":
            errs.append("regdom manual reprova sempre (pais nao se digita no manifesto)")
        if r["hint_policy"] not in {"unknown","fail-closed-required","trust-any-design"}:
            errs.append("hint_policy invalido")
        if r["hint_policy"] == "trust-any-design": errs.append("hint trust-any reprova sempre")
        if r["regdom_source"] == "userspace-hint" and r["hint_policy"] != "fail-closed-required":
            errs.append("userspace-hint exige hint fail-closed-required")
        if r["custom_regdom"] != "forbidden-design":
            errs.append("custom_regdom so pode ser forbidden-design")
        if r["regdb_signature"] not in {"unknown","required","disabled-design"}:
            errs.append("regdb_signature invalido")
        if r["regdb_signature"] == "disabled-design": errs.append("regdb sem assinatura reprova sempre")
        if r["regdom_source"] == "kernel-regdb" and r["regdb_signature"] != "required":
            errs.append("kernel-regdb exige assinatura required")
        if r["reg_change_policy"] not in {"unknown","apply-fail-closed-required","ignore-design"}:
            errs.append("reg_change_policy invalido")
        if r["reg_change_policy"] == "ignore-design": errs.append("ignorar reg-change reprova sempre")
        if r["fallback_policy"] not in {"unknown","world-restrictive-required","permissive-design"}:
            errs.append("fallback_policy invalido")
        if r["fallback_policy"] == "permissive-design": errs.append("fallback permissivo reprova sempre")
        if bands.get("band-6ghz") in {"enabled-design","verified"} and (
                r["regdom_source"] == "unknown" or r["fallback_policy"] != "world-restrictive-required"):
            errs.append("6GHz enabled exige fonte regdom decidida + fallback restritivo (regdom segue null)")
        if gstat.get("G3") == "pass":
            if r["regdom_source"] not in {"kernel-regdb","userspace-hint"}:
                errs.append("G3 pass exige fonte regdom decidida")
            if r["hint_policy"] != "fail-closed-required": errs.append("G3 pass exige hint fail-closed")
            if r["regdb_signature"] != "required": errs.append("G3 pass exige regdb_signature required")
            if r["reg_change_policy"] != "apply-fail-closed-required":
                errs.append("G3 pass exige reg_change apply-fail-closed")
            if r["fallback_policy"] != "world-restrictive-required":
                errs.append("G3 pass exige fallback world-restrictive")

    # G4 interfaces nl80211
    i = section(m, "interfaces",
        {"types","interface_name","virtual_interface_limit","mac_randomization",
         "reg_change_event","scan_result_redaction"}, errs)
    ifaces = exact_items(i.get("types"), IFACES, errs, "interfaces.types") if i else {}
    if i:
        null_field(i, "interface_name", errs, "interfaces")
        for t in FORBIDDEN_IFACES:
            if ifaces.get(t) != "forbidden-design":
                errs.append(f"interface {t} so pode ser forbidden-design")
        lim = i["virtual_interface_limit"]
        if lim is not None and (not is_int(lim) or not 1 <= lim <= 4):
            errs.append("virtual_interface_limit null ou int 1..4")
        if lim is not None and ifaces.get("managed") not in {"enabled-design","verified"}:
            errs.append("limite VIF sem managed enabled (claim solto)")
        if i["mac_randomization"] not in {"unknown","required","disabled-design"}:
            errs.append("mac_randomization invalido")
        if i["mac_randomization"] == "disabled-design":
            errs.append("mac_randomization disabled reprova sempre")
        if ifaces.get("managed") in {"enabled-design","verified"} and i["mac_randomization"] != "required":
            errs.append("managed enabled exige mac_randomization=required")
        if i["reg_change_event"] not in {"unknown","handled-required","ignored-design"}:
            errs.append("reg_change_event invalido")
        if i["reg_change_event"] == "ignored-design": errs.append("evento reg-change ignorado reprova sempre")
        if i["scan_result_redaction"] is not True:
            errs.append("scan_result_redaction deve ser true exato")
        if "verified" in ifaces.values() and gstat.get("G4") != "pass":
            errs.append("interface verified sem G4 pass")
        if gstat.get("G4") == "pass":
            if any(ifaces.get(t) not in DECIDED for t in IFACES): errs.append("G4 pass com tipo unknown")
            if ifaces.get("managed") not in {"enabled-design","verified"}:
                errs.append("G4 pass exige managed enabled/verified")
            if "verified" not in ifaces.values(): errs.append("G4 pass sem tipo verified")
            if not is_int(lim): errs.append("G4 pass exige virtual_interface_limit inteiro")
            if i["mac_randomization"] != "required" or i["reg_change_event"] != "handled-required":
                errs.append("G4 pass exige mac_randomization+reg_change_event required")
    return errs

def verdict(m):
    errs = check(m)
    if errs: return {"result":"FAIL","authorizes":False,"hw_percent":0,"errors":errs}
    n = sum(1 for g in GATES[:5] if m["gates"][g]["status"] == "pass")
    return {"result":"PASS_OFFLINE","authorizes":False,"hw_percent":0,
            "gates_pass":n,"offline_percent":m["offline_percent"]}

def main(argv):
    if "--fixtures" in argv:
        ok = total = 0
        for p in sorted((HERE/"fixtures").glob("*.json")):
            fx = json.loads(p.read_text()); total += 1
            got = "PASS" if not check(fx["manifest"]) else "FAIL"
            if got == fx["expect"]: ok += 1
            else: print(f"MISMATCH {p.name}: expect {fx['expect']} got {got} {check(fx['manifest'])}")
        print(f"fixtures {ok}/{total}"); return 0 if ok == total and total else 1
    path = Path(argv[1]) if len(argv) > 1 else HERE/"manifest.json"
    try: m = json.loads(path.read_text())
    except Exception as e:
        print(json.dumps({"result":"FAIL","authorizes":False,"errors":[f"ilegivel: {e}"]})); return 2
    v = verdict(m); print(json.dumps(v, ensure_ascii=False))
    if v["result"] == "PASS_OFFLINE":
        print(f"PASS_OFFLINE gates={v['gates_pass']}/5 offline={v['offline_percent']}% HW=0 NAO-FLASHABLE")
        return 0
    return 1

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
