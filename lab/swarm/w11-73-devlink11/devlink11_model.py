"""Modelo de desenho de device links supplier/consumer (probe order).

Semantica modelada (desenho, nao medicao HW):
- managed: probe do consumer so roda apos supplier bound; supplier que
  nunca binda (disabled/sem driver) => consumer deferred permanente
  se habilitado, nao falha de probe.
- stateless: so ordenacao de PM, nenhum gate de probe.
- sem link (purge tipo fw_devlink de supplier disabled): nenhum gate;
  consumer pode probar sem provider => inseguro sem defer proprio.
- PM_RUNTIME/RPM_ACTIVE exigem supplier com driver+runtime PM provados.
"""
import math
from collections import defaultdict

from devlink11_facts import (
    BINDABLE, BLOCKAGES_W2, BLOCKED_NODES_W2, CANDIDATE_SUPPLIERS,
    FORBIDDEN, GATES, KNOWN_LINKS, NODES, POTENTIAL_UNKNOWN_EDGES,
    UNKNOWN_CLOCK,
)


def classify(consumer, supplier):
    sup_bindable = supplier in BINDABLE
    sup_status = NODES[supplier]
    return {
        "consumer": consumer, "supplier": supplier,
        "consumer_status": NODES[consumer], "supplier_status": sup_status,
        "supplier_bindable": sup_bindable,
        "managed_now": "realizavel" if sup_bindable else "envenenado",
        "stateless_now": "pm_only_sem_gate_probe",
        "no_link_now": "sem_gate_probe",
        "pm_runtime_allowed": False,  # HW=0: runtime PM nao provado
        "safe_design": ("managed_autoprobe" if sup_bindable
                        else "managed_so_apos_supplier_bindable"),
    }


def build():
    links = [classify(c, s) for c, s in KNOWN_LINKS]
    realizable = [l for l in links if l["managed_now"] == "realizavel"]
    poisoned = [l for l in links if l["managed_now"] == "envenenado"]
    consumers = sorted({c for c, _ in KNOWN_LINKS})
    suppliers = sorted({s for _, s in KNOWN_LINKS})
    fanout = defaultdict(list)
    for c, s in KNOWN_LINKS:
        fanout[s].append(c)
    # Extensoes lineares do poset conhecido: clk26m<uart0 (1/2) e
    # ufshci por ultimo entre {ufshci+4 suppliers} (1/5) => 22!/10.
    extensions = math.factorial(len(NODES)) // 10
    # Arestas potenciais desconhecidas (w5): 100 no total; as que apontam
    # para clk26m sao 12 (um por consumer desconhecido, sem auto-aresta
    # pois clk26m nao esta entre eles); 88 apontam p/ supplier disabled.
    to_clk26m = len(UNKNOWN_CLOCK)
    to_disabled = POTENTIAL_UNKNOWN_EDGES - to_clk26m
    return {
        "lane": "w11-73-devlink11", "flashable": False, "hw": 0,
        "enableable": False, "authorizes": False, "plan_current": [],
        "nodes_total": len(NODES),
        "status_counts": {k: list(NODES.values()).count(k)
                          for k in ("okay", "implicit", "disabled", "absent")},
        "bindable_suppliers": list(BINDABLE),
        "links": links,
        "links_total": len(links),
        "links_realizable_managed_now": len(realizable),
        "links_poisoned_managed_now": len(poisoned),
        "poisoned_consumers": sorted({l["consumer"] for l in poisoned}),
        "consumers_known": consumers, "suppliers_known": suppliers,
        "supplier_fanout": {s: sorted(fanout[s]) for s in suppliers},
        "max_unbind_cascade_nodes": 1 + max(len(v) for v in fanout.values()),
        "longest_known_chain": 2,
        "linear_extensions_known_poset": extensions,
        "unknown_clock_nodes": list(UNKNOWN_CLOCK),
        "candidate_suppliers": list(CANDIDATE_SUPPLIERS),
        "potential_unknown_edges": POTENTIAL_UNKNOWN_EDGES,
        "potential_edges_to_bindable_clk26m": to_clk26m,
        "potential_edges_to_disabled_supplier": to_disabled,
        "pm_runtime_links_allowed_now": 0,
        "stateless_safe_as_probe_gate": 0,
        "no_link_safe_as_probe_gate": 0,
        "blocked_nodes_w2": BLOCKED_NODES_W2, "blockages_w2": BLOCKAGES_W2,
        "gates": {g: False for g in GATES},
        "forbidden_inferences": {f: False for f in FORBIDDEN},
        "is_hw_evidence": False,
    }
