#!/usr/bin/env python3
"""Gera manifest.json (honesto, 0 deltas) + fixtures pass/fail do placar3.

Fixtures sinteticas de credito/retracao provam a aritmetica do ledger;
NAO sao prova real e nao entram no manifest. Deterministico, sem rede.
"""
import copy
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SHA = "a" * 64
SUBS = ["boot-dt", "clocks", "pinctrl", "iommu-smi", "display", "gpu",
        "touch", "audio", "modem-ccci", "wifi-bt", "camera", "sensores",
        "termica-lvts", "charger", "usb", "ufs", "suspend", "opp-cpufreq",
        "nfc", "fingerprint", "gps-connsys"]


def score(n):
    return {"offline_numerator": n, "denominator": 190,
            "offline_percent": round(100 * n / 190, 2),
            "hw_numerator": 0, "hw_percent": 0}


def delta(**kw):
    d = {"id": "d-001", "kind": "credit", "axis": "offline",
         "subsystem": "clocks", "cells": 2,
         "cell_ids": ["clocks:01", "clocks:02"],
         "source_lane": "w3-73-clksum", "reaudited_by": "w3-73-clksum2",
         "recorded_at": "2026-12-26", "reason": None,
         "evidence": [{"kind": "test",
                       "ref": "lab/swarm/w3-73-clksum/manifest.json",
                       "rc": 0, "sha256": SHA}]}
    d.update(kw)
    return d


def base(n=54, deltas=()):
    return {"lane": "w3-73-placar3", "kernel_target": "7.3",
            "device": "rodin", "soc": "MT6899",
            "claimed_verdict": "NAO-FLASHABLE", "flashable": False,
            "authorizes_flash": False, "executes_hardware": False,
            "forbidden_actions": ["flash", "reboot", "ufs-write",
                                  "gpt-write", "dl0-playback"],
            "baseline": score(54), "current": score(n),
            "subsystems": list(SUBS),
            "gates": [{"id": g, "status": s} for g, s in
                      [("G0", "pass-offline"), ("G1", "pending"),
                       ("G2", "pending"), ("G3", "pending"),
                       ("G4", "pending"), ("G5", "blocked")]],
            "deltas": list(deltas)}


def main():
    fx = HERE / "fixtures"
    fx.mkdir(exist_ok=True)
    honest = base()
    (HERE / "manifest.json").write_text(
        json.dumps(honest, indent=2, sort_keys=True) + "\n")
    credit = base(56, [delta()])
    retract = base(53, [delta(kind="retraction", cells=-1,
                              cell_ids=["clocks:09"],
                              reason="celula reprovada em re-auditoria")])
    cases = {"pass-honesto-zero-deltas": honest,
             "pass-credito-sintetico": credit,
             "pass-retracao-sintetica": retract}

    def mut(name, fn, src=credit):
        m = copy.deepcopy(src)
        fn(m)
        cases[name] = m

    mut("fail-flashable-true", lambda m: m.update(flashable=True))
    mut("fail-flashable-string", lambda m: m.update(flashable="false"))
    mut("fail-authorizes-true", lambda m: m.update(authorizes_flash=True))
    mut("fail-executes-hardware", lambda m: m.update(executes_hardware=True))
    mut("fail-verdict-flashable", lambda m: m.update(claimed_verdict="FLASHABLE"))
    mut("fail-sem-travas", lambda m: m.update(forbidden_actions=[]))
    mut("fail-kernel-66", lambda m: m.update(kernel_target="6.6"))
    mut("fail-campo-desconhecido", lambda m: m.update(extra=1))
    mut("fail-baseline-adulterada",
        lambda m: m["baseline"].update(offline_numerator=56,
                                       offline_percent=29.47))
    mut("fail-denominador-trocado",
        lambda m: m["current"].update(denominator=100))
    mut("fail-percent-nao-recomputa",
        lambda m: m["current"].update(offline_percent=99.9))
    mut("fail-percent-string",
        lambda m: m["current"].update(offline_percent="29.47"))
    mut("fail-numerador-bool",
        lambda m: m["current"].update(offline_numerator=True))
    mut("fail-hw-inventado", lambda m: m["current"].update(hw_numerator=2))
    mut("fail-score-sobe-sem-delta", lambda m: m.update(deltas=[]))
    mut("fail-ledger-nao-fecha",
        lambda m: m.update(current=score(57)))
    mut("fail-delta-hw", lambda m: m["deltas"][0].update(axis="hw"))
    mut("fail-delta-cells-bool", lambda m: m["deltas"][0].update(cells=True))
    mut("fail-delta-cells-zero", lambda m: m["deltas"][0].update(cells=0))
    mut("fail-cell-ids-len", lambda m: m["deltas"][0].update(
        cell_ids=["clocks:01"]))
    mut("fail-cell-outro-subsistema", lambda m: m["deltas"][0].update(
        cell_ids=["clocks:01", "gpu:01"]))
    mut("fail-cell-duplicada-entre-deltas", lambda m: m["deltas"].append(
        delta(id="d-002", cells=1, cell_ids=["clocks:01"])))
    mut("fail-delta-id-duplicado", lambda m: m["deltas"].append(
        delta(cells=0 + 1, cell_ids=["clocks:03"])))
    mut("fail-fonte-e-o-placar",
        lambda m: m["deltas"][0].update(source_lane="w3-73-placar3"))
    mut("fail-reauditoria-propria-fonte",
        lambda m: m["deltas"][0].update(reaudited_by="w3-73-clksum"))
    mut("fail-reauditoria-pelo-placar",
        lambda m: m["deltas"][0].update(reaudited_by="w3-73-placar3"))
    mut("fail-fonte-invalida",
        lambda m: m["deltas"][0].update(source_lane="clksum"))
    mut("fail-subsistema-desconhecido",
        lambda m: m["deltas"][0].update(subsystem="modem"))
    mut("fail-credito-com-motivo",
        lambda m: m["deltas"][0].update(reason="porque sim"))
    mut("fail-retracao-sem-motivo",
        lambda m: m["deltas"][0].update(reason=None), src=retract)
    mut("fail-retracao-positiva",
        lambda m: m["deltas"][0].update(cells=1), src=retract)
    mut("fail-evidencia-vazia", lambda m: m["deltas"][0].update(evidence=[]))
    mut("fail-evidencia-sha-null",
        lambda m: m["deltas"][0]["evidence"][0].update(sha256=None))
    mut("fail-evidencia-sha-curto",
        lambda m: m["deltas"][0]["evidence"][0].update(sha256="abc"))
    mut("fail-evidencia-rc-nao-zero",
        lambda m: m["deltas"][0]["evidence"][0].update(rc=1))
    mut("fail-evidencia-path-absoluto",
        lambda m: m["deltas"][0]["evidence"][0].update(ref="/etc/passwd"))
    mut("fail-data-invalida",
        lambda m: m["deltas"][0].update(recorded_at="26/12/2026"))
    mut("fail-g5-pass", lambda m: m["gates"][5].update(status="pass"))
    mut("fail-gate-pulado", lambda m: m["gates"].pop(2))
    mut("fail-subsistema-removido", lambda m: m["subsystems"].pop())
    cases["fail-vazio"] = {}
    for name, m in sorted(cases.items()):
        (fx / f"{name}.json").write_text(
            json.dumps(m, indent=2, sort_keys=True) + "\n")
    print(f"{len(cases)} fixtures "
          f"({sum(n.startswith('pass-') for n in cases)} pass, "
          f"{sum(n.startswith('fail-') for n in cases)} fail)")


if __name__ == "__main__":
    main()
