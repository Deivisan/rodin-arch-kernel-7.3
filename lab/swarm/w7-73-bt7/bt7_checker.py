#!/usr/bin/env python3
"""w7-73-bt7: identidade BD_ADDR / privacidade BT (7.3 rodin/MT6899, HW0).

Eixo novo vs w1-73-bt (decisao de transporte chrdev/vhci/uart): aqui o
objeto e a identidade do controller -- estado do BD_ADDR (placeholder,
provisionado redigido, random static), tipo de endereco, RPA/IRK,
persistencia entre reboots e o que isso permite reivindicar no BlueZ.
Referencia: no kernel 6.6 o hci0 sobe como BT 5.3; isso NAO transfere
para o 7.3 (HW=0, NAO-FLASHABLE). Nenhum endereco real entra: so tokens
BD_ADDR_PLACEHOLDER / BD_ADDR_REDACTED. Fail-closed: PASS=0, DEFER=3,
BLOCK=2. authorizes/executes/flashable sempre false.
"""
import argparse
import json
import re
import sys

SCHEMA = "w7-73-bt7/1"
MAX_AGE_S = 86400
RPA_MIN_S, RPA_MAX_S = 60, 3600

TOP = {"schema", "device", "soc", "kernel", "flashable", "authorizes",
       "executes", "reference_66", "bd_addr", "privacy", "bluez",
       "safety", "claims", "provenance"}
SECTIONS = {
    "reference_66": {"hci0_observed", "bt_version", "transferable_to_73"},
    "bd_addr": {"state", "value_token", "address_type", "source",
                "persisted_across_reboot", "unique_per_unit",
                "collision_check_done"},
    "privacy": {"irk_present_redacted", "irk_logged", "ltk_logged",
                "csrk_logged", "identity_exposed_in_logs", "rpa_rotation_s"},
    "bluez": {"adapter_claimed_ready", "pairable_claimed",
              "discoverable_claimed", "bonding_persistence_claimed"},
    "safety": {"radio_opened", "pairing_attempted",
               "address_written_to_nvram", "firmware_written",
               "flash_attempted", "ufs_written", "dl0_playback"},
    "claims": {"hw_validated", "placar_hw_pct", "hci0_73_claimed",
               "bt53_on_73_claimed"},
    "provenance": {"source", "age_s", "atomic_swap", "redacted"},
}
BOOLS = {
    "reference_66": {"hci0_observed", "transferable_to_73"},
    "bd_addr": {"persisted_across_reboot", "unique_per_unit",
                "collision_check_done"},
    "privacy": {"irk_present_redacted", "irk_logged", "ltk_logged",
                "csrk_logged", "identity_exposed_in_logs"},
    "bluez": {"adapter_claimed_ready", "pairable_claimed",
              "discoverable_claimed", "bonding_persistence_claimed"},
    "safety": SECTIONS["safety"],
    "claims": {"hw_validated", "hci0_73_claimed", "bt53_on_73_claimed"},
    "provenance": {"atomic_swap", "redacted"},
}
STATES = {"placeholder", "provisioned_redacted", "random_static_redacted"}
ADDR_TYPES = {"unassigned", "public", "random_static", "resolvable_private"}
SOURCES = {"unprovisioned", "nvram_factory", "emi_pinned",
           "generated_persisted"}
LEAK = [
    re.compile(r"(?i)\b(?:[0-9a-f]{2}[:-]){5}[0-9a-f]{2}\b"),      # MAC literal
    re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b"),                     # IPv4
    re.compile(r"/(?:home|root|Users)/"),                            # caminho pessoal
    re.compile(r"(?i)\b(?:password|passwd|secret|api[_-]?key|token\s*[:=]\s*\S+)"),
]


def _is_bool(v):
    return isinstance(v, bool)


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def check(ev):
    """Retorna (verdict, [motivos]) com verdict em PASS/DEFER/BLOCK."""
    block, defer = [], []
    if not isinstance(ev, dict):
        return "BLOCK", ["G0: evidencia nao e objeto"]
    blob = json.dumps(ev, sort_keys=True)
    for pat in LEAK:
        if pat.search(blob):
            block.append("G0: vazamento (endereco/IP/caminho/segredo)")
            break
    if set(ev) != TOP:
        block.append("G0: chaves de topo exatas exigidas")
        return "BLOCK", block
    for sec, keys in SECTIONS.items():
        if not isinstance(ev[sec], dict) or set(ev[sec]) != keys:
            block.append(f"G0: secao {sec} com chaves exatas exigidas")
    if block:
        return "BLOCK", block
    for sec, fields in BOOLS.items():
        for f in fields:
            if not _is_bool(ev[sec][f]):
                block.append(f"G0: {sec}.{f} deve ser bool (nao int/str)")
    for f in ("flashable", "authorizes", "executes"):
        if ev[f] is not False:
            block.append(f"G0: {f} deve ser false")
    if block:
        return "BLOCK", block

    # G1 identidade + referencia 6.6 nao transferivel
    if ev["schema"] != SCHEMA or ev["device"] != "rodin" \
            or ev["soc"] != "mt6899" or ev["kernel"] != "7.3":
        block.append("G1: schema/device/soc/kernel divergem")
    ref = ev["reference_66"]
    if ref["hci0_observed"] is not True or ref["bt_version"] != "5.3":
        block.append("G1: referencia 6.6 e hci0 BT 5.3")
    if ref["transferable_to_73"]:
        block.append("G1: hci0 5.3 do 6.6 nao transfere p/ 7.3 (HW0)")

    # G2 estado do BD_ADDR coerente (placeholder nunca PASS)
    bd, bz, pv = ev["bd_addr"], ev["bluez"], ev["privacy"]
    if bd["state"] not in STATES or bd["address_type"] not in ADDR_TYPES \
            or bd["source"] not in SOURCES:
        block.append("G2: state/address_type/source fora do vocabulario")
    elif bd["state"] == "placeholder":
        if bd["value_token"] != "BD_ADDR_PLACEHOLDER" \
                or bd["source"] != "unprovisioned" \
                or bd["address_type"] != "unassigned":
            block.append("G2: placeholder exige token/source/type de placeholder")
        if bd["unique_per_unit"] or bd["persisted_across_reboot"]:
            block.append("G2: placeholder nao e unico nem persistido")
        if any(bz.values()):
            block.append("G2: placeholder nao sustenta claim BlueZ")
        else:
            defer.append("G2: BD_ADDR placeholder: provisionamento pendente")
    else:
        if bd["value_token"] != "BD_ADDR_REDACTED":
            block.append("G2: endereco provisionado so como token redigido")
        if bd["address_type"] == "unassigned" or bd["source"] == "unprovisioned":
            block.append("G2: provisionado exige tipo e fonte reais (redigidos)")
        if bd["state"] == "provisioned_redacted":
            if bd["source"] not in ("nvram_factory", "emi_pinned"):
                block.append("G2: provisionado vem de NVRAM/EMI, nao gerado")
            if bd["address_type"] == "random_static":
                block.append("G2: random_static e estado proprio, nao provisionado")
        if bd["state"] == "random_static_redacted":
            if bd["source"] != "generated_persisted" \
                    or bd["address_type"] != "random_static":
                block.append("G2: random static exige generated_persisted")
        if not bd["unique_per_unit"]:
            block.append("G2: endereco nao unico colide entre unidades")
        if not bd["collision_check_done"]:
            defer.append("G2: checagem de colisao de BD_ADDR pendente")

    # G3 privacidade: RPA exige IRK; chave nunca logada/exposta
    if pv["irk_logged"] or pv["ltk_logged"] or pv["csrk_logged"] \
            or pv["identity_exposed_in_logs"]:
        block.append("G3: IRK/LTK/CSRK/identidade nunca em log")
    rot = pv["rpa_rotation_s"]
    if bd["address_type"] == "resolvable_private":
        if not pv["irk_present_redacted"]:
            block.append("G3: RPA sem IRK (redigida) e irresoluvel")
        if not _is_int(rot) or not (RPA_MIN_S <= rot <= RPA_MAX_S):
            block.append("G3: rotacao RPA fora de 60..3600 s")
    elif rot is not None:
        block.append("G3: rotacao RPA so com resolvable_private")

    # G4 persistencia x bonding: endereco que muda quebra bond
    if bd["state"] != "placeholder" and not bd["persisted_across_reboot"]:
        if bz["bonding_persistence_claimed"] or bz["pairable_claimed"]:
            block.append("G4: sem persistencia nao ha bonding/pareamento estavel")
        else:
            defer.append("G4: persistencia do BD_ADDR pendente")
    if bz["bonding_persistence_claimed"] and bd["address_type"] == "resolvable_private" \
            and not pv["irk_present_redacted"]:
        block.append("G4: bonding com RPA exige IRK p/ resolucao")
    if bz["discoverable_claimed"] and not bz["adapter_claimed_ready"]:
        block.append("G4: discoverable sem adapter ready e incoerente")

    # G5 seguranca fisica: nada executado nesta lane
    if any(ev["safety"].values()):
        block.append("G5: acao fisica declarada (radio/pareamento/NVRAM/flash/UFS/DL0)")

    # G6 claims HW0
    cl = ev["claims"]
    if cl["hw_validated"] or cl["hci0_73_claimed"] or cl["bt53_on_73_claimed"]:
        block.append("G6: claim de HW/hci0/BT5.3 no 7.3 com HW=0")
    if not _is_int(cl["placar_hw_pct"]) or cl["placar_hw_pct"] != 0:
        block.append("G6: placar_hw_pct deve ser int 0")

    # G7 proveniencia fresca, atomica, redigida
    pr = ev["provenance"]
    if pr["source"] != "offline_inventory" or not pr["atomic_swap"] \
            or not pr["redacted"]:
        block.append("G7: proveniencia offline/atomica/redigida exigida")
    if not _is_int(pr["age_s"]) or not (0 <= pr["age_s"] <= MAX_AGE_S):
        block.append("G7: age_s fora de 0..86400")

    if block:
        return "BLOCK", block + defer
    if defer:
        return "DEFER", defer
    return "PASS", ["plano offline coerente; segue NAO-FLASHABLE HW=0"]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("evidence", nargs="?")
    ap.add_argument("--fixtures")
    ap.add_argument("--log", action="store_true")
    args = ap.parse_args(argv)
    if args.fixtures:
        data = json.load(open(args.fixtures, encoding="utf-8"))
        bad = 0
        for fx in data["fixtures"]:
            verdict, reasons = check(fx["evidence"])
            ok = verdict == fx["expect"]
            bad += 0 if ok else 1
            if args.log or not ok:
                print(f"{fx['name']}: {verdict} (esperado {fx['expect']}) "
                      f"{'; '.join(reasons)}")
        print(f"fixtures: {len(data['fixtures']) - bad}/{len(data['fixtures'])} ok")
        return 0 if bad == 0 else 2
    if not args.evidence:
        ap.error("evidence ou --fixtures exigido")
    verdict, reasons = check(json.load(open(args.evidence, encoding="utf-8")))
    print(f"{verdict} NAO-FLASHABLE HW=0 authorizes=false")
    for r in reasons:
        print(f" - {r}")
    return {"PASS": 0, "DEFER": 3, "BLOCK": 2}[verdict]


if __name__ == "__main__":
    sys.exit(main())
