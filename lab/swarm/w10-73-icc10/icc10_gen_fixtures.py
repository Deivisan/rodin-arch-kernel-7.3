#!/usr/bin/env python3
"""Gera fixtures sinteticas da lane w10-73-icc10 (valores null)."""
import copy
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "fixtures")


def cycle(cons, path, avg=None, peak=None):
    return [
        {"op": "get", "consumer": cons, "path": path},
        {"op": "set_bw", "consumer": cons, "path": path,
         "avg_kbps": avg, "peak_kbps": peak},
        {"op": "enable", "consumer": cons, "path": path},
        {"op": "disable", "consumer": cons, "path": path},
        {"op": "put", "consumer": cons, "path": path},
    ]


def base():
    paths = [
        ("cam_dram", "camera", "camera_master", "dram"),
        ("disp_dram", "display", "display_master", "dram"),
        ("gpu_dram", "gpu", "gpu_master", "dram"),
        ("ufs_dram", "ufs", "ufs_master", "dram"),
    ]
    ops = []
    for name, cons, _, _ in paths:
        ops += cycle(cons, name)
    return {
        "lane": "w10-73-icc10", "kernel": "7.3", "flashable": False,
        "authorizes": False, "hw_evidence": 0, "its_present": False,
        "msi_via_iommu": False,
        "providers": [{"name": "icc_main", "kind": "unknown",
                       "capacity_kbps": None, "source": None,
                       "aggregation_avg": "sum",
                       "aggregation_peak": "max"}],
        "nodes": [{"name": "camera_master", "role": "master"},
                  {"name": "display_master", "role": "master"},
                  {"name": "gpu_master", "role": "master"},
                  {"name": "ufs_master", "role": "master"},
                  {"name": "dram", "role": "slave"}],
        "consumers": [{"name": n} for n in
                      ("camera", "display", "gpu", "ufs")],
        "paths": [{"name": n, "consumer": c, "src": s, "dst": d,
                   "provider": "icc_main", "avg_kbps": None,
                   "peak_kbps": None, "source": None, "tag": None}
                  for n, c, s, d in paths],
        "operations": ops,
    }


def sourced():
    """Sintetico com fonte: so prova agregacao sum/max vs capacity."""
    doc = base()
    doc["providers"][0].update(kind="dvfsrc", capacity_kbps=1000000,
                                source="sintetico:teste")
    votes = [(100000, 200000), (200000, 300000),
             (300000, 400000), (100000, 150000)]
    for p, (avg, peak) in zip(doc["paths"], votes):
        p.update(avg_kbps=avg, peak_kbps=peak, source="sintetico:teste")
    ops = []
    # Todos enabled ao mesmo tempo: soma avg=700k<=1M, max peak=400k.
    for p in doc["paths"]:
        ops += [{"op": "get", "consumer": p["consumer"], "path": p["name"]},
                {"op": "set_bw", "consumer": p["consumer"],
                 "path": p["name"], "avg_kbps": p["avg_kbps"],
                 "peak_kbps": p["peak_kbps"]},
                {"op": "enable", "consumer": p["consumer"],
                 "path": p["name"]}]
    for p in doc["paths"]:
        ops += [{"op": "set_bw", "consumer": p["consumer"],
                 "path": p["name"], "avg_kbps": 0, "peak_kbps": 0},
                {"op": "disable", "consumer": p["consumer"],
                 "path": p["name"]},
                {"op": "put", "consumer": p["consumer"],
                 "path": p["name"]}]
    doc["operations"] = ops
    return doc


def chain():
    """Path via node intermediate, tag numerica, re-get apos put."""
    doc = base()
    doc["nodes"].append({"name": "fabric", "role": "intermediate"})
    doc["paths"][0].update(dst="fabric", tag=1)
    doc["paths"].append(
        {"name": "cam_fabric_dram", "consumer": "camera",
         "src": "fabric", "dst": "dram", "provider": "icc_main",
         "avg_kbps": None, "peak_kbps": None, "source": None, "tag": 1})
    doc["operations"] += cycle("camera", "cam_fabric_dram")
    doc["operations"] += cycle("gpu", "gpu_dram")  # re-get apos put
    return doc


def main():
    os.makedirs(OUT, exist_ok=True)
    fixtures = {
        "pass-minimo-votos-null": base(),
        "pass-sintetico-com-fonte-agregacao": sourced(),
        "pass-cadeia-intermediate-reget": chain(),
    }

    def mut(name, fn, src=None):
        doc = copy.deepcopy(src if src is not None else base())
        fn(doc)
        fixtures[name] = doc

    mut("fail-authorizes-true", lambda d: d.update(authorizes=True))
    mut("fail-flashable-string", lambda d: d.update(flashable="false"))
    mut("fail-hw-bool", lambda d: d.update(hw_evidence=False))
    mut("fail-its-present", lambda d: d.update(its_present=True))
    mut("fail-chave-desconhecida", lambda d: d.update(extra=1))
    mut("fail-voto-sem-fonte",
        lambda d: d["paths"][0].update(avg_kbps=1000, peak_kbps=2000))
    mut("fail-meio-voto",
        lambda d: d["paths"][0].update(avg_kbps=1000))
    mut("fail-capacity-sem-fonte",
        lambda d: d["providers"][0].update(capacity_kbps=999999))
    mut("fail-peak-menor-avg",
        lambda d: d["paths"][0].update(avg_kbps=3000, peak_kbps=2000,
                                       source="sintetico:teste"))
    mut("fail-agregacao-avg-max",
        lambda d: d["providers"][0].update(aggregation_avg="max"))
    mut("fail-agregacao-peak-sum",
        lambda d: d["providers"][0].update(aggregation_peak="sum"))
    mut("fail-provider-kind-inventado",
        lambda d: d["providers"][0].update(kind="qcom_rpmh"))
    mut("fail-self-loop", lambda d: d["paths"][0].update(dst="camera_master"))
    mut("fail-src-slave", lambda d: d["paths"][0].update(src="dram",
                                                         dst="gpu_master"))
    mut("fail-path-duplicado",
        lambda d: d["paths"].append(dict(d["paths"][0], name="cam2")))
    mut("fail-consumidor-sem-path",
        lambda d: d.update(paths=[p for p in d["paths"]
                                  if p["consumer"] != "ufs"],
                           operations=[o for o in d["operations"]
                                       if o["consumer"] != "ufs"]))
    mut("fail-voto-de-outro-consumidor",
        lambda d: d["operations"][0].update(consumer="gpu"))
    mut("fail-enable-sem-set-bw",
        lambda d: d["operations"].pop(1))
    mut("fail-enable-apos-release",
        lambda d: d["operations"][1].update(avg_kbps=0, peak_kbps=0))
    mut("fail-set-bw-divergente-declarado",
        lambda d: d["operations"][1].update(avg_kbps=5, peak_kbps=9))
    mut("fail-put-enabled", lambda d: d["operations"].pop(3))
    mut("fail-disable-sem-enable",
        lambda d: d["operations"].insert(
            2, {"op": "disable", "consumer": "camera",
                "path": "cam_dram"}))
    mut("fail-get-duplicado",
        lambda d: d["operations"].insert(1, dict(d["operations"][0])))
    mut("fail-vazamento-sem-put", lambda d: d["operations"].pop())
    mut("fail-path-nunca-enabled",
        lambda d: d.update(operations=d["operations"][:-5]))
    mut("fail-tag-negativa", lambda d: d["paths"][0].update(tag=-1))

    def ciclo(d):
        d["nodes"].append({"name": "loop_a", "role": "intermediate"})
        d["nodes"].append({"name": "loop_b", "role": "intermediate"})
        d["paths"].append({"name": "loop1", "consumer": "camera",
                           "src": "loop_a", "dst": "loop_b",
                           "provider": "icc_main", "avg_kbps": None,
                           "peak_kbps": None, "source": None, "tag": None})
        d["paths"].append({"name": "loop2", "consumer": "camera",
                           "src": "loop_b", "dst": "loop_a",
                           "provider": "icc_main", "avg_kbps": None,
                           "peak_kbps": None, "source": None, "tag": None})
        d["operations"] += cycle("camera", "loop1")
        d["operations"] += cycle("camera", "loop2")
    mut("fail-ciclo-grafo", ciclo)

    def soma_excede(d):
        for p in d["paths"]:
            p.update(avg_kbps=400000, peak_kbps=400000)
        for o in d["operations"]:
            if o["op"] == "set_bw" and o["avg_kbps"]:
                o.update(avg_kbps=400000, peak_kbps=400000)
    mut("fail-soma-avg-excede-capacity", soma_excede, src=sourced())

    def peak_excede(d):
        d["paths"][0].update(avg_kbps=1000, peak_kbps=2000000)
        for o in d["operations"]:
            if o["op"] == "set_bw" and o["path"] == "cam_dram" \
                    and o["avg_kbps"]:
                o.update(avg_kbps=1000, peak_kbps=2000000)
    mut("fail-peak-excede-capacity", peak_excede, src=sourced())

    def misto(d):
        # ufs volta a null no mesmo provider dos votos numericos.
        d["paths"][3].update(avg_kbps=None, peak_kbps=None, source=None)
        for o in d["operations"]:
            if o["op"] == "set_bw" and o["path"] == "ufs_dram" \
                    and o["avg_kbps"]:
                o.update(avg_kbps=None, peak_kbps=None)
    mut("fail-agregacao-mista-null-numerico", misto, src=sourced())

    for name, doc in sorted(fixtures.items()):
        with open(os.path.join(OUT, name + ".json"), "w",
                  encoding="utf-8") as fh:
            json.dump(doc, fh, indent=1, ensure_ascii=False)
            fh.write("\n")
    print(f"{len(fixtures)} fixtures em {OUT}")


if __name__ == "__main__":
    main()
