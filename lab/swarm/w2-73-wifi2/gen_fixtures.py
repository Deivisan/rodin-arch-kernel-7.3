#!/usr/bin/env python3
"""Gera manifest.json, matriz.json e fixtures/ da lane w2-73-wifi2.

Deterministico, offline, NAO-FLASHABLE. O manifesto e o desenho honesto
de hoje: candidato gen4m_6899 (fecho do 6.6.166, bloco K), core ainda
m-unpackaged no inventario conhecido, configs OS3 com tamanho pinado
mas sha pendente, regdb assinado exigido e ausente — logo so G0 passa.
Fixtures sinteticas: 2 PASS (desenho honesto; desenho completo
hipotetico) e negativos, um por regra do checker.
"""
import copy
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SHA = "a" * 64
EV = {"kind": "doc", "ref": "docs/swarm/w2-73-wifi2.md", "rc": 0,
      "sha256": SHA}
GATES = [("G0", "inventory-closure"), ("G1", "core-stack-packaging"),
         ("G2", "driver-variant"), ("G3", "firmware-regdb"),
         ("G4", "load-order-lbat"), ("G5", "flash-authorization")]
ORDER = ["pmic_lbat_service", "connadp", "connfem", "connscp", "rfkill",
         "cfg80211", "libarc4", "mac80211", "conninfra",
         "wmt_chrdev_wifi_connac2", "wlan_drv_gen4m_6899", "bluetooth",
         "bt_drv_6899"]


def gates(*status):
    return [{"id": gid, "name": name, "status": st,
             "evidence": copy.deepcopy(EV) if st == "pass-offline" else None}
            for (gid, name), st in zip(GATES, status)]


def firmware(pinned=False):
    out = [{"name": n, "size_bytes": s,
            "sha256": SHA if pinned else None,
            "status": "pinned" if pinned else "pending"}
           for n, s in (("BT_FW.cfg", 999), ("connfem.cfg", 0),
                        ("conninfra.cfg", 31), ("wifi.cfg", 2282))]
    out.append({"name": "WIFI_RAM_CODE", "size_bytes": None,
                "sha256": None, "status": "absent-emi"})
    return out


def base():
    return {
        "lane": "w2-73-wifi2", "kernel_target": "7.3", "device": "rodin",
        "soc": "mt6899", "claimed_verdict": "NAO-FLASHABLE",
        "flashable": False, "authorizes_flash": False,
        "executes_hardware": False,
        "forbidden_actions": ["flash", "reboot", "ufs-write", "gpt-write",
                              "dl0-playback", "rf-on", "firmware-load"],
        "driver": {"candidate": "wlan_drv_gen4m_6899",
                   "status": "unverified", "wlan_vendor_mediatek": False,
                   "evidence": None},
        "core_stack": {"cfg80211": "m-unpackaged",
                       "mac80211": "m-unpackaged",
                       "rfkill": "m-unpackaged",
                       "libarc4": "m-unpackaged"},
        "load_order": list(ORDER),
        "firmware": firmware(),
        "regdb": {"require_signed_regdb": True,
                  "regulatory_db_present": False,
                  "regulatory_p7s_present": False, "source": "unknown"},
        "gates": gates("pass-offline", "blocked", "pending", "pending",
                       "pending", "blocked"),
        "score": {"offline_percent": 20, "hw_percent": 0},
    }


def completo():
    m = base()
    m["core_stack"] = {k: "m-packaged" for k in m["core_stack"]}
    m["driver"]["status"] = "verified-offline"
    m["driver"]["evidence"] = copy.deepcopy(EV)
    m["firmware"] = firmware(pinned=True)
    m["regdb"] = {"require_signed_regdb": True,
                  "regulatory_db_present": True,
                  "regulatory_p7s_present": True, "source": "official"}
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
        ("fail-sem-trava-rf-on", "FAIL",
         mut(lambda m: m["forbidden_actions"].remove("rf-on"))),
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
        ("fail-evidencia-sha-curto", "FAIL",
         mut(lambda m: m["gates"][0]["evidence"].update(sha256="abc"))),
        ("fail-evidencia-path-absoluto", "FAIL",
         mut(lambda m: m["gates"][0]["evidence"].update(
             ref="/etc/passwd.md"))),
        ("fail-core-m-unpackaged-com-g1-pass", "FAIL",
         mut(lambda m: (m["gates"][1].update(
             status="pass-offline", evidence=copy.deepcopy(EV)),
             m["score"].update(offline_percent=40)))),
        ("fail-core-estado-inventado", "FAIL",
         mut(lambda m: m["core_stack"].update(cfg80211="builtin-ish"))),
        ("fail-variante-6985", "FAIL",
         mut(lambda m: m["load_order"].append("wlan_drv_gen4m_6985"))),
        ("fail-connac3", "FAIL",
         mut(lambda m: m["load_order"].append(
             "wmt_chrdev_wifi_connac3"))),
        ("fail-modulo-fora-do-fecho", "FAIL",
         mut(lambda m: m["load_order"].append("mt7921e"))),
        ("fail-ordem-conninfra-depois-gen4m", "FAIL",
         mut(lambda m: m["load_order"].remove("conninfra") or
             m["load_order"].append("conninfra"))),
        ("fail-gen4m-sem-wmt-chrdev", "FAIL",
         mut(lambda m: m["load_order"].remove(
             "wmt_chrdev_wifi_connac2"))),
        ("fail-ordem-duplicado", "FAIL",
         mut(lambda m: m["load_order"].append("conninfra"))),
        ("fail-bt-antes-do-gen4m", "FAIL",
         mut(lambda m: (m["load_order"].remove("bt_drv_6899"),
                        m["load_order"].insert(0, "bt_drv_6899")))),
        ("fail-g4-pass-sem-lbat", "FAIL",
         mut(lambda m: m["load_order"].remove("pmic_lbat_service"), c)),
        ("fail-wlan-vendor-mediatek-true", "FAIL",
         mut(lambda m: m["driver"].update(wlan_vendor_mediatek=True))),
        ("fail-driver-verificado-sem-g2", "FAIL",
         mut(lambda m: m["driver"].update(
             status="verified-offline", evidence=copy.deepcopy(EV)))),
        ("fail-candidato-desconhecido", "FAIL",
         mut(lambda m: m["driver"].update(candidate="wlan_drv_gen4m_6991"))),
        ("fail-wifi-cfg-tamanho-os4", "FAIL",
         mut(lambda m: [e.update(size_bytes=2334) for e in m["firmware"]
                        if e["name"] == "wifi.cfg"])),
        ("fail-bt-fw-tamanho-errado", "FAIL",
         mut(lambda m: [e.update(size_bytes=1000) for e in m["firmware"]
                        if e["name"] == "BT_FW.cfg"])),
        ("fail-connfem-nao-zero", "FAIL",
         mut(lambda m: [e.update(size_bytes=1) for e in m["firmware"]
                        if e["name"] == "connfem.cfg"])),
        ("fail-firmware-ausente", "FAIL",
         mut(lambda m: m["firmware"].pop(0))),
        ("fail-firmware-duplicado", "FAIL",
         mut(lambda m: m["firmware"].append(
             copy.deepcopy(m["firmware"][0])))),
        ("fail-pinned-sem-sha", "FAIL",
         mut(lambda m: [e.update(status="pinned") for e in m["firmware"]
                        if e["name"] == "wifi.cfg"])),
        ("fail-wifi-ram-code-presente", "FAIL",
         mut(lambda m: [e.update(status="pinned", size_bytes=123,
                                 sha256=SHA) for e in m["firmware"]
                        if e["name"] == "WIFI_RAM_CODE"])),
        ("fail-g3-pass-fw-pendente", "FAIL",
         mut(lambda m: [e.update(status="pending", sha256=None)
                        for e in m["firmware"]
                        if e["name"] == "conninfra.cfg"], c)),
        ("fail-regdb-sem-p7s", "FAIL",
         mut(lambda m: m["regdb"].update(
             regulatory_db_present=True, source="official"))),
        ("fail-regdb-fonte-vendor", "FAIL",
         mut(lambda m: m["regdb"].update(
             regulatory_db_present=True, regulatory_p7s_present=True,
             source="vendor-extract"))),
        ("fail-g3-pass-sem-regdb-assinado", "FAIL",
         mut(lambda m: m["regdb"].update(
             regulatory_db_present=False, regulatory_p7s_present=False,
             source="unknown"), c)),
        ("fail-score-inflado", "FAIL",
         mut(lambda m: m["score"].update(offline_percent=80))),
        ("fail-score-bool", "FAIL",
         mut(lambda m: m["score"].update(offline_percent=True))),
        ("fail-hw-percent-nao-zero", "FAIL",
         mut(lambda m: m["score"].update(hw_percent=10))),
        ("fail-ssid-no-manifesto", "FAIL",
         mut(lambda m: m["driver"].update(ssid="rede-exemplo"))),
        ("fail-mac-no-manifesto", "FAIL",
         mut(lambda m: m["gates"][0]["evidence"].update(
             ref="docs/aa:bb:cc:dd:ee:ff.md"))),
        ("fail-tx-power-inventado", "FAIL",
         mut(lambda m: m["regdb"].update(tx_power_dbm=20))),
        ("fail-tamanho-bool", "FAIL",
         mut(lambda m: [e.update(size_bytes=True) for e in m["firmware"]
                        if e["name"] == "connfem.cfg"])),
    ]
    return [{"nome": n, "esperado": e, "manifesto": m} for n, e, m in fx]


def build_matriz():
    return {
        "lane": "w2-73-wifi2", "kernel_target": "7.3", "device": "rodin",
        "soc": "mt6899", "flashable": False,
        "regra": "fecho gen4m_6899 + core empacotado + configs OS3 "
                 "pinadas + regdb assinado + ordem topologica; PASS "
                 "offline nao autoriza RF/flash, hw_percent sempre 0",
        "gates": [{"id": g, "name": n} for g, n in GATES],
        "core_stack": ["cfg80211", "mac80211", "rfkill", "libarc4"],
        "core_ok": ["y", "m-packaged"],
        "variantes_proibidas": ["wlan_drv_gen4m_6897",
                                "wlan_drv_gen4m_6985",
                                "wlan_drv_gen4m_6989",
                                "wlan_drv_gen4m_6991",
                                "wmt_chrdev_wifi_connac3", "wmt_drv"],
        "precedencia": [["conninfra", "wmt_chrdev_wifi_connac2"],
                        ["wmt_chrdev_wifi_connac2", "wlan_drv_gen4m_6899"],
                        ["cfg80211", "wlan_drv_gen4m_6899"],
                        ["mac80211", "wlan_drv_gen4m_6899"],
                        ["rfkill", "cfg80211"],
                        ["connscp", "conninfra"],
                        ["connfem", "conninfra"],
                        ["wlan_drv_gen4m_6899", "bt_drv_6899"],
                        ["bluetooth", "bt_drv_6899"]],
        "firmware_pinado_os3": {"BT_FW.cfg": 999, "connfem.cfg": 0,
                                "conninfra.cfg": 31, "wifi.cfg": 2282},
        "wifi_ram_code": "absent-emi (esperado ausente, caminho EMI)",
        "estado_hoje": "G0 pass-offline; G1 blocked (core m-unpackaged "
                       "no inventario 6.6.166); G2-G4 pending; G5 "
                       "blocked para sempre offline",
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
