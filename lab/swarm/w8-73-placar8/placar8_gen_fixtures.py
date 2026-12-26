#!/usr/bin/env python3
"""Gera manifest.json (cadeia real, delta 0) + fixtures pass/fail.

Cadeia real: snapshots que nao moveram o numero (w1 pin, w3 ledger,
w5 representacao, w8 esta lane) -- todos 54/190, HW 0, delta 0.
Fixture pass sintetica com delta +1 e prova pinada prova a aritmetica;
NAO e prova real e nao entra no manifest.
"""
import copy
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from placar8_core import (BASELINE_CELLS, DENOMINATOR, HW_CELLS, KERNEL,
                          SCHEMA, VERDICT, build_chain, check_manifest,
                          link_hash, make_link, pct_x100)

REAL_SPECS = [("w1-73-placar", 0, None), ("w3-73-placar3", 0, None),
              ("w5-73-placar5", 0, None), ("w8-73-placar8", 0, None)]
FAKE_EVIDENCE = {"ref": "lab/swarm/w9-73-exemplo/evidencia.json", "rc": 0,
                 "sha256": "a" * 64}


def manifest(links):
    head = links[-1]
    return {"schema": SCHEMA, "kernel": KERNEL, "verdict": VERDICT,
            "authorizes": False, "denominator": DENOMINATOR,
            "offline_cells": head["offline_cells"], "hw_cells": HW_CELLS,
            "pct_x100": head["pct_x100"], "links": links}


def main():
    base = manifest(build_chain(REAL_SPECS))
    assert check_manifest(base) == [], check_manifest(base)
    (HERE / "manifest.json").write_text(json.dumps(base, indent=2) + "\n")

    # pass sintetico: +1 celula COM prova pinada (55/190 = 28,95%)
    links = build_chain(REAL_SPECS + [("w9-73-placar9", 1, FAKE_EVIDENCE)])
    passes = {"pass-manifest": base, "pass-delta-com-prova": manifest(links)}

    def mut(fn):
        m = copy.deepcopy(base)
        fn(m)
        return m

    def rehash_from(m, i):
        """Recalcula prev dos elos >= i (atacante que refaz a cadeia)."""
        for j in range(i, len(m["links"])):
            if j:
                m["links"][j]["prev_sha256"] = link_hash(m["links"][j - 1])

    fails = {
        # reescrita retroativa: muda elo antigo sem refazer os seguintes
        "fail-reescrita-retroativa": mut(
            lambda m: m["links"][1].update(lane="w3-73-placar9")),
        # reordenacao de elos
        "fail-reordenacao": mut(
            lambda m: m["links"].__setitem__(slice(1, 3),
                                             [m["links"][2], m["links"][1]])),
        # gap: remove elo do meio
        "fail-gap": mut(lambda m: m["links"].pop(2)),
        # bifurcacao: dois elos com mesmo prev
        "fail-bifurcacao": mut(lambda m: m["links"].append(
            make_link(4, "w9-73-placar9", 54, 0, None,
                      m["links"][3]["prev_sha256"]))),
        # insercao retroativa com seq deslocado
        "fail-insercao-retroativa": mut(lambda m: m["links"].insert(
            1, make_link(1, "w2-73-placar2", 54, 0, None,
                         link_hash(m["links"][0])))),
        # genesis adulterada (baseline inflada, cadeia refeita)
        "fail-genesis-inflada": mut(lambda m: (
            m["links"][0].update(offline_cells=55, pct_x100=pct_x100(55)),
            rehash_from(m, 1))),
        "fail-genesis-prev": mut(
            lambda m: (m["links"][0].update(prev_sha256="f" * 64),
                       rehash_from(m, 1))),
        # delta sem prova, cadeia refeita (hash ok, regra nao)
        "fail-delta-sem-prova": mut(lambda m: (
            m["links"].append(make_link(4, "w9-73-placar9", 55, 1, None,
                                        link_hash(m["links"][-1]))),
            m.update(offline_cells=55, pct_x100=pct_x100(55)))),
        "fail-delta-rc": mut(lambda m: (
            m["links"].append(make_link(
                4, "w9-73-placar9", 55, 1,
                dict(FAKE_EVIDENCE, rc=1), link_hash(m["links"][-1]))),
            m.update(offline_cells=55, pct_x100=pct_x100(55)))),
        "fail-delta-sha-curto": mut(lambda m: (
            m["links"].append(make_link(
                4, "w9-73-placar9", 55, 1,
                dict(FAKE_EVIDENCE, sha256="abc123"),
                link_hash(m["links"][-1]))),
            m.update(offline_cells=55, pct_x100=pct_x100(55)))),
        "fail-delta-ref-absoluta": mut(lambda m: (
            m["links"].append(make_link(
                4, "w9-73-placar9", 55, 1,
                dict(FAKE_EVIDENCE, ref="/tmp/evidencia.json"),
                link_hash(m["links"][-1]))),
            m.update(offline_cells=55, pct_x100=pct_x100(55)))),
        # HW inventado num elo, cadeia refeita
        "fail-hw-inventado": mut(lambda m: (
            m["links"][3].update(hw_cells=1), rehash_from(m, 4))),
        "fail-authorizes-true": mut(lambda m: m.update(authorizes=True)),
        "fail-authorizes-string": mut(lambda m: m.update(authorizes="false")),
        "fail-pct-inflado": mut(lambda m: m.update(pct_x100=2843)),
        "fail-pct-string": mut(lambda m: m.update(pct_x100="28.42")),
        "fail-cells-bool": mut(lambda m: m.update(offline_cells=True)),
        "fail-denominador": mut(lambda m: m.update(denominator=95)),
        "fail-head-divergente": mut(lambda m: m.update(offline_cells=55,
                                                       pct_x100=pct_x100(55))),
        "fail-lane-duplicada": mut(lambda m: (
            m["links"].append(make_link(4, "w8-73-placar8", 54, 0, None,
                                        link_hash(m["links"][-1]))))),
        "fail-chave-desconhecida": mut(lambda m: m.update(extra=1)),
        "fail-vazio": {},
    }
    for name, obj in passes.items():
        assert check_manifest(obj) == [], (name, check_manifest(obj))
        (HERE / "fixtures/pass" / f"{name}.json").write_text(
            json.dumps(obj, indent=2) + "\n")
    for name, obj in fails.items():
        assert check_manifest(obj), name
        (HERE / "fixtures/fail" / f"{name}.json").write_text(
            json.dumps(obj, indent=2) + "\n")
    print(f"manifest 54/190 pct_x100={pct_x100(BASELINE_CELLS)} "
          f"pass={len(passes)} fail={len(fails)}")


if __name__ == "__main__":
    main()
