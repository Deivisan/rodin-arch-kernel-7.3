#!/usr/bin/env python3
"""Gera manifest.json honesto + fixtures wifi12 (2 PASS, negativos 1/regra).
Canais/regdom null em TODAS, inclusive no sintetico completo."""
import copy, hashlib, json
from pathlib import Path
HERE = Path(__file__).resolve().parent
EV = lambda ref: {"rc":0,"sha256":hashlib.sha256(ref.encode()).hexdigest(),"ref":ref}
items = lambda names, st="unknown", over=None: [
    {"name":n,"status":(over or {}).get(n,st)} for n in names]
OPS = ["scan","connect","disconnect","auth","assoc","deauth","disassoc",
       "set_wiphy_params","set_tx_power","get_station","dump_survey",
       "remain_on_channel","mgmt_tx","start_ap","join_ibss","join_mesh"]
FORB_OP = {"start_ap":"forbidden-design","join_ibss":"forbidden-design","join_mesh":"forbidden-design"}

def honest():
    return {
      "schema":"w12-73-wifi12/v1","kernel":"7.3","device":"rodin","soc":"mt6899",
      "flashable":False,"authorizes":False,"executes":False,
      "verdict":"NAO-FLASHABLE","hw_percent":0,"offline_percent":20,
      "locks":["rf-on","scan","connect","regdom-set","channel-set","tx-power-set",
               "module-load","firmware-load","flash","reboot","ufs-write"],
      "prerequisite":{"lane":"w6-73-wifi6","closure_status":"blocked-l3","evidence":None},
      "gates":{"G0":{"status":"pass","evidence":EV("docs/swarm/w12-73-wifi12.md")},
               "G1":{"status":"pending","evidence":None},
               "G2":{"status":"blocked","evidence":None},
               "G3":{"status":"pending","evidence":None},
               "G4":{"status":"pending","evidence":None},
               "G5":{"status":"blocked","evidence":None}},
      "cfg80211":{"ops":items(OPS,over=FORB_OP),"wiphy_name":None,
                  "scan_privacy":"unknown","rfkill_policy":"unknown",
                  "mgmt_tx_policy":"unknown","remain_on_channel_policy":"unknown",
                  "survey_redaction":True},
      "bands":{"bands":items(["band-2ghz","band-5ghz","band-6ghz"]),
               "channels":None,"channel_list":None,"center_freq_mhz":None,
               "bandwidth_mhz":None,"tx_power_dbm":None,
               "dfs_policy":"unknown","cac_policy":"unknown",
               "channel_switch_policy":"unknown"},
      "regdom":{"regdom":None,"country_code":None,"alpha2":None,"dfs_region":None,
                "regdom_source":"unknown","hint_policy":"unknown",
                "custom_regdom":"forbidden-design","regdb_signature":"unknown",
                "reg_change_policy":"unknown","fallback_policy":"unknown"},
      "interfaces":{"types":items(["managed","ap","adhoc","mesh","monitor","p2p-client","p2p-go"],
                    over={t:"forbidden-design" for t in ["ap","adhoc","mesh","monitor","p2p-go"]}),
                    "interface_name":None,"virtual_interface_limit":None,
                    "mac_randomization":"unknown","reg_change_event":"unknown",
                    "scan_result_redaction":True}}

def complete():
    m = honest()
    m["offline_percent"] = 100
    m["prerequisite"] = {"lane":"w6-73-wifi6","closure_status":"complete-offline",
                         "evidence":EV("docs/swarm/w6-73-wifi6.md")}
    for g in ("G1","G2","G3","G4"):
        m["gates"][g] = {"status":"pass","evidence":EV(f"lab/swarm/w12-73-wifi12/{g}.md")}
    m["cfg80211"]["ops"] = items(OPS, st="enabled-design",
        over={**FORB_OP,"scan":"verified","mgmt_tx":"disabled-design",
              "remain_on_channel":"disabled-design","set_tx_power":"disabled-design"})
    m["cfg80211"].update(scan_privacy="required",rfkill_policy="required",
                         mgmt_tx_policy="bounded-required",
                         remain_on_channel_policy="bounded-required")
    # desenho fecha, canais continuam null; 6GHz decidido contra
    m["bands"]["bands"] = items(["band-2ghz","band-5ghz","band-6ghz"], st="enabled-design",
        over={"band-2ghz":"verified","band-6ghz":"disabled-design"})
    m["bands"].update(dfs_policy="required",cac_policy="required",
                      channel_switch_policy="forbidden-design")
    # regdom continua null; fonte/assinatura/fallback decididos
    m["regdom"].update(regdom_source="kernel-regdb",hint_policy="fail-closed-required",
                       regdb_signature="required",
                       reg_change_policy="apply-fail-closed-required",
                       fallback_policy="world-restrictive-required")
    m["interfaces"]["types"] = items(
        ["managed","ap","adhoc","mesh","monitor","p2p-client","p2p-go"],
        over={"managed":"verified","p2p-client":"disabled-design",
              **{t:"forbidden-design" for t in ["ap","adhoc","mesh","monitor","p2p-go"]}})
    m["interfaces"].update(virtual_interface_limit=2,mac_randomization="required",
                           reg_change_event="handled-required")
    return m

def mut(base, fn):
    m = copy.deepcopy(base); fn(m); return m
def set_op(m, name, st):
    for o in m["cfg80211"]["ops"]:
        if o["name"] == name: o["status"] = st
def set_band(m, name, st):
    for o in m["bands"]["bands"]:
        if o["name"] == name: o["status"] = st
def set_iface(m, name, st):
    for o in m["interfaces"]["types"]:
        if o["name"] == name: o["status"] = st

def negatives():
    H, C = honest(), complete()
    n = []
    add = lambda name, m: n.append((name, m))
    add("flashable-true", mut(H, lambda m: m.update(flashable=True)))
    add("authorizes-string", mut(H, lambda m: m.update(authorizes="false")))
    add("executes-zero", mut(H, lambda m: m.update(executes=0)))
    add("verdict-flashable", mut(H, lambda m: m.update(verdict="FLASHABLE")))
    add("kernel-66", mut(H, lambda m: m.update(kernel="6.6")))
    add("unknown-top-key", mut(H, lambda m: m.update(extra=1)))
    add("missing-lock-scan", mut(H, lambda m: m["locks"].remove("scan")))
    add("missing-lock-regdom", mut(H, lambda m: m["locks"].remove("regdom-set")))
    add("g5-pass", mut(C, lambda m: m["gates"].update(G5={"status":"pass","evidence":EV("x.md")})))
    add("gate-skip", mut(H, lambda m: (m["gates"].update(G2={"status":"pass","evidence":EV("x.md")}),
                                       m.update(offline_percent=40))))
    add("evidence-rc1", mut(H, lambda m: m["gates"]["G0"]["evidence"].update(rc=1)))
    add("evidence-sha-bad", mut(H, lambda m: m["gates"]["G0"]["evidence"].update(sha256="zz")))
    add("evidence-abs-ref", mut(H, lambda m: m["gates"]["G0"]["evidence"].update(ref="/etc/passwd")))
    add("evidence-traversal", mut(H, lambda m: m["gates"]["G0"]["evidence"].update(ref="../x.md")))
    add("g1-sem-fecho-w6", mut(C, lambda m: m.update(prerequisite={
        "lane":"w6-73-wifi6","closure_status":"blocked-l3","evidence":None})))
    add("prereq-complete-sem-ev", mut(C, lambda m: m["prerequisite"].update(evidence=None)))
    add("prereq-blocked-com-ev", mut(H, lambda m: m["prerequisite"].update(evidence=EV("x.md"))))
    add("op-ausente", mut(H, lambda m: m["cfg80211"]["ops"].pop()))
    add("op-inventada", mut(H, lambda m: m["cfg80211"]["ops"].append({"name":"teleport","status":"unknown"})))
    add("op-duplicada", mut(H, lambda m: m["cfg80211"]["ops"].append({"name":"scan","status":"unknown"})))
    add("start-ap-enabled", mut(H, lambda m: set_op(m,"start_ap","enabled-design")))
    add("join-mesh-unknown", mut(H, lambda m: set_op(m,"join_mesh","unknown")))
    add("wiphy-name", mut(H, lambda m: m["cfg80211"].update(wiphy_name="phy0")))
    add("scan-privacy-disabled", mut(H, lambda m: m["cfg80211"].update(scan_privacy="disabled-design")))
    add("scan-sem-privacy", mut(H, lambda m: set_op(m,"scan","enabled-design")))
    add("rfkill-disabled", mut(H, lambda m: m["cfg80211"].update(rfkill_policy="disabled-design")))
    add("mgmt-tx-unrestricted", mut(H, lambda m: m["cfg80211"].update(mgmt_tx_policy="unrestricted-design")))
    add("mgmt-tx-sem-bound", mut(H, lambda m: set_op(m,"mgmt_tx","enabled-design")))
    add("roc-unbounded", mut(H, lambda m: m["cfg80211"].update(remain_on_channel_policy="unbounded-design")))
    add("roc-sem-bound", mut(H, lambda m: set_op(m,"remain_on_channel","enabled-design")))
    add("survey-redaction-off", mut(H, lambda m: m["cfg80211"].update(survey_redaction=False)))
    add("survey-redaction-string", mut(H, lambda m: m["cfg80211"].update(survey_redaction="true")))
    add("op-verified-sem-g1", mut(H, lambda m: set_op(m,"scan","verified")))
    add("channels-lista", mut(H, lambda m: m["bands"].update(channels=[999])))
    add("channel-list", mut(C, lambda m: m["bands"].update(channel_list=[999])))
    add("center-freq", mut(H, lambda m: m["bands"].update(center_freq_mhz=9999)))
    add("bandwidth", mut(H, lambda m: m["bands"].update(bandwidth_mhz=80)))
    add("tx-power", mut(H, lambda m: m["bands"].update(tx_power_dbm=20)))
    add("banda-ausente", mut(H, lambda m: m["bands"]["bands"].pop()))
    add("banda-inventada", mut(H, lambda m: m["bands"]["bands"].append({"name":"band-60ghz","status":"unknown"})))
    add("dfs-disabled", mut(H, lambda m: m["bands"].update(dfs_policy="disabled-design")))
    add("cac-skip", mut(H, lambda m: m["bands"].update(cac_policy="skip-design")))
    add("5ghz-sem-dfs", mut(H, lambda m: set_band(m,"band-5ghz","enabled-design")))
    add("csa-allowed", mut(H, lambda m: m["bands"].update(channel_switch_policy="allowed-design")))
    add("banda-verified-sem-g2", mut(H, lambda m: set_band(m,"band-2ghz","verified")))
    add("regdom-preenchido", mut(H, lambda m: m["regdom"].update(regdom="XX")))
    add("country-code", mut(C, lambda m: m["regdom"].update(country_code="XX")))
    add("alpha2", mut(H, lambda m: m["regdom"].update(alpha2="XX")))
    add("dfs-region", mut(H, lambda m: m["regdom"].update(dfs_region="omitido")))
    add("regdom-manual", mut(H, lambda m: m["regdom"].update(regdom_source="manual-country-design")))
    add("hint-trust-any", mut(H, lambda m: m["regdom"].update(hint_policy="trust-any-design")))
    add("hint-sem-failclosed", mut(H, lambda m: m["regdom"].update(regdom_source="userspace-hint")))
    add("custom-regdom", mut(H, lambda m: m["regdom"].update(custom_regdom="enabled-design")))
    add("regdb-sem-assinatura", mut(H, lambda m: m["regdom"].update(regdb_signature="disabled-design")))
    add("kernel-regdb-sem-assinatura", mut(H, lambda m: m["regdom"].update(regdom_source="kernel-regdb")))
    add("reg-change-ignore", mut(H, lambda m: m["regdom"].update(reg_change_policy="ignore-design")))
    add("fallback-permissivo", mut(H, lambda m: m["regdom"].update(fallback_policy="permissive-design")))
    add("6ghz-sem-regdom", mut(H, lambda m: set_band(m,"band-6ghz","enabled-design")))
    add("iface-ap-enabled", mut(H, lambda m: set_iface(m,"ap","enabled-design")))
    add("iface-monitor-unknown", mut(H, lambda m: set_iface(m,"monitor","unknown")))
    add("iface-ausente", mut(H, lambda m: m["interfaces"]["types"].pop()))
    add("interface-name", mut(H, lambda m: m["interfaces"].update(interface_name="wlan0")))
    add("vif-limit-bool", mut(C, lambda m: m["interfaces"].update(virtual_interface_limit=True)))
    add("vif-limit-zero", mut(C, lambda m: m["interfaces"].update(virtual_interface_limit=0)))
    add("vif-limit-alto", mut(C, lambda m: m["interfaces"].update(virtual_interface_limit=99)))
    add("vif-limit-sem-managed", mut(H, lambda m: m["interfaces"].update(virtual_interface_limit=2)))
    add("mac-rand-disabled", mut(H, lambda m: m["interfaces"].update(mac_randomization="disabled-design")))
    add("managed-sem-mac-rand", mut(H, lambda m: set_iface(m,"managed","enabled-design")))
    add("reg-event-ignored", mut(H, lambda m: m["interfaces"].update(reg_change_event="ignored-design")))
    add("scan-redaction-off", mut(H, lambda m: m["interfaces"].update(scan_result_redaction=False)))
    add("iface-verified-sem-g4", mut(H, lambda m: set_iface(m,"managed","verified")))
    add("score-inflado", mut(H, lambda m: m.update(offline_percent=100)))
    add("score-bool", mut(H, lambda m: m.update(offline_percent=True)))
    add("hw-nonzero", mut(H, lambda m: m.update(hw_percent=1)))
    add("ssid-no-manifesto", mut(H, lambda m: m["cfg80211"].update(ssid="rede-exemplo")))
    add("mac-no-manifesto", mut(H, lambda m: m["interfaces"].update(mac_address="omitido")))
    add("bssid-aninhado", mut(H, lambda m: m["bands"].update(bssid="omitido")))
    add("g2-pass-banda-unknown", mut(C, lambda m: set_band(m,"band-5ghz","unknown")))
    add("g3-pass-fonte-unknown", mut(C, lambda m: m["regdom"].update(regdom_source="unknown")))
    add("g4-pass-sem-limite", mut(C, lambda m: m["interfaces"].update(virtual_interface_limit=None)))
    add("g1-pass-op-unknown", mut(C, lambda m: set_op(m,"auth","unknown")))
    return n

def main():
    (HERE/"manifest.json").write_text(json.dumps(honest(), indent=2, ensure_ascii=False)+"\n")
    fx = HERE/"fixtures"; fx.mkdir(exist_ok=True)
    for p in fx.glob("*.json"): p.unlink()
    cases = [("pass-honesto", honest(), "PASS"), ("pass-sintetico-completo", complete(), "PASS")]
    cases += [(f"neg-{name}", m, "FAIL") for name, m in negatives()]
    for name, m, expect in cases:
        (fx/f"{name}.json").write_text(json.dumps(
            {"expect":expect,"manifest":m}, indent=2, ensure_ascii=False)+"\n")
    print(f"fixtures={len(cases)} pass=2 neg={len(cases)-2}")

if __name__ == "__main__":
    main()
