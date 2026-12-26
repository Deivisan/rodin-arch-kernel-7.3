#!/usr/bin/env python3
"""Gera fixtures pass-*/fail-* da lane w7-73-nfc7 (uma violacao/arquivo)."""
import copy
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "fixtures")

BASE = {
    "lane": "w7-73-nfc7", "kernel": "7.3", "flashable": False,
    "authorizes": False, "hw_evidence": 0,
    "device": {
        "node": "/dev/nq-nci", "driver": "nxp_i2c", "bus": "i2c",
        "ese_present": False, "nfcee": ["host"],
        "permissions": "0660", "owner": "nfc", "group": "nfc",
        "open": {"exclusive": True, "max_openers": 1, "blocking": True,
                 "nonblocking": True},
        "framing": {"header_bytes": 3, "length_field_offset": 2,
                    "length_includes_header": False,
                    "max_payload_bytes": 255, "max_packet_bytes": 258,
                    "read_whole_packet": True, "write_atomic": True,
                    "mt_values": [0, 1, 2, 3], "gid_max": 15,
                    "oid_max": 63},
        "poll_events": ["in", "err", "hup"],
        "ioctls": [
            {"name": "nfc7_reset", "direction": "none", "arg_bytes": 0},
            {"name": "nfc7_set_power", "direction": "in", "arg_bytes": 4},
            {"name": "nfc7_get_info", "direction": "out", "arg_bytes": 16},
        ],
        "errors": [
            {"condition": "second-open", "errno": -16},
            {"condition": "oversize-write", "errno": -90},
            {"condition": "bad-header", "errno": -22},
            {"condition": "i2c-nack", "errno": -5},
            {"condition": "io-timeout", "errno": -110},
            {"condition": "suspended-io", "errno": -11},
        ],
        "power": {"suspend_blocks_io": True, "wake_on_irq": True,
                  "resume_requires_reopen": False},
    },
}


def dev(d):
    return d["device"]


PASSES = {
    "pass-minimo.json": lambda d: None,
    "pass-uicc-sem-ese.json": lambda d: dev(d).update(
        nfcee=["host", "uicc"], permissions="0640"),
    "pass-payload-curto-reopen.json": lambda d: (
        dev(d)["framing"].update(max_payload_bytes=64,
                                 max_packet_bytes=67),
        dev(d)["power"].update(resume_requires_reopen=True),
        dev(d).update(poll_events=["in", "out", "err"])),
}

FAILS = {
    "fail-authorizes-true.json": lambda d: d.update(authorizes=True),
    "fail-authorizes-string.json": lambda d: d.update(authorizes="false"),
    "fail-flashable-true.json": lambda d: d.update(flashable=True),
    "fail-hw-bool.json": lambda d: d.update(hw_evidence=True),
    "fail-kernel-66.json": lambda d: d.update(kernel="6.6"),
    "fail-chave-desconhecida.json": lambda d: d.update(extra=1),
    "fail-no-errado.json": lambda d: dev(d).update(node="/dev/nfc0"),
    "fail-driver-generico.json": lambda d: dev(d).update(driver="nci_i2c"),
    "fail-bus-spi.json": lambda d: dev(d).update(bus="spi"),
    "fail-ese-presente.json": lambda d: dev(d).update(ese_present=True),
    "fail-nfcee-ese.json": lambda d: dev(d).update(nfcee=["host", "ese"]),
    "fail-nfcee-sem-host.json": lambda d: dev(d).update(nfcee=["uicc"]),
    "fail-permissao-mundo.json": lambda d: dev(d).update(permissions="0666"),
    "fail-permissao-0600.json": lambda d: dev(d).update(permissions="0600"),
    "fail-owner-root.json": lambda d: dev(d).update(owner="root"),
    "fail-open-nao-exclusivo.json": lambda d: dev(d)["open"].update(
        exclusive=False),
    "fail-open-dois-openers.json": lambda d: dev(d)["open"].update(
        max_openers=2),
    "fail-open-max-bool.json": lambda d: dev(d)["open"].update(
        max_openers=True),
    "fail-header-2-bytes.json": lambda d: dev(d)["framing"].update(
        header_bytes=2),
    "fail-length-inclui-header.json": lambda d: dev(d)["framing"].update(
        length_includes_header=True),
    "fail-payload-256.json": lambda d: dev(d)["framing"].update(
        max_payload_bytes=256, max_packet_bytes=259),
    "fail-pacote-inconsistente.json": lambda d: dev(d)["framing"].update(
        max_packet_bytes=255),
    "fail-read-parcial.json": lambda d: dev(d)["framing"].update(
        read_whole_packet=False),
    "fail-mt-sem-notification.json": lambda d: dev(d)["framing"].update(
        mt_values=[0, 1, 2]),
    "fail-mt-duplicado.json": lambda d: dev(d)["framing"].update(
        mt_values=[0, 1, 2, 3, 3]),
    "fail-gid-max-16.json": lambda d: dev(d)["framing"].update(gid_max=16),
    "fail-poll-sem-err.json": lambda d: dev(d).update(poll_events=["in"]),
    "fail-poll-duplicado.json": lambda d: dev(d).update(
        poll_events=["in", "err", "err"]),
    "fail-ioctl-sem-prefixo.json": lambda d: dev(d)["ioctls"][0].update(
        name="reset"),
    "fail-ioctl-ese.json": lambda d: dev(d)["ioctls"].append(
        {"name": "nfc7_ese_open", "direction": "none", "arg_bytes": 0}),
    "fail-ioctl-duplicado.json": lambda d: dev(d)["ioctls"].append(
        dict(dev(d)["ioctls"][0])),
    "fail-ioctl-none-com-arg.json": lambda d: dev(d)["ioctls"][0].update(
        arg_bytes=4),
    "fail-errno-trocado.json": lambda d: dev(d)["errors"][0].update(
        errno=-11),
    "fail-errno-positivo.json": lambda d: dev(d)["errors"][3].update(
        errno=5),
    "fail-erro-faltando.json": lambda d: dev(d)["errors"].pop(),
    "fail-suspend-nao-bloqueia.json": lambda d: dev(d)["power"].update(
        suspend_blocks_io=False),
    "fail-sem-wake-irq.json": lambda d: dev(d)["power"].update(
        wake_on_irq=False),
}


def main():
    os.makedirs(OUT, exist_ok=True)
    for group in (PASSES, FAILS):
        for name, mut in group.items():
            doc = copy.deepcopy(BASE)
            mut(doc)
            with open(os.path.join(OUT, name), "w", encoding="utf-8") as fh:
                json.dump(doc, fh, indent=1, ensure_ascii=False)
                fh.write("\n")
    print(f"{len(PASSES)} pass + {len(FAILS)} fail em fixtures/")


if __name__ == "__main__":
    main()
