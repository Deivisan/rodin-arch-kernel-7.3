#!/usr/bin/env python3
"""Checker fail-closed interconnect bandwidth votes (w10-73-icc10, 7.3).

NAO-FLASHABLE, HW=0, authorizes=false, IOMMU/GIC sem ITS.

Eixo NOVO: nao havia docs/swarm/*icc* nem *interconnect* no repo 7.3
(o "interconnect" das lanes ufs e descritor UFS, nao o framework).
Aqui o desenho e o voto de banda do interconnect framework
(icc_get/icc_set_bw(avg,peak KBps)/icc_enable/icc_disable/icc_put):
quem vota, em qual path src->dst, via qual provider, com que
agregacao (avg soma, peak maximo) e em que ordem de ciclo de vida.

Valores de banda/capacidade do MT6899/rodin sao DESCONHECIDOS:
sem fonte primaria (DTS/headers vendor do provider, ex. dvfsrc/EMI/
MMQoS) avg_kbps/peak_kbps/capacity_kbps nascem null e voto numerico
sem fonte reprova (numero inventado). Fixtures com fonte
"sintetico:..." so provam a aritmetica de agregacao/capacidade.
Duvida de tipo/chave/regra => FAIL (fail-closed).
"""
import json
import sys

TOP = {"lane", "kernel", "flashable", "authorizes", "hw_evidence",
       "its_present", "msi_via_iommu", "providers", "nodes",
       "consumers", "paths", "operations"}
PROVIDER = {"name", "kind", "capacity_kbps", "source",
            "aggregation_avg", "aggregation_peak"}
NODE = {"name", "role"}
CONSUMER = {"name"}
PATH = {"name", "consumer", "src", "dst", "provider",
        "avg_kbps", "peak_kbps", "source", "tag"}
OPS = {
    "get": {"op", "consumer", "path"},
    "set_bw": {"op", "consumer", "path", "avg_kbps", "peak_kbps"},
    "enable": {"op", "consumer", "path"},
    "disable": {"op", "consumer", "path"},
    "put": {"op", "consumer", "path"},
}
# Kinds de provider sao opcoes de DESENHO, nao fato do MT6899: qual
# existe no rodin so com fonte primaria. "unknown" = ainda nao provado.
KINDS = {"dvfsrc", "emi", "mmqos", "unknown"}
ROLES = {"master", "slave", "intermediate"}
REQUIRED_CONSUMERS = {"camera", "display", "gpu", "ufs"}


def is_int(x):
    return type(x) is int  # bool rejeitado


def is_name(x):
    return type(x) is str and bool(x.strip()) and x == x.strip()


def exact(obj, keys, where, errs):
    if type(obj) is not dict:
        errs.append(f"{where}: deve ser objeto")
        return False
    if set(obj) != keys:
        errs.append(f"{where}: chaves {sorted(set(obj))} != {sorted(keys)}")
        return False
    return True


def check_sourced_value(value, source, where, errs, label):
    """Valor numerico so com fonte; sem fonte, null obrigatorio."""
    if source is None:
        if value is not None:
            errs.append(f"{where}: {label} sem source deve ser null")
            return False
        return True
    if not is_name(source):
        errs.append(f"{where}: source deve ser null ou string nao-vazia")
        return False
    if not is_int(value) or value <= 0:
        errs.append(f"{where}: com source, {label} inteiro >0")
        return False
    return True


def check(doc):
    errs = []
    if type(doc) is not dict or not doc:
        return ["documento vazio ou nao-objeto"]
    if set(doc) != TOP:
        errs.append(f"chaves topo {sorted(set(doc))} != {sorted(TOP)}")
        if TOP - set(doc):
            return errs
    if doc.get("lane") != "w10-73-icc10":
        errs.append("lane != w10-73-icc10")
    if doc.get("kernel") != "7.3":
        errs.append("kernel != 7.3")
    if doc.get("flashable") is not False:
        errs.append("flashable deve ser false (bool)")
    if doc.get("authorizes") is not False:
        errs.append("authorizes deve ser false (bool)")
    if not is_int(doc.get("hw_evidence")) or doc["hw_evidence"] != 0:
        errs.append("hw_evidence deve ser inteiro 0")
    if doc.get("its_present") is not False:
        errs.append("its_present deve ser false (IOMMU/GIC sem ITS)")
    if doc.get("msi_via_iommu") is not False:
        errs.append("msi_via_iommu deve ser false (sem ITS)")

    providers = {}
    raw = doc.get("providers")
    if type(raw) is not list or not raw:
        errs.append("providers deve ser lista nao-vazia")
        raw = []
    for i, p in enumerate(raw):
        w = f"providers[{i}]"
        if not exact(p, PROVIDER, w, errs):
            continue
        if not is_name(p["name"]):
            errs.append(f"{w}: nome invalido")
            continue
        if p["name"] in providers:
            errs.append(f"{w}: provider duplicado {p['name']}")
            continue
        if p["kind"] not in KINDS:
            errs.append(f"{w}: kind {p['kind']!r} fora de {sorted(KINDS)}")
            continue
        # Agregacao do framework: avg soma entre votos, peak e o maximo.
        # Declarar outra coisa e desenho errado, nao opcao livre.
        if p["aggregation_avg"] != "sum":
            errs.append(f"{w}: aggregation_avg deve ser 'sum'")
        if p["aggregation_peak"] != "max":
            errs.append(f"{w}: aggregation_peak deve ser 'max'")
        check_sourced_value(p["capacity_kbps"], p["source"], w, errs,
                            "capacity_kbps")
        if p["kind"] == "unknown" and p["capacity_kbps"] is not None:
            errs.append(f"{w}: provider unknown nao pode ter capacidade")
        providers[p["name"]] = p

    nodes = {}
    raw = doc.get("nodes")
    if type(raw) is not list or not raw:
        errs.append("nodes deve ser lista nao-vazia")
        raw = []
    for i, n in enumerate(raw):
        w = f"nodes[{i}]"
        if not exact(n, NODE, w, errs):
            continue
        if not is_name(n["name"]):
            errs.append(f"{w}: nome invalido")
            continue
        if n["name"] in nodes:
            errs.append(f"{w}: node duplicado {n['name']}")
            continue
        if n["role"] not in ROLES:
            errs.append(f"{w}: role {n['role']!r} fora de {sorted(ROLES)}")
            continue
        nodes[n["name"]] = n
    if nodes and not any(n["role"] == "master" for n in nodes.values()):
        errs.append("grafo sem node master")
    if nodes and not any(n["role"] == "slave" for n in nodes.values()):
        errs.append("grafo sem node slave (destino de banda)")

    consumers = set()
    raw = doc.get("consumers")
    if type(raw) is not list or not raw:
        errs.append("consumers deve ser lista nao-vazia")
        raw = []
    for i, c in enumerate(raw):
        w = f"consumers[{i}]"
        if not exact(c, CONSUMER, w, errs):
            continue
        if c["name"] not in REQUIRED_CONSUMERS:
            errs.append(f"{w}: consumidor {c['name']!r} fora de "
                        f"{sorted(REQUIRED_CONSUMERS)}")
            continue
        if c["name"] in consumers:
            errs.append(f"{w}: consumidor duplicado {c['name']}")
            continue
        consumers.add(c["name"])
    if consumers and consumers != REQUIRED_CONSUMERS:
        errs.append(f"consumidores devem ser exatamente "
                    f"{sorted(REQUIRED_CONSUMERS)}")

    paths = {}
    seen_tuple = set()
    edges = {name: set() for name in nodes}
    raw = doc.get("paths")
    if type(raw) is not list or not raw:
        errs.append("paths deve ser lista nao-vazia")
        raw = []
    for i, p in enumerate(raw):
        w = f"paths[{i}]"
        if not exact(p, PATH, w, errs):
            continue
        if not is_name(p["name"]):
            errs.append(f"{w}: nome invalido")
            continue
        if p["name"] in paths:
            errs.append(f"{w}: path duplicado {p['name']}")
            continue
        if p["consumer"] not in consumers:
            errs.append(f"{w}: consumidor inexistente {p['consumer']!r}")
            continue
        if p["provider"] not in providers:
            errs.append(f"{w}: provider inexistente {p['provider']!r}")
            continue
        src, dst = nodes.get(p["src"]), nodes.get(p["dst"])
        if src is None or dst is None:
            errs.append(f"{w}: src/dst inexistente {p['src']!r}->{p['dst']!r}")
            continue
        if p["src"] == p["dst"]:
            errs.append(f"{w}: path src==dst (self-loop nao vota banda)")
            continue
        if src["role"] == "slave":
            errs.append(f"{w}: src slave nao origina voto")
        if dst["role"] == "master":
            errs.append(f"{w}: dst master nao e destino de voto")
        tup = (p["consumer"], p["src"], p["dst"])
        if tup in seen_tuple:
            errs.append(f"{w}: path duplicado p/ (consumer,src,dst)")
            continue
        seen_tuple.add(tup)
        # Voto: avg e peak juntos null (sem fonte) ou juntos numericos
        # com fonte; meio-voto (um null, outro numero) e incoerente.
        if p["source"] is None:
            if p["avg_kbps"] is not None or p["peak_kbps"] is not None:
                errs.append(f"{w}: voto sem source deve ser avg=peak=null")
        elif is_name(p["source"]):
            if not is_int(p["avg_kbps"]) or p["avg_kbps"] < 0:
                errs.append(f"{w}: com source, avg_kbps inteiro >=0")
            elif not is_int(p["peak_kbps"]) or p["peak_kbps"] < 0:
                errs.append(f"{w}: com source, peak_kbps inteiro >=0")
            elif p["peak_kbps"] < p["avg_kbps"]:
                errs.append(f"{w}: peak_kbps < avg_kbps (peak e teto)")
            elif p["avg_kbps"] > 0 and p["peak_kbps"] == 0:
                errs.append(f"{w}: avg>0 com peak=0")
            if providers[p["provider"]]["kind"] == "unknown":
                errs.append(f"{w}: voto numerico em provider unknown")
        else:
            errs.append(f"{w}: source deve ser null ou string nao-vazia")
        if p["tag"] is not None and (not is_int(p["tag"]) or p["tag"] < 0):
            errs.append(f"{w}: tag deve ser null ou inteiro >=0")
        paths[p["name"]] = p
        edges[p["src"]].add(p["dst"])
    if paths:
        covered = {p["consumer"] for p in paths.values()}
        if covered != REQUIRED_CONSUMERS:
            errs.append(f"todo consumidor precisa de >=1 path; "
                        f"faltam {sorted(REQUIRED_CONSUMERS - covered)}")
    # Ciclo no grafo src->dst: banda circulando nao tem destino final.
    WHITE, GRAY, BLACK = 0, 1, 2
    color = {name: WHITE for name in nodes}

    def dfs(u):
        color[u] = GRAY
        for v in edges.get(u, ()):
            if color.get(v) == GRAY:
                return True
            if color.get(v) == WHITE and dfs(v):
                return True
        color[u] = BLACK
        return False

    if any(color[n] == WHITE and dfs(n) for n in list(nodes)):
        errs.append("ciclo no grafo de paths interconnect")

    # Ciclo de vida por (consumer,path):
    # get -> set_bw(voto declarado) -> enable -> [set_bw] -> disable
    #     -> put. set_bw(0,0) solta o voto (semantica, nao numero de
    # banda) mas enable exige o voto declarado vigente.
    held = {}  # (consumer,path) -> estado
    ever_enabled = set()
    raw = doc.get("operations")
    if type(raw) is not list or not raw:
        errs.append("operations deve ser lista nao-vazia")
        raw = []
    for i, op in enumerate(raw):
        w = f"operations[{i}]"
        if type(op) is not dict or op.get("op") not in OPS:
            errs.append(f"{w}: op desconhecida "
                        f"{op.get('op') if type(op) is dict else op!r}")
            continue
        if not exact(op, OPS[op["op"]], w, errs):
            continue
        kind, cons, pname = op["op"], op["consumer"], op["path"]
        path = paths.get(pname)
        if cons not in consumers:
            errs.append(f"{w}: consumidor inexistente {cons!r}")
            continue
        if path is None:
            errs.append(f"{w}: path inexistente {pname!r}")
            continue
        if path["consumer"] != cons:
            errs.append(f"{w}: {cons} votando no path de "
                        f"{path['consumer']} (voto e do dono do path)")
            continue
        key = (cons, pname)
        st = held.get(key)
        if kind == "get":
            if st is not None:
                errs.append(f"{w}: get duplicado sem put")
                continue
            held[key] = {"vote_set": False, "released": False,
                         "enabled": False}
            continue
        if st is None:
            errs.append(f"{w}: {kind} sem get previo (ou apos put)")
            continue
        if kind == "set_bw":
            avg, peak = op["avg_kbps"], op["peak_kbps"]
            declared = (path["avg_kbps"], path["peak_kbps"])
            if (avg, peak) == (0, 0) and is_int(avg) and is_int(peak):
                st["vote_set"], st["released"] = True, True
            elif (avg, peak) == declared and (
                    avg is None or (is_int(avg) and is_int(peak))):
                st["vote_set"], st["released"] = True, False
            else:
                errs.append(f"{w}: set_bw {avg!r}/{peak!r} != voto "
                            f"declarado {declared[0]!r}/{declared[1]!r} "
                            f"(nem release 0/0)")
        elif kind == "enable":
            if st["enabled"]:
                errs.append(f"{w}: enable duplicado")
            elif not st["vote_set"] or st["released"]:
                errs.append(f"{w}: enable sem voto vigente "
                            f"(set_bw declarado antes)")
            else:
                st["enabled"] = True
                ever_enabled.add(pname)
                # Agregacao no provider entre paths enabled: avg soma,
                # peak maximo. Misturar voto null com numerico no mesmo
                # provider torna a agregacao inverificavel => FAIL.
                prov = providers[path["provider"]]
                votes = [paths[k[1]] for k, s in held.items()
                         if s["enabled"]
                         and paths[k[1]]["provider"] == prov["name"]]
                known = [v for v in votes if v["avg_kbps"] is not None]
                if known and len(known) != len(votes):
                    errs.append(f"{w}: agregacao mista null+numerico no "
                                f"provider {prov['name']} (inverificavel)")
                elif known and prov["capacity_kbps"] is not None:
                    if sum(v["avg_kbps"] for v in known) > \
                            prov["capacity_kbps"]:
                        errs.append(f"{w}: soma de avg enabled excede "
                                    f"capacity do provider")
                    if max(v["peak_kbps"] for v in known) > \
                            prov["capacity_kbps"]:
                        errs.append(f"{w}: peak enabled excede capacity "
                                    f"do provider")
                elif known and prov["capacity_kbps"] is None:
                    errs.append(f"{w}: voto numerico enabled sem "
                                f"capacity conhecida (sem teto provado)")
        elif kind == "disable":
            if not st["enabled"]:
                errs.append(f"{w}: disable sem enable")
            else:
                st["enabled"] = False
        elif kind == "put":
            if st["enabled"]:
                errs.append(f"{w}: put com path enabled (disable antes)")
            else:
                del held[key]
    if held:
        errs.append(f"vazamento: paths sem put ao fim "
                    f"{sorted(k[1] for k in held)}")
    if paths and ever_enabled != set(paths):
        errs.append(f"paths nunca enabled (desenho nao exercitado): "
                    f"{sorted(set(paths) - ever_enabled)}")
    return errs


def main(argv):
    if len(argv) != 2:
        print("uso: icc10_checker.py <descritor.json>", file=sys.stderr)
        return 2
    try:
        with open(argv[1], encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, ValueError) as exc:
        print(f"FAIL leitura: {exc}")
        return 1
    errs = check(doc)
    for e in errs:
        print(f"FAIL {e}")
    print("PASS" if not errs else f"FAIL {len(errs)} erro(s)")
    return 0 if not errs else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
