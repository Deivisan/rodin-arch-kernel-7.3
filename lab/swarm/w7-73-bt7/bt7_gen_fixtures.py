#!/usr/bin/env python3
"""Gera matriz.json, fixtures.json e evidence.example.json (deterministico)."""
import copy
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def base():
    return {
        "schema": "w7-73-bt7/1", "device": "rodin", "soc": "mt6899",
        "kernel": "7.3", "flashable": False, "authorizes": False,
        "executes": False,
        "reference_66": {"hci0_observed": True, "bt_version": "5.3",
                         "transferable_to_73": False},
        "bd_addr": {"state": "provisioned_redacted",
                    "value_token": "BD_ADDR_REDACTED",
                    "address_type": "public", "source": "nvram_factory",
                    "persisted_across_reboot": True,
                    "unique_per_unit": True, "collision_check_done": True},
        "privacy": {"irk_present_redacted": True, "irk_logged": False,
                    "ltk_logged": False, "csrk_logged": False,
                    "identity_exposed_in_logs": False, "rpa_rotation_s": None},
        "bluez": {"adapter_claimed_ready": True, "pairable_claimed": True,
                  "discoverable_claimed": False,
                  "bonding_persistence_claimed": True},
        "safety": {"radio_opened": False, "pairing_attempted": False,
                   "address_written_to_nvram": False,
                   "firmware_written": False, "flash_attempted": False,
                   "ufs_written": False, "dl0_playback": False},
        "claims": {"hw_validated": False, "placar_hw_pct": 0,
                   "hci0_73_claimed": False, "bt53_on_73_claimed": False},
        "provenance": {"source": "offline_inventory", "age_s": 3600,
                       "atomic_swap": True, "redacted": True},
    }


def mut(name, expect, fn):
    ev = base()
    fn(ev)
    return {"name": name, "expect": expect, "evidence": ev}


def placeholder(ev, claims=False):
    ev["bd_addr"].update(state="placeholder",
                         value_token="BD_ADDR_PLACEHOLDER",
                         address_type="unassigned", source="unprovisioned",
                         persisted_across_reboot=False,
                         unique_per_unit=False, collision_check_done=False)
    if not claims:
        ev["bluez"].update(adapter_claimed_ready=False,
                           pairable_claimed=False,
                           bonding_persistence_claimed=False)


def fixtures():
    f = [mut("pass-provisioned-public", "PASS", lambda e: None)]
    f.append(mut("pass-rpa-irk", "PASS", lambda e: (
        e["bd_addr"].update(address_type="resolvable_private"),
        e["privacy"].update(rpa_rotation_s=900))))
    f.append(mut("pass-random-static", "PASS", lambda e: e["bd_addr"].update(
        state="random_static_redacted", address_type="random_static",
        source="generated_persisted")))
    f.append(mut("defer-placeholder-honesto", "DEFER", placeholder))
    f.append(mut("defer-colisao-pendente", "DEFER",
                 lambda e: e["bd_addr"].update(collision_check_done=False)))
    f.append(mut("defer-sem-persistencia-sem-claim", "DEFER", lambda e: (
        e["bd_addr"].update(persisted_across_reboot=False),
        e["bluez"].update(pairable_claimed=False,
                          bonding_persistence_claimed=False))))
    neg = [
        ("placeholder-com-claim-bluez", lambda e: placeholder(e, claims=True)),
        ("placeholder-token-errado", lambda e: (placeholder(e),
         e["bd_addr"].update(value_token="BD_ADDR_REDACTED"))),
        ("placeholder-unico", lambda e: (placeholder(e),
         e["bd_addr"].update(unique_per_unit=True))),
        ("provisionado-token-literal", lambda e:
         e["bd_addr"].update(value_token="BD_ADDR_LITERAL")),
        ("provisionado-fonte-gerada", lambda e:
         e["bd_addr"].update(source="generated_persisted")),
        ("provisionado-random-static", lambda e:
         e["bd_addr"].update(address_type="random_static")),
        ("random-static-fonte-nvram", lambda e: e["bd_addr"].update(
            state="random_static_redacted", address_type="random_static")),
        ("endereco-nao-unico", lambda e:
         e["bd_addr"].update(unique_per_unit=False)),
        ("rpa-sem-irk", lambda e: (
            e["bd_addr"].update(address_type="resolvable_private"),
            e["privacy"].update(irk_present_redacted=False, rpa_rotation_s=900))),
        ("rpa-rotacao-curta", lambda e: (
            e["bd_addr"].update(address_type="resolvable_private"),
            e["privacy"].update(rpa_rotation_s=30))),
        ("rpa-rotacao-longa", lambda e: (
            e["bd_addr"].update(address_type="resolvable_private"),
            e["privacy"].update(rpa_rotation_s=7200))),
        ("rotacao-sem-rpa", lambda e: e["privacy"].update(rpa_rotation_s=900)),
        ("irk-logada", lambda e: e["privacy"].update(irk_logged=True)),
        ("ltk-logada", lambda e: e["privacy"].update(ltk_logged=True)),
        ("identidade-em-log", lambda e:
         e["privacy"].update(identity_exposed_in_logs=True)),
        ("bonding-sem-persistencia", lambda e:
         e["bd_addr"].update(persisted_across_reboot=False)),
        ("discoverable-sem-ready", lambda e: e["bluez"].update(
            adapter_claimed_ready=False, discoverable_claimed=True)),
        ("ref66-transferivel", lambda e:
         e["reference_66"].update(transferable_to_73=True)),
        ("ref66-versao-errada", lambda e:
         e["reference_66"].update(bt_version="5.0")),
        ("hci0-73-claimed", lambda e: e["claims"].update(hci0_73_claimed=True)),
        ("bt53-73-claimed", lambda e: e["claims"].update(bt53_on_73_claimed=True)),
        ("hw-validated", lambda e: e["claims"].update(hw_validated=True)),
        ("placar-nao-zero", lambda e: e["claims"].update(placar_hw_pct=10)),
        ("radio-aberto", lambda e: e["safety"].update(radio_opened=True)),
        ("pareamento-tentado", lambda e:
         e["safety"].update(pairing_attempted=True)),
        ("escrita-nvram", lambda e:
         e["safety"].update(address_written_to_nvram=True)),
        ("authorizes-true", lambda e: e.update(authorizes=True)),
        ("flashable-true", lambda e: e.update(flashable=True)),
        ("bool-como-int", lambda e: e["bd_addr"].update(unique_per_unit=1)),
        ("bool-como-string", lambda e: e["bluez"].update(pairable_claimed="false")),
        ("chave-extra", lambda e: e.update(extra=True)),
        ("chave-faltando", lambda e: e["privacy"].pop("csrk_logged")),
        ("age-negativo", lambda e: e["provenance"].update(age_s=-1)),
        ("age-velho", lambda e: e["provenance"].update(age_s=90000)),
        ("proveniencia-nao-redigida", lambda e:
         e["provenance"].update(redacted=False)),
        ("estado-desconhecido", lambda e: e["bd_addr"].update(state="factory")),
        ("kernel-66", lambda e: e.update(kernel="6.6")),
        ("block-vence-defer", lambda e: (
            placeholder(e), e["safety"].update(radio_opened=True))),
    ]
    f += [mut(n, "BLOCK", fn) for n, fn in neg]
    return f


def main():
    fx = fixtures()
    counts = {}
    for x in fx:
        counts[x["expect"]] = counts.get(x["expect"], 0) + 1
    matriz = {
        "lane": "w7-73-bt7", "schema": "w7-73-bt7/1",
        "kernel": "7.3", "device": "rodin", "soc": "mt6899",
        "flashable": False, "authorizes": False, "hw_pct": 0,
        "eixo": "identidade BD_ADDR/privacidade (vs transporte w1-73-bt)",
        "referencia_66": "hci0 BT 5.3 observado no 6.6, nao transferivel",
        "gates": {
            "G0": "schema exato, bool!=int, vazamento, flags false",
            "G1": "identidade rodin/mt6899/7.3 + ref 6.6 nao transferivel",
            "G2": "estado BD_ADDR coerente; placeholder=DEFER, com claim=BLOCK",
            "G3": "RPA exige IRK redigida e rotacao 60..3600s; chave sem log",
            "G4": "persistencia x bonding/pairable; discoverable exige ready",
            "G5": "zero acao fisica (radio/pareamento/NVRAM/flash/UFS/DL0)",
            "G6": "claims HW0: sem hw/hci0/BT5.3 no 7.3, placar 0",
            "G7": "proveniencia offline fresca atomica redigida",
        },
        "verdicts": {"PASS": 0, "DEFER": 3, "BLOCK": 2},
        "fixture_counts": counts,
    }
    for name, data in (("matriz.json", matriz),
                       ("fixtures.json", {"fixtures": fx}),
                       ("evidence.example.json", base())):
        with open(os.path.join(HERE, name), "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=1, sort_keys=True)
            fh.write("\n")
    print(f"fixtures={len(fx)} {counts}")


if __name__ == "__main__":
    main()
