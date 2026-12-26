#!/usr/bin/env python3
"""Gera fixtures pass-*/fail-* (uma violacao por fail). NAO-FLASHABLE."""
import copy
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "fixtures")

STEPS_FULL = [
    {"phase": p, "timeout_ms": t} for p, t in [
        ("core-reset", 500), ("core-init", 1000), ("config-set", 500),
        ("routing-set", 500), ("rf-discover", 5000),
        ("rf-activate", 1000), ("data-exchange", 3000),
        ("rf-deactivate", 500), ("idle", 100)]]
STEPS_MIN = [s for s in STEPS_FULL
             if s["phase"] not in ("config-set", "rf-activate",
                                   "data-exchange")]


def base():
    return {
        "lane": "w3-73-nfc3", "kernel": "7.3", "flashable": False,
        "authorizes": False, "hw_evidence": 0,
        "session": {
            "steps": copy.deepcopy(STEPS_MIN),
            "discovery": [{"tech": "nfc-a", "mode": "poll",
                           "bitrate_kbps": 106}],
            "routing": [{"kind": "protocol", "value": "t2t",
                         "destination": "host", "priority": 10}],
            "power_states": {
                "screen-off": {"discovery": False,
                               "listen_routing": "none"},
                "screen-on-locked": {"discovery": False,
                                     "listen_routing": "none"},
                "screen-on-unlocked": {"discovery": True,
                                       "listen_routing": "none"}},
            "rf_interfaces": [{"name": "frame",
                               "max_payload_bytes": 512}],
        }}


def completo():
    d = base()
    s = d["session"]
    s["steps"] = copy.deepcopy(STEPS_FULL)
    s["discovery"] = [
        {"tech": "nfc-a", "mode": "poll", "bitrate_kbps": 106},
        {"tech": "nfc-b", "mode": "poll", "bitrate_kbps": 212},
        {"tech": "nfc-a", "mode": "listen", "bitrate_kbps": 106},
        {"tech": "nfc-f", "mode": "listen", "bitrate_kbps": 212}]
    s["routing"] = [
        {"kind": "protocol", "value": "iso-dep",
         "destination": "host", "priority": 10},
        {"kind": "technology", "value": "nfc-a",
         "destination": "ese", "priority": 20},
        {"kind": "aid", "value": "A0000000041010",
         "destination": "ese", "priority": 5}]
    s["power_states"] = {
        "screen-off": {"discovery": False, "listen_routing": "ese"},
        "screen-on-locked": {"discovery": False,
                             "listen_routing": "ese"},
        "screen-on-unlocked": {"discovery": True,
                               "listen_routing": "ese"}}
    s["rf_interfaces"] = [{"name": "frame", "max_payload_bytes": 512},
                          {"name": "iso-dep",
                           "max_payload_bytes": 1024}]
    return d


def uicc_nfcdep():
    d = completo()
    s = d["session"]
    s["discovery"].append({"tech": "nfc-f", "mode": "poll",
                           "bitrate_kbps": 424})
    s["routing"] = [
        {"kind": "protocol", "value": "nfc-dep",
         "destination": "host", "priority": 10},
        {"kind": "technology", "value": "nfc-f",
         "destination": "uicc", "priority": 30}]
    s["power_states"]["screen-off"]["listen_routing"] = "uicc"
    s["power_states"]["screen-on-locked"]["listen_routing"] = "uicc"
    s["power_states"]["screen-on-unlocked"]["listen_routing"] = "uicc"
    s["rf_interfaces"] = [{"name": "nfc-dep",
                           "max_payload_bytes": 255}]
    return d


def mut(fn, src=base):
    d = src()
    fn(d)
    return d


S = lambda d: d["session"]  # noqa: E731

FIXTURES = {
    "pass-minimo": base(),
    "pass-completo-ese-aid": completo(),
    "pass-uicc-nfc-dep": uicc_nfcdep(),
    "fail-flashable-true": mut(lambda d: d.update(flashable=True)),
    "fail-authorizes-string": mut(lambda d: d.update(authorizes="false")),
    "fail-hw-bool": mut(lambda d: d.update(hw_evidence=False)),
    "fail-kernel-66": mut(lambda d: d.update(kernel="6.6")),
    "fail-chave-desconhecida": mut(lambda d: d.update(extra=1)),
    "fail-steps-fora-de-ordem": mut(lambda d: S(d)["steps"].reverse()),
    "fail-steps-sem-reset": mut(
        lambda d: S(d).update(steps=S(d)["steps"][1:])),
    "fail-steps-sem-idle": mut(
        lambda d: S(d).update(steps=S(d)["steps"][:-1])),
    "fail-steps-fase-duplicada": mut(
        lambda d: S(d)["steps"].insert(1, dict(S(d)["steps"][0]))),
    "fail-steps-fase-desconhecida": mut(
        lambda d: S(d)["steps"][0].update(phase="fw-download")),
    "fail-data-sem-activate": mut(
        lambda d: S(d)["steps"].insert(
            5, {"phase": "data-exchange", "timeout_ms": 1000})),
    "fail-timeout-reset-longo": mut(
        lambda d: S(d)["steps"][0].update(timeout_ms=5000)),
    "fail-timeout-bool": mut(
        lambda d: S(d)["steps"][0].update(timeout_ms=True)),
    "fail-discovery-vazio": mut(lambda d: S(d).update(discovery=[])),
    "fail-discovery-sem-poll": mut(
        lambda d: S(d)["discovery"][0].update(mode="listen")),
    "fail-discovery-par-duplicado": mut(
        lambda d: S(d)["discovery"].append(dict(S(d)["discovery"][0]))),
    "fail-bitrate-invalido-nfcv": mut(lambda d: S(d)["discovery"][0]
                                      .update(tech="nfc-v",
                                              bitrate_kbps=106)),
    "fail-bitrate-string": mut(
        lambda d: S(d)["discovery"][0].update(bitrate_kbps="106")),
    "fail-routing-vazio": mut(lambda d: S(d).update(routing=[])),
    "fail-routing-sem-host": mut(
        lambda d: S(d)["routing"][0].update(destination="ese"),
        completo),
    "fail-routing-prioridade-duplicada": mut(
        lambda d: S(d)["routing"][1].update(priority=10), completo),
    "fail-routing-prioridade-zero": mut(
        lambda d: S(d)["routing"][0].update(priority=0)),
    "fail-routing-duplicada": mut(
        lambda d: S(d)["routing"].append(
            {**S(d)["routing"][0], "priority": 99})),
    "fail-aid-minusculo": mut(
        lambda d: S(d)["routing"][2].update(value="a0000000041010"),
        completo),
    "fail-aid-sem-iso-dep": mut(
        lambda d: S(d)["routing"][0].update(value="t4t"), completo),
    "fail-technology-sem-listen": mut(
        lambda d: S(d)["routing"][1].update(value="nfc-b"), completo),
    "fail-ese-sem-listen": mut(
        lambda d: S(d)["routing"].append(
            {"kind": "protocol", "value": "t4t",
             "destination": "ese", "priority": 40})),
    "fail-power-unlocked-sem-discovery": mut(
        lambda d: S(d)["power_states"]["screen-on-unlocked"]
        .update(discovery=False)),
    "fail-power-screen-off-discovery": mut(
        lambda d: S(d)["power_states"]["screen-off"]
        .update(discovery=True)),
    "fail-power-screen-off-host": mut(
        lambda d: S(d)["power_states"]["screen-off"]
        .update(listen_routing="host"), completo),
    "fail-power-nao-monotono": mut(
        lambda d: S(d)["power_states"]["screen-on-locked"]
        .update(listen_routing="none"), completo),
    "fail-power-ese-sem-rota": mut(
        lambda d: S(d)["power_states"]["screen-on-unlocked"]
        .update(listen_routing="ese")),
    "fail-power-discovery-int": mut(
        lambda d: S(d)["power_states"]["screen-on-unlocked"]
        .update(discovery=1)),
    "fail-rf-iso-dep-sem-poll-ab": mut(
        lambda d: (S(d)["discovery"][0].update(tech="nfc-f",
                                               bitrate_kbps=212),
                   S(d).update(rf_interfaces=[
                       {"name": "iso-dep", "max_payload_bytes": 512}]))),
    "fail-rf-nfc-dep-sem-listen": mut(
        lambda d: S(d).update(rf_interfaces=[
            {"name": "nfc-dep", "max_payload_bytes": 255}])),
    "fail-rf-rota-sem-interface": mut(
        lambda d: S(d).update(rf_interfaces=[
            {"name": "frame", "max_payload_bytes": 512}]), completo),
    "fail-rf-payload-bool": mut(
        lambda d: S(d)["rf_interfaces"][0]
        .update(max_payload_bytes=True)),
    "fail-session-chave-extra": mut(lambda d: S(d).update(extra=1)),
}


def main():
    os.makedirs(OUT, exist_ok=True)
    for name, doc in sorted(FIXTURES.items()):
        with open(os.path.join(OUT, name + ".json"), "w",
                  encoding="utf-8") as fh:
            json.dump(doc, fh, indent=1, ensure_ascii=False)
            fh.write("\n")
    print(f"{len(FIXTURES)} fixtures em {OUT}")


if __name__ == "__main__":
    main()
