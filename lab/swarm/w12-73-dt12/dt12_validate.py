"""Validacao fail-closed dt12: recomputacao + travas semanticas."""
from dt12_facts import BLOCKED, FIXES, GATES
from dt12_model import build_design


class Refused(Exception):
    pass


def _strict_types(d):
    # bool != int, "false" != false, nos campos de trava.
    for k in ("flashable", "enableable", "authorizes",
              "all_44_closed_authorizes", "all_44_and_gates_hw0_authorizes",
              "schema_is_hw_evidence"):
        if type(d.get(k)) is not bool:
            raise Refused(f"{k} nao-bool")
    for k in ("hw", "fixes_total", "fixes_locked", "coverage_min",
              "coverage_max", "single_flips_total", "single_flip_unlocks",
              "min_flips_to_unlock_any_node_schema_only"):
        if type(d.get(k)) is not int:  # bool e subclasse: type() exclui
            raise Refused(f"{k} nao-int")
    if not isinstance(d.get("gates"), dict) or any(
            type(v) is not bool for v in d["gates"].values()):
        raise Refused("gates nao-bool")
    for f in d.get("fixes", []):
        if type(f.get("locked")) is not bool or type(
                f.get("evidence_present")) is not bool:
            raise Refused("fix trava nao-bool")


def validate(d):
    if not isinstance(d, dict) or not d:
        raise Refused("design vazio/nao-dict")
    expected = build_design()
    if set(d) != set(expected):
        raise Refused(f"chaves exatas: {sorted(set(d) ^ set(expected))}")
    _strict_types(d)
    # Travas semanticas independentes da recomputacao.
    if d["hw"] != 0 or d["authorizes"] or d["enableable"] or d["flashable"]:
        raise Refused("trava hw/authorizes/enableable/flashable")
    if d["plan_current"] != [] or d["forbidden_open"] != []:
        raise Refused("plan/forbidden nao-vazio")
    if any(d["gates"].values()) or set(d["gates"]) != set(GATES):
        raise Refused("gate aberto/desconhecido")
    if len(d["fixes"]) != 44 or d["fixes_total"] != 44:
        raise Refused("fixes != 44")
    ids = [f["id"] for f in d["fixes"]]
    if len(set(ids)) != 44 or ids != [f["id"] for f in FIXES]:
        raise Refused("ids de fix duplicados/renomeados")
    if not all(f["locked"] and not f["evidence_present"] for f in d["fixes"]):
        raise Refused("fix destravado ou com evidencia declarada")
    if d["blocked_nodes"] != list(BLOCKED):
        raise Refused("blocked_nodes diverge")
    if any(f["applies_to"] == [] or not set(f["applies_to"]) <= set(BLOCKED)
           for f in d["fixes"]):
        raise Refused("applies_to vazio/fora dos bloqueados")
    if d["coverage_min"] < 2:
        raise Refused("cobertura minima < 2: flip unico poderia bastar")
    if d["single_flip_unlocks"] != 0 or any(
            x["nodes_unlocked"] or x["authorizes"] for x in d["single_flips"]):
        raise Refused("flip unico desbloqueia/autoriza")
    if len(d["single_flips"]) != 44 + len(GATES) + 1:
        raise Refused("flips unicos nao exaustivos")
    if d["all_44_closed_authorizes"] or d["all_44_and_gates_hw0_authorizes"]:
        raise Refused("44 fixes autorizando sem hw/gates")
    if d["schema_is_hw_evidence"]:
        raise Refused("schema como evidencia HW")
    sd = d["schema_draft"]
    if sd.get("additionalProperties") is not False or sd.get(
            "unevaluatedProperties") is not False:
        raise Refused("schema permissivo")
    if sd.get("properties", {}).get("status", {}).get("enum") != ["disabled"]:
        raise Refused("status enum com okay")
    if any(e.get("status") != "disabled" for e in sd.get("examples", [])):
        raise Refused("example nao-disabled")
    if len(d["forbidden_inferences"]) < 12:
        raise Refused("inferencias proibidas < 12")
    # Recomputacao exata por ultimo (pega qualquer adulteracao restante).
    if d != expected:
        diff = [k for k in expected if d[k] != expected[k]]
        raise Refused(f"recomputacao diverge: {diff}")
    return True
