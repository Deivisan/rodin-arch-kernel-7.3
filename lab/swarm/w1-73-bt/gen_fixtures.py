#!/usr/bin/env python3
"""Gera matriz.json, evidence.example.json e fixtures.json (deterministico)."""
import copy, json, os

HERE = os.path.dirname(os.path.abspath(__file__))

BASE = {
    "schema": "w1-73-bt/1", "kernel": "7.3", "soc": "mt6899",
    "device": "rodin", "flashable": False, "authorizes": False,
    "executes": False,
    "transport": {"selected": "chrdev_stpbt", "exclusive_owner": True,
                  "dual_open": False, "bluez_claimed_ready": False,
                  "hci0_claimed": False, "bridge_design_reviewed": False,
                  "uart_node_proven": False},
    "config": {"BT": "m", "BT_BREDR": "y", "BT_LE": "y",
               "BT_HCIUART": "m", "BT_HCIVHCI": "n"},
    "vendor": {"support_beif": 1, "support_bin2img": 1,
               "use_device_node": 1, "cfg_support_bluez": 0,
               "stpbt_node": True},
    "prerequisites": {"conninfra_declared": True,
                      "emi_fw_version_pinned": True,
                      "bt_fw_cfg_sha256_pinned": True,
                      "bt_fw_cfg_bytes": 999, "bms_genuine": True,
                      "l3_correlated": True, "recovery_usb": True,
                      "single_operator": True},
    "safety": {"radio_opened": False, "pairing_attempted": False,
               "firmware_written": False, "flash_attempted": False,
               "dl0_playback": False, "ufs_written": False},
    "provenance": {"source": "offline_inventory", "age_s": 3600,
                   "atomic_swap": True, "redacted": True},
    "claims": {"hw_validated": False, "precal_as_hci": False,
               "placar_hw_pct": 0},
}


def mut(path, value):
    ev = copy.deepcopy(BASE)
    cur = ev
    for k in path[:-1]:
        cur = cur[k]
    if value is ...:
        del cur[path[-1]]
    else:
        cur[path[-1]] = value
    return ev


def vhci(**over):
    ev = copy.deepcopy(BASE)
    ev["transport"].update(selected="vhci_bridge",
                           bridge_design_reviewed=True)
    ev["config"]["BT_HCIVHCI"] = "m"
    for path, val in over.items():
        cur = ev
        parts = path.split(".")
        for k in parts[:-1]:
            cur = cur[k]
        cur[parts[-1]] = val
    return ev


FIXTURES = [
    ("pass-chrdev", "PASS", copy.deepcopy(BASE)),
    ("pass-vhci", "PASS", vhci()),
    ("pass-vhci-bluez-hci0", "PASS", vhci(**{
        "transport.bluez_claimed_ready": True,
        "transport.hci0_claimed": True})),
    ("pass-age-0", "PASS", mut(["provenance", "age_s"], 0)),
    ("pass-age-max", "PASS", mut(["provenance", "age_s"], 86400)),
    ("defer-bms", "DEFER", mut(["prerequisites", "bms_genuine"], False)),
    ("defer-l3", "DEFER", mut(["prerequisites", "l3_correlated"], False)),
    ("defer-recovery", "DEFER", mut(["prerequisites", "recovery_usb"], False)),
    ("defer-operator", "DEFER", mut(["prerequisites", "single_operator"], False)),
    ("block-schema", "BLOCK", mut(["schema"], "w1-73-bt/2")),
    ("block-missing-key", "BLOCK", mut(["claims"], ...)),
    ("block-extra-key", "BLOCK", mut(["extra"], 1)),
    ("block-flashable-true", "BLOCK", mut(["flashable"], True)),
    ("block-authorizes-str", "BLOCK", mut(["authorizes"], "false")),
    ("block-executes-int", "BLOCK", mut(["executes"], 0)),
    ("block-kernel-66", "BLOCK", mut(["kernel"], "6.6")),
    ("block-soc", "BLOCK", mut(["soc"], "mt6877")),
    ("block-device", "BLOCK", mut(["device"], "outro")),
    ("block-transport-unknown", "BLOCK", mut(["transport", "selected"], "usb")),
    ("block-dual-open", "BLOCK", mut(["transport", "dual_open"], True)),
    ("block-no-exclusive", "BLOCK", mut(["transport", "exclusive_owner"], False)),
    ("block-chrdev-bluez-claim", "BLOCK",
     mut(["transport", "bluez_claimed_ready"], True)),
    ("block-chrdev-hci0-claim", "BLOCK", mut(["transport", "hci0_claimed"], True)),
    ("block-chrdev-no-beif", "BLOCK", mut(["vendor", "support_beif"], 0)),
    ("block-chrdev-no-node", "BLOCK", mut(["vendor", "use_device_node"], 0)),
    ("block-chrdev-bluez-cfg", "BLOCK", mut(["vendor", "cfg_support_bluez"], 1)),
    ("block-chrdev-no-stpbt", "BLOCK", mut(["vendor", "stpbt_node"], False)),
    ("block-vhci-no-design", "BLOCK",
     vhci(**{"transport.bridge_design_reviewed": False})),
    ("block-vhci-no-config", "BLOCK", vhci(**{"config.BT_HCIVHCI": "n"})),
    ("block-vhci-hci0-sem-bluez", "BLOCK",
     vhci(**{"transport.hci0_claimed": True})),
    ("block-hci-uart-sem-no", "BLOCK",
     mut(["transport", "selected"], "hci_uart")),
    ("block-config-bt-off", "BLOCK", mut(["config", "BT"], "n")),
    ("block-config-le-off", "BLOCK", mut(["config", "BT_LE"], "n")),
    ("block-config-valor", "BLOCK", mut(["config", "BT"], "yes")),
    ("block-vendor-bool-int", "BLOCK", mut(["vendor", "support_beif"], True)),
    ("block-conninfra", "BLOCK", mut(["prerequisites", "conninfra_declared"], False)),
    ("block-emi-unpinned", "BLOCK",
     mut(["prerequisites", "emi_fw_version_pinned"], False)),
    ("block-cfg-unpinned", "BLOCK",
     mut(["prerequisites", "bt_fw_cfg_sha256_pinned"], False)),
    ("block-cfg-bytes", "BLOCK", mut(["prerequisites", "bt_fw_cfg_bytes"], 1000)),
    ("block-cfg-bytes-bool", "BLOCK",
     mut(["prerequisites", "bt_fw_cfg_bytes"], True)),
    ("block-radio-opened", "BLOCK", mut(["safety", "radio_opened"], True)),
    ("block-pairing", "BLOCK", mut(["safety", "pairing_attempted"], True)),
    ("block-fw-written", "BLOCK", mut(["safety", "firmware_written"], True)),
    ("block-flash", "BLOCK", mut(["safety", "flash_attempted"], True)),
    ("block-dl0", "BLOCK", mut(["safety", "dl0_playback"], True)),
    ("block-ufs", "BLOCK", mut(["safety", "ufs_written"], True)),
    ("block-hw-claim", "BLOCK", mut(["claims", "hw_validated"], True)),
    ("block-precal-hci", "BLOCK", mut(["claims", "precal_as_hci"], True)),
    ("block-placar-hw", "BLOCK", mut(["claims", "placar_hw_pct"], 10)),
    ("block-placar-neg", "BLOCK", mut(["claims", "placar_hw_pct"], -1)),
    ("block-source-live", "BLOCK", mut(["provenance", "source"], "live_sysfs")),
    ("block-age-stale", "BLOCK", mut(["provenance", "age_s"], 86401)),
    ("block-age-neg", "BLOCK", mut(["provenance", "age_s"], -1)),
    ("block-not-atomic", "BLOCK", mut(["provenance", "atomic_swap"], False)),
    ("block-not-redacted", "BLOCK", mut(["provenance", "redacted"], False)),
    ("block-defer-nao-salva-block", "BLOCK",
     mut(["safety", "radio_opened"], True)),  # + bms abaixo via pos-ajuste
]
# ultima fixture: DEFER (bms) + BLOCK (radio) => BLOCK vence
FIXTURES[-1][2]["prerequisites"]["bms_genuine"] = False

MATRIZ = {
    "lane": "w1-73-bt", "kernel": "7.3", "soc": "mt6899",
    "flashable": False, "authorizes": False, "executes": False,
    "gates": {
        "G0": "schema exato, tipos estritos (bool!=int, 'false' nao serve), redacao sem endereco/IP/segredo",
        "G1": "identidade 7.3/mt6899/rodin",
        "G2": "transporte coerente: chrdev BEIF sem claim BlueZ/HCI, VHCI so com desenho revisado+config, HCIUART so com no UART provado, dono unico sem dual_open",
        "G3": "config BT/BREDR/LE ligados, valores y/m/n",
        "G4": "conninfra declarado, FW EMI pinado, BT_FW.cfg 999B pinado (BLOCK); BMS/L3/recuperacao/operador unico (DEFER)",
        "G5": "zero radio/pareamento/firmware/flash/DL0/UFS",
        "G6": "claims HW0: sem hw_validated, pre-cal nao e HCI, placar_hw_pct=0",
        "G7": "proveniencia offline_inventory fresca <=86400s, atomica, redigida",
        "G8": "matriz: BLOCK vence DEFER; PASS segue NAO-FLASHABLE",
    },
    "scenarios": {
        "S1": "chrdev_stpbt coerente passa offline",
        "S2": "vhci_bridge com desenho+BT_HCIVHCI passa offline",
        "S3": "hci_uart sem no provado bloqueia (BEIF nao e tty)",
        "S4": "claim BlueZ/hci0 sobre chrdev bloqueia",
        "S5": "dual_open ou sem dono unico bloqueia",
        "S6": "BMS/L3/recuperacao/operador faltando defere, nao passa",
        "S7": "inventario sem pino EMI/BT_FW.cfg bloqueia",
        "S8": "qualquer acao fisica declarada bloqueia",
        "S9": "claim HW/pre-cal-como-HCI bloqueia (7.3 HW0)",
        "S10": "schema/tipo/redacao invalidos bloqueiam fail-closed",
    },
}


def main():
    for name, data in (("matriz.json", MATRIZ),
                       ("evidence.example.json", BASE),
                       ("fixtures.json", {"lane": "w1-73-bt", "fixtures": [
                           {"id": i, "expect": e, "evidence": ev}
                           for i, e, ev in FIXTURES]})):
        with open(os.path.join(HERE, name), "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=1, sort_keys=True)
            fh.write("\n")
    print(f"fixtures={len(FIXTURES)}")


if __name__ == "__main__":
    main()
