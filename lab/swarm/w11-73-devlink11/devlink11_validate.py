"""Validacao fail-closed: recomputacao + chaves exatas + tipos estritos."""
from devlink11_model import build

TOP = {
    "lane", "flashable", "hw", "enableable", "authorizes", "plan_current",
    "nodes_total", "status_counts", "bindable_suppliers", "links",
    "links_total", "links_realizable_managed_now",
    "links_poisoned_managed_now", "poisoned_consumers", "consumers_known",
    "suppliers_known", "supplier_fanout", "max_unbind_cascade_nodes",
    "longest_known_chain", "linear_extensions_known_poset",
    "unknown_clock_nodes", "candidate_suppliers",
    "potential_unknown_edges", "potential_edges_to_bindable_clk26m",
    "potential_edges_to_disabled_supplier", "pm_runtime_links_allowed_now",
    "stateless_safe_as_probe_gate", "no_link_safe_as_probe_gate",
    "blocked_nodes_w2", "blockages_w2", "gates", "forbidden_inferences",
    "is_hw_evidence",
}
LINK_KEYS = {
    "consumer", "supplier", "consumer_status", "supplier_status",
    "supplier_bindable", "managed_now", "stateless_now", "no_link_now",
    "pm_runtime_allowed", "safe_design",
}


def _strict_eq(a, b):
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return set(a) == set(b) and all(_strict_eq(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_strict_eq(x, y) for x, y in zip(a, b))
    return a == b


def validate(design):
    errs = []
    if not isinstance(design, dict):
        return ["design nao e objeto"]
    if set(design) != TOP:
        errs.append("chaves topo divergem")
    # Travas semanticas independentes da recomputacao.
    if design.get("flashable") is not False:
        errs.append("flashable deve ser false")
    if design.get("authorizes") is not False:
        errs.append("authorizes deve ser false")
    if design.get("enableable") is not False:
        errs.append("enableable deve ser false")
    if design.get("hw") != 0 or type(design.get("hw")) is not int:
        errs.append("hw deve ser int 0")
    if design.get("plan_current") != []:
        errs.append("plan_current deve ser []")
    if design.get("is_hw_evidence") is not False:
        errs.append("is_hw_evidence deve ser false")
    if design.get("links_poisoned_managed_now") != 4:
        errs.append("links envenenados != 4")
    if design.get("links_realizable_managed_now") != 1:
        errs.append("links realizaveis != 1")
    if design.get("pm_runtime_links_allowed_now") != 0:
        errs.append("pm_runtime permitido != 0")
    gates = design.get("gates")
    if not isinstance(gates, dict) or any(v is not False for v in gates.values()):
        errs.append("gate aberto")
    forb = design.get("forbidden_inferences")
    if not isinstance(forb, dict) or len(forb) < 12 or \
            any(v is not False for v in forb.values()):
        errs.append("inferencia proibida aberta/ausente")
    links = design.get("links")
    if isinstance(links, list):
        for link in links:
            if not isinstance(link, dict) or set(link) != LINK_KEYS:
                errs.append("chaves de link divergem")
                continue
            if link.get("pm_runtime_allowed") is not False:
                errs.append("pm_runtime_allowed aberto")
            if link.get("supplier_status") == "disabled" and \
                    link.get("managed_now") != "envenenado":
                errs.append("supplier disabled nao envenenado")
            if link.get("supplier_bindable") is True and \
                    link.get("managed_now") != "realizavel":
                errs.append("supplier bindable nao realizavel")
    else:
        errs.append("links nao e lista")
    if not _strict_eq(design, build()):
        errs.append("recomputacao diverge")
    return errs
