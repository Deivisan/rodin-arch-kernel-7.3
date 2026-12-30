#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Fail-closed: rodin (MT6899) sem provider CC/PD provado no repo.

NAO-FLASHABLE, HW=0. Nenhum chip/provider CC/PD (TCPC/TCPM/UCSI/
extcon/role-switch) esta provado na main 7.3, logo qualquer porta
Type-C registrada, role/orientacao reportado, VBUS/VCONN comandado
ou capability PD/corrente declarada e ficcao de hardware.

Gate (sem excecao nesta lane; provider real = lane nova com fonte
path+linha, binding e prova de build):
  - drivers: proibido registrar porta/altmode/role-switch ou
    comandar role/VCONN/PD (typec_*/tcpm_*/usb_role_switch_*);
  - DT: proibido no connector/usb-c-connector, power/data/try role,
    sink/source PDOs, max-*-current/voltage/power, usb-role-switch,
    vbus/vconn-supply e flip status = "okay" no no USB/Type-C;
  - config: CONFIG_TYPEC=y e o unico TYPEC_* ligado permitido;
    TCPM/TCPCI/UCSI e qualquer provider/mux/altmode =y/m falha,
    assim como EXTCON de CC (USB_GPIO/PTN5150/USBC_CROS_EC).

Uso: check-rodin-typec-no-fake-pd.py [--root DIR] [arquivo ...]
Sem arquivos: varre drivers/usb, o dtsi USB e arch/arm64/configs
sob --root (padrao: raiz do repo). Arquivo ausente = FAIL.
Exit 0 = PASS, 1 = FAIL (fail-closed, inclusive erro de leitura).
"""
import argparse
import pathlib
import re
import sys

FORBIDDEN_CALLS = (
    "typec_register_port", "typec_unregister_port",
    "typec_register_altmode", "typec_register_partner",
    "tcpm_register_port", "tcpm_unregister_port",
    "tcpm_pd_transmit", "tcpm_set_vbus", "tcpm_set_vconn",
    "tcpm_set_polarity", "tcpm_set_roles",
    "typec_set_pwr_role", "typec_set_data_role",
    "typec_set_vconn_role", "typec_set_orientation",
    "usb_role_switch_register", "usb_role_switch_set_role",
    "extcon_register_notifier", "devm_extcon_dev_allocate",
    # Mux/switch de orientacao/altmode tambem registram capability
    # Type-C sem provider CC/PD provado (evasao lane6 vigia-2003).
    "typec_register_mux", "typec_unregister_mux",
    "typec_register_switch", "typec_unregister_switch",
    "typec_mux_set", "typec_switch_set", "typec_set_mode",
)
DT_FORBIDDEN = (
    (r"compatible\s*=\s*\"usb-c-connector\"", "connector sem provider"),
    (r"\bconnector\s*(?:@\S+\s*)?[:{]", "no connector sem provider"),
    (r"\b(?:power|data|try-power)-role\s*=", "role inventado"),
    (r"\b(?:sink|source)-pdos\s*=", "PDO inventado"),
    (r"\bmax-(?:sink|source)-(?:current|voltage|power)\s*=",
     "capability PD/corrente inventada"),
    (r"\bpd-(?:data-objects|capabilities)\b", "capability PD inventada"),
    (r"\busb-role-switch\s*=", "role-switch sem provider"),
    (r"\b(?:vbus|vconn)-supply\s*=", "VBUS/VCONN sem provider"),
    # "ok" e sinonimo valido de "okay" (of_device_is_available):
    # sem ele, status = "ok"; ligava o no evadindo o gate.
    (r"\bstatus\s*=\s*\"(?:okay|ok)\"\s*;", "flip okay/ok proibido"),
)
CONFIG_ALLOWED_ON = {"CONFIG_TYPEC"}
CONFIG_FORBIDDEN_PREFIXES = ("CONFIG_TYPEC_", "CONFIG_EXTCON_USB_GPIO",
                             "CONFIG_EXTCON_PTN5150",
                             "CONFIG_EXTCON_USBC_CROS_EC")


def strip_comments(text):
    """Remove /* */ e // sem apagar // dentro de string."""
    out, i, n, in_str = [], 0, len(text), False
    while i < n:
        c = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if in_str:
            out.append(c)
            if c == "\\" and nxt:
                out.append(nxt)
                i += 2
                continue
            if c == '"':
                in_str = False
            i += 1
        elif c == '"':
            in_str = True
            out.append(c)
            i += 1
        elif c == "/" and nxt == "*":
            end = text.find("*/", i + 2)
            i = n if end < 0 else end + 2
            out.append(" ")
        elif c == "/" and nxt == "/":
            end = text.find("\n", i)
            i = n if end < 0 else end
        else:
            out.append(c)
            i += 1
    return "".join(out)


def check_text(name, text):
    errors = []
    body = strip_comments(text)
    for call in FORBIDDEN_CALLS:
        if re.search(r"\b(?:devm_)?" + re.escape(call) + r"\s*\(", body):
            errors.append(f"{name}: chamada proibida {call}() sem provider CC/PD")
    for pattern, why in DT_FORBIDDEN:
        if re.search(pattern, body):
            errors.append(f"{name}: {why} ({pattern})")
    for line in body.splitlines():
        m = re.match(r"\s*(CONFIG_[A-Z0-9_]+)\s*=\s*([ym])\b", line)
        if not m:
            continue
        symbol = m.group(1)
        if symbol in CONFIG_ALLOWED_ON:
            continue
        if symbol.startswith(CONFIG_FORBIDDEN_PREFIXES):
            errors.append(f"{name}: {symbol}={m.group(2)} sem provider CC/PD")
    return errors


def default_paths(root):
    paths = []
    usb = root / "drivers" / "usb"
    if usb.is_dir():
        paths += sorted(p for p in usb.rglob("*")
                        if p.suffix in (".c", ".h"))
    dtsi = (root / "arch/arm64/boot/dts/mediatek/mt6899-usb.dtsi")
    paths.append(dtsi)
    configs = root / "arch/arm64/configs"
    if configs.is_dir():
        paths += sorted(configs.glob("*rodin*"))
    return paths


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(pathlib.Path(__file__).resolve().parents[1]))
    ap.add_argument("files", nargs="*")
    args = ap.parse_args(argv)
    paths = [pathlib.Path(f) for f in args.files] or default_paths(
        pathlib.Path(args.root))
    if not paths:
        print("FAIL: nenhum arquivo para varrer (fail-closed)")
        return 1
    errors = []
    for path in paths:
        try:
            text = path.read_text(encoding="utf-8", errors="strict")
        except OSError as exc:
            errors.append(f"{path}: leitura falhou ({exc})")
            continue
        errors += check_text(str(path), text)
    if errors:
        for err in errors:
            print("FAIL:", err)
        return 1
    print(f"PASS: sem porta/role/capability Type-C sem provider "
          f"({len(paths)} arquivo(s), NAO-FLASHABLE HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
