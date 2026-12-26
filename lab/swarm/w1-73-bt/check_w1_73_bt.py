#!/usr/bin/env python3
"""w1-73-bt: matriz de decisao de transporte Bluetooth MT6899/rodin, kernel 7.3.

Offline, NAO-FLASHABLE, HW0. Valida pacote sanitizado (enums/bool/contadores)
sobre qual transporte BT o plano 7.3 declara -- chrdev vendor /dev/stpbt
(BEIF, CFG_SUPPORT_BLUEZ=0), ponte VHCI userspace, ou HCIUART generico --
e se config, pre-requisitos e claims sao coerentes com essa escolha.
Nunca autoriza nem executa: authorizes=false e executes=false em todo caminho.
Sem MAC/IRK/SSID/chave, sem abrir radio/stpbt, sem pareamento/flash/UFS/DL0.

Exit: 0 PASS (plano offline coerente, segue NAO-FLASHABLE),
      3 DEFER (plano coerente, falta BMS genuino/L3/recuperacao/operador unico),
      2 BLOCK (incoerencia, claim indevido ou schema invalido; fail-closed).
"""
import json, re, sys

SCHEMA = "w1-73-bt/1"
GATES = ["G0", "G1", "G2", "G3", "G4", "G5", "G6", "G7", "G8"]
TOP = {"schema", "kernel", "soc", "device", "flashable", "authorizes",
       "executes", "transport", "config", "vendor", "prerequisites",
       "safety", "provenance", "claims"}
SECTIONS = {
    "transport": {"selected", "exclusive_owner", "dual_open",
                  "bluez_claimed_ready", "hci0_claimed",
                  "bridge_design_reviewed", "uart_node_proven"},
    "config": {"BT", "BT_BREDR", "BT_LE", "BT_HCIUART", "BT_HCIVHCI"},
    "vendor": {"support_beif", "support_bin2img", "use_device_node",
               "cfg_support_bluez", "stpbt_node"},
    "prerequisites": {"conninfra_declared", "emi_fw_version_pinned",
                      "bt_fw_cfg_sha256_pinned", "bt_fw_cfg_bytes",
                      "bms_genuine", "l3_correlated", "recovery_usb",
                      "single_operator"},
    "safety": {"radio_opened", "pairing_attempted", "firmware_written",
               "flash_attempted", "dl0_playback", "ufs_written"},
    "provenance": {"source", "age_s", "atomic_swap", "redacted"},
    "claims": {"hw_validated", "precal_as_hci", "placar_hw_pct"},
}
# Padroes de vazamento montados sem literais sensiveis neste arquivo.
LEAK = [re.compile(p) for p in (
    r"(?:[0-9a-fA-F]{2}[:-]){5}[0-9a-fA-F]{2}",          # endereco tipo MAC
    r"\b\d{1,3}(?:\.\d{1,3}){3}\b",                      # IPv4
    r"/" + "home" + r"/", r"BEGIN [A-Z ]*PRIV" + "ATE", r"(?i)\b(password|secret|token)\s*[:=]",
)]
CFG_OK = {"y", "m", "n"}


def _is_bool(v):
    return isinstance(v, bool)


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _scan_leak(obj):
    if isinstance(obj, str):
        return any(p.search(obj) for p in LEAK)
    if isinstance(obj, dict):
        return any(_scan_leak(k) or _scan_leak(v) for k, v in obj.items())
    if isinstance(obj, list):
        return any(_scan_leak(v) for v in obj)
    return False


def check(ev):
    """Retorna (veredito, [codigos]) -- fail-closed em qualquer desvio."""
    blocks, defers = [], []

    def block(g):
        if g not in blocks:
            blocks.append(g)

    # G0 schema/redacao/tipos estritos
    if not isinstance(ev, dict) or set(ev) != TOP:
        return "BLOCK", ["G0"]
    if _scan_leak(ev):
        block("G0")
    if ev.get("schema") != SCHEMA:
        block("G0")
    for k in ("flashable", "authorizes", "executes"):
        if ev.get(k) is not False:  # "false"/0/None nao servem
            block("G0")
    for sec, keys in SECTIONS.items():
        if not isinstance(ev.get(sec), dict) or set(ev[sec]) != keys:
            return "BLOCK", sorted(set(blocks + ["G0"]))
    t, c, v = ev["transport"], ev["config"], ev["vendor"]
    p, s, pr, cl = ev["prerequisites"], ev["safety"], ev["provenance"], ev["claims"]
    bool_fields = [t[k] for k in SECTIONS["transport"] - {"selected"}] + \
        [v["stpbt_node"]] + [p[k] for k in SECTIONS["prerequisites"]
                             - {"bt_fw_cfg_bytes"}] + \
        list(s.values()) + [pr["atomic_swap"], pr["redacted"],
                            cl["hw_validated"], cl["precal_as_hci"]]
    if not all(_is_bool(x) for x in bool_fields):
        block("G0")
    if not all(_is_int(v[k]) and v[k] in (0, 1) for k in
               ("support_beif", "support_bin2img", "use_device_node",
                "cfg_support_bluez")):
        block("G0")
    if not _is_int(p["bt_fw_cfg_bytes"]) or not _is_int(pr["age_s"]) \
            or not _is_int(cl["placar_hw_pct"]):
        block("G0")
    if blocks:
        return "BLOCK", sorted(blocks)

    # G1 identidade da lane
    if (ev["kernel"], ev["soc"], ev["device"]) != ("7.3", "mt6899", "rodin"):
        block("G1")

    # G2 coerencia do transporte escolhido
    sel = t["selected"]
    if sel not in ("chrdev_stpbt", "vhci_bridge", "hci_uart"):
        block("G2")
    if t["exclusive_owner"] is not True or t["dual_open"] is not False:
        block("G2")  # dono unico do char-device, nunca abertura dupla
    if sel == "chrdev_stpbt":
        # Rota vendor provada offline: BEIF + device node, sem BlueZ/HCI.
        if not (v["support_beif"] == 1 and v["use_device_node"] == 1
                and v["cfg_support_bluez"] == 0 and v["stpbt_node"] is True):
            block("G2")
        if t["bluez_claimed_ready"] or t["hci0_claimed"]:
            block("G2")  # chrdev nao e controller HCI; claim e impossivel
    elif sel == "vhci_bridge":
        # Ponte userspace /dev/vhci e projeto separado: exige desenho
        # revisado (framing/power/reset/ownership) e BT_HCIVHCI ligado.
        if t["bridge_design_reviewed"] is not True:
            block("G2")
        if c["BT_HCIVHCI"] not in ("m", "y"):
            block("G2")
        if t["hci0_claimed"] and not t["bluez_claimed_ready"]:
            block("G2")
    elif sel == "hci_uart":
        # BEIF/stpbt nao e tty UART comum: sem no UART provado, incoerente.
        if t["uart_node_proven"] is not True:
            block("G2")

    # G3 config do kernel 7.3
    if any(c[k] not in CFG_OK for k in SECTIONS["config"]):
        block("G3")
    if c["BT"] not in ("m", "y") or c["BT_BREDR"] not in ("m", "y") \
            or c["BT_LE"] not in ("m", "y"):
        block("G3")
    if sel == "chrdev_stpbt" and c["BT_HCIVHCI"] in ("m", "y") \
            and t["hci0_claimed"]:
        block("G3")  # VHCI compilado nao prova hci0 vindo do chrdev
    if v["support_bin2img"] not in (0, 1):
        block("G3")

    # G4 pre-requisitos: inventario pinado e BLOCK se faltar;
    # BMS/L3/recuperacao/operador sao DEFER honesto, nao PASS.
    if p["conninfra_declared"] is not True:
        block("G4")
    if p["emi_fw_version_pinned"] is not True:
        block("G4")  # versao FW na EMI sem identidade = inventario aberto
    if p["bt_fw_cfg_sha256_pinned"] is not True or p["bt_fw_cfg_bytes"] != 999:
        block("G4")  # BT_FW.cfg OEM pinado: 999 B no inventario offline
    for k in ("bms_genuine", "l3_correlated", "recovery_usb", "single_operator"):
        if p[k] is not True:
            defers.append("G4")

    # G5 seguranca: qualquer acao fisica declarada derruba a lane
    if any(s[k] is not False for k in SECTIONS["safety"]):
        block("G5")

    # G6 claims: 7.3 e HW0; pre-cal nao e HCI
    if cl["hw_validated"] is not False or cl["precal_as_hci"] is not False \
            or cl["placar_hw_pct"] != 0:
        block("G6")

    # G7 proveniencia fresca, atomica, redigida, offline
    if pr["source"] != "offline_inventory" or pr["atomic_swap"] is not True \
            or pr["redacted"] is not True \
            or not (0 <= pr["age_s"] <= 86400):
        block("G7")

    # G8 matriz: veredito so sai com todos os gates avaliados
    if blocks:
        return "BLOCK", sorted(blocks)
    if defers:
        return "DEFER", sorted(set(defers))
    return "PASS", []


def verdict_obj(ev):
    verdict, codes = check(ev)
    return {"lane": "w1-73-bt", "verdict": verdict, "gates": codes,
            "flashable": False, "authorizes": False, "executes": False,
            "hw_pct": 0}


def main(argv):
    if len(argv) == 3 and argv[1] == "--fixtures":
        data = json.load(open(argv[2], encoding="utf-8"))
        bad = 0
        for fx in data["fixtures"]:
            got, _ = check(fx["evidence"])
            ok = got == fx["expect"]
            bad += 0 if ok else 1
            print(f"{fx['id']}: expect={fx['expect']} got={got} "
                  f"{'ok' if ok else 'MISMATCH'}")
        print(json.dumps({"fixtures": len(data["fixtures"]), "mismatch": bad,
                          "authorizes": False, "executes": False}))
        return 0 if bad == 0 else 2
    if len(argv) == 2 and argv[1] != "--log":
        try:
            ev = json.load(open(argv[1], encoding="utf-8"))
        except Exception:
            print(json.dumps({"lane": "w1-73-bt", "verdict": "BLOCK",
                              "gates": ["G0"], "flashable": False,
                              "authorizes": False, "executes": False}))
            return 2
        out = verdict_obj(ev)
        print(json.dumps(out, sort_keys=True))
        return {"PASS": 0, "DEFER": 3, "BLOCK": 2}[out["verdict"]]
    if argv[1:] == ["--log"]:
        print(json.dumps({"lane": "w1-73-bt", "verdict": "BLOCK",
                          "gates": ["G0"], "flashable": False,
                          "authorizes": False, "executes": False}))
        return 2
    print("uso: check_w1_73_bt.py <evidence.json>|--fixtures <fixtures.json>",
          file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
