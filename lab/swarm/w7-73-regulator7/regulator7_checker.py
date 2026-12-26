#!/usr/bin/env python3
"""w7-73-regulator7: checker offline fail-closed de estados de suspensao.

Eixo novo vs lanes regulator anteriores (w1 seletores/dropout/settle;
reg/reg2 MT6375 otg-vbus; reg3 identidade cross-chip; reg4 power-up/
inrush; reg5 always-on absoluto; reg6 fecho transitivo de supply;
reg7/reg8/reg9 matriz consumidor x rail x depth x split): aqui o objeto
e a maquina de estados normal -> suspend -> resume de cada rail
(modo on/off/standby em suspensao, retencao, wakeup, pai/filho em
suspensao, ordem de suspensao inversa a de retomada e restauracao
exata do estado normal). Modelo declarado/sintetico: nao le DTS, nao
toca hardware, nao energiza nada. NAO-FLASHABLE, HW=0, authorizes=false.

MT6319: a faixa conhecida (range) nao e valor por OPP nem tensao
concreta de operacao/suspensao. Rail mt6319 com uv concreto, mapa
por-OPP ou fonte de tensao diferente de "range_only_unproven" reprova.
"""
import json
import re
import sys

VERDICT_PASS = "OFFLINE_PASS_GATE_OPEN"
CHIPS = {"mt6363", "mt6368", "mt6375", "mt6319", "declared_other"}
SUSPEND_MODES = {"on", "off", "standby"}
RETENTION_REASONS = {"sram_retention", "rtc_domain", "wakeup_logic", "none"}
ID_RE = re.compile(r"^[a-z][a-z0-9_]{0,63}$")
IP_RE = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b")

TOP_KEYS = {"schema", "claims", "rails", "consumers"}
CLAIM_KEYS = {"nao_flashable", "hw_percent", "authorizes",
              "gate_real_closed", "energizes"}
RAIL_KEYS = {"id", "chip", "parent", "min_uv", "max_uv", "normal_uv",
             "voltage_source", "suspend_mode", "suspend_uv",
             "retention_min_uv", "retention_reason", "wakeup_critical",
             "suspend_order", "resume_order", "resume_uv"}
CONSUMER_KEYS = {"id", "rail", "active_in_suspend", "wakeup_source",
                 "suspend_min_uv", "suspend_max_uv"}


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _scan_forbidden(obj, errs):
    if isinstance(obj, str):
        if IP_RE.search(obj) or ("/" + "home" + "/") in obj:
            errs.append("FORBIDDEN_LITERAL")
        if "opp" in obj.lower() and obj not in ("range_only_unproven",):
            errs.append("OPP_CLAIM")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            if "opp" in str(k).lower():
                errs.append("OPP_CLAIM")
            _scan_forbidden(v, errs)
    elif isinstance(obj, list):
        for v in obj:
            _scan_forbidden(v, errs)


def check(doc):
    """Retorna lista ordenada de codigos de erro (vazia = pass offline)."""
    errs = []
    if not isinstance(doc, dict):
        return ["SCHEMA_NOT_OBJECT"]
    _scan_forbidden(doc, errs)
    if set(doc) != TOP_KEYS:
        errs.append("SCHEMA_TOP_KEYS")
        return sorted(set(errs))
    if doc["schema"] != "w7-73-regulator7/v1":
        errs.append("SCHEMA_ID")
    claims = doc["claims"]
    if not isinstance(claims, dict) or set(claims) != CLAIM_KEYS:
        errs.append("CLAIMS_KEYS")
    else:
        if claims["nao_flashable"] is not True:
            errs.append("CLAIM_NAO_FLASHABLE")
        if claims["hw_percent"] != 0 or not _is_int(claims["hw_percent"]):
            errs.append("CLAIM_HW")
        if claims["authorizes"] is not False:
            errs.append("CLAIM_AUTHORIZES")
        if claims["gate_real_closed"] is not False:
            errs.append("CLAIM_GATE")
        if claims["energizes"] is not False:
            errs.append("CLAIM_ENERGIZES")
    rails, consumers = doc["rails"], doc["consumers"]
    if not isinstance(rails, list) or not rails:
        return sorted(set(errs + ["RAILS_EMPTY"]))
    if not isinstance(consumers, list):
        return sorted(set(errs + ["CONSUMERS_NOT_LIST"]))

    by_id = {}
    for r in rails:
        if not isinstance(r, dict) or set(r) != RAIL_KEYS:
            errs.append("RAIL_KEYS")
            continue
        if not isinstance(r["id"], str) or not ID_RE.match(r["id"]):
            errs.append("RAIL_ID")
            continue
        if r["id"] in by_id:
            errs.append("RAIL_DUP_ID")
        by_id[r["id"]] = r
    if errs:
        # schema quebrado: nao simular sobre estrutura duvidosa
        return sorted(set(errs))

    for r in rails:
        if r["chip"] not in CHIPS:
            errs.append("CHIP_UNKNOWN")
        if r["parent"] is not None and r["parent"] not in by_id:
            errs.append("PARENT_UNKNOWN")
        if r["parent"] == r["id"]:
            errs.append("PARENT_SELF")
        for f in ("min_uv", "max_uv"):
            if not _is_int(r[f]) or r[f] <= 0:
                errs.append("UV_RANGE_TYPE")
        if _is_int(r["min_uv"]) and _is_int(r["max_uv"]) \
                and r["min_uv"] > r["max_uv"]:
            errs.append("UV_RANGE_INVERTED")
        if r["suspend_mode"] not in SUSPEND_MODES:
            errs.append("SUSPEND_MODE_UNKNOWN")
        if r["retention_reason"] not in RETENTION_REASONS:
            errs.append("RETENTION_REASON_UNKNOWN")
        if not isinstance(r["wakeup_critical"], bool):
            errs.append("WAKEUP_CRITICAL_TYPE")
        for f in ("suspend_order", "resume_order"):
            if not _is_int(r[f]) or r[f] < 1:
                errs.append("ORDER_TYPE")
        # MT6319: faixa != valor por OPP / tensao concreta
        if r["chip"] == "mt6319":
            if r["voltage_source"] != "range_only_unproven":
                errs.append("MT6319_VOLTAGE_SOURCE")
            if r["normal_uv"] is not None or r["suspend_uv"] is not None \
                    or r["resume_uv"] is not None:
                errs.append("MT6319_CONCRETE_UV")
        else:
            if r["voltage_source"] != "declared_synthetic":
                errs.append("VOLTAGE_SOURCE")
            if not _is_int(r["normal_uv"]):
                errs.append("NORMAL_UV_TYPE")
            elif _is_int(r["min_uv"]) and _is_int(r["max_uv"]) and not (
                    r["min_uv"] <= r["normal_uv"] <= r["max_uv"]):
                errs.append("NORMAL_UV_OUT_OF_CONSTRAINT")
            # resume restaura exatamente o estado normal
            if r["resume_uv"] != r["normal_uv"]:
                errs.append("RESUME_NOT_RESTORING_NORMAL")
        # coerencia modo x tensao de suspensao
        if r["suspend_mode"] == "off":
            if r["suspend_uv"] is not None:
                errs.append("OFF_WITH_UV")
            if r["wakeup_critical"]:
                errs.append("WAKEUP_CRITICAL_OFF_IN_SUSPEND")
            if r["retention_reason"] != "none":
                errs.append("OFF_WITH_RETENTION_REASON")
        elif r["chip"] != "mt6319":
            if not _is_int(r["suspend_uv"]):
                errs.append("SUSPEND_UV_MISSING")
            elif _is_int(r["min_uv"]) and _is_int(r["max_uv"]) and not (
                    r["min_uv"] <= r["suspend_uv"] <= r["max_uv"]):
                errs.append("SUSPEND_UV_OUT_OF_CONSTRAINT")
            if r["suspend_mode"] == "standby":
                if not _is_int(r["retention_min_uv"]):
                    errs.append("STANDBY_WITHOUT_RETENTION_MIN")
                elif _is_int(r["suspend_uv"]) and \
                        r["suspend_uv"] < r["retention_min_uv"]:
                    errs.append("STANDBY_BELOW_RETENTION")
                if _is_int(r["suspend_uv"]) and _is_int(r["normal_uv"]) \
                        and r["suspend_uv"] > r["normal_uv"]:
                    errs.append("STANDBY_ABOVE_NORMAL")
                if r["retention_reason"] == "none":
                    errs.append("STANDBY_WITHOUT_REASON")
            if r["suspend_mode"] == "on" and not r["wakeup_critical"] \
                    and r["retention_reason"] == "none":
                errs.append("ON_IN_SUSPEND_UNJUSTIFIED")
        if r["suspend_mode"] != "standby" and \
                r["retention_min_uv"] is not None:
            errs.append("RETENTION_MIN_WITHOUT_STANDBY")

    # ordens sao permutacoes 1..N e suspensao inverte a retomada
    n = len(rails)
    for f in ("suspend_order", "resume_order"):
        vals = [r[f] for r in rails if _is_int(r[f])]
        if sorted(vals) != list(range(1, n + 1)):
            errs.append("ORDER_NOT_PERMUTATION")
    for r in rails:
        if _is_int(r["suspend_order"]) and _is_int(r["resume_order"]) \
                and r["suspend_order"] + r["resume_order"] != n + 1:
            errs.append("SUSPEND_NOT_REVERSE_OF_RESUME")

    # grafo de parents aciclico + pai nao pode dormir com filho acordado
    for r in rails:
        seen, cur = set(), r
        while cur["parent"] is not None:
            if cur["parent"] not in by_id:
                break
            if cur["parent"] in seen:
                errs.append("PARENT_CYCLE")
                break
            seen.add(cur["parent"])
            cur = by_id[cur["parent"]]
            if r["suspend_mode"] in ("on", "standby") \
                    and cur["suspend_mode"] == "off":
                errs.append("PARENT_OFF_CHILD_AWAKE_IN_SUSPEND")
            if _is_int(r["resume_order"]) and _is_int(cur["resume_order"]) \
                    and cur["resume_order"] > r["resume_order"]:
                errs.append("RESUME_CHILD_BEFORE_PARENT")

    cids = set()
    for c in consumers:
        if not isinstance(c, dict) or set(c) != CONSUMER_KEYS:
            errs.append("CONSUMER_KEYS")
            continue
        if not isinstance(c["id"], str) or not ID_RE.match(c["id"]) \
                or c["id"] in by_id or c["id"] in cids:
            errs.append("CONSUMER_ID")
        cids.add(c["id"])
        if c["rail"] not in by_id:
            errs.append("CONSUMER_RAIL_UNKNOWN")
            continue
        if not isinstance(c["active_in_suspend"], bool) \
                or not isinstance(c["wakeup_source"], bool):
            errs.append("CONSUMER_BOOL_TYPE")
            continue
        rail = by_id[c["rail"]]
        if c["wakeup_source"] and not c["active_in_suspend"]:
            errs.append("WAKEUP_SOURCE_INACTIVE")
        if c["active_in_suspend"]:
            if rail["suspend_mode"] == "off":
                errs.append("ACTIVE_CONSUMER_RAIL_OFF")
            if not _is_int(c["suspend_min_uv"]) \
                    or not _is_int(c["suspend_max_uv"]) \
                    or c["suspend_min_uv"] > c["suspend_max_uv"]:
                errs.append("CONSUMER_SUSPEND_RANGE")
            elif _is_int(rail["suspend_uv"]) and not (
                    c["suspend_min_uv"] <= rail["suspend_uv"]
                    <= c["suspend_max_uv"]):
                errs.append("CONSUMER_SUSPEND_UV_OUT_OF_RANGE")
            if rail["chip"] == "mt6319":
                errs.append("MT6319_ACTIVE_CONSUMER_UNPROVEN_UV")
        elif c["suspend_min_uv"] is not None \
                or c["suspend_max_uv"] is not None:
            errs.append("INACTIVE_CONSUMER_WITH_RANGE")
    return sorted(set(errs))


def main(argv):
    args = [a for a in argv[1:] if a != "--json"]
    if len(args) != 1:
        print("usage: regulator7_checker.py <fixture.json> [--json]")
        return 2
    try:
        with open(args[0], encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, ValueError) as exc:
        print(json.dumps({"verdict": "READ_ERROR", "error": str(exc),
                          "authorizes": False}))
        return 2
    errs = check(doc)
    out = {"verdict": VERDICT_PASS if not errs else "FAIL",
           "errors": errs, "authorizes": False, "hw_percent": 0,
           "nao_flashable": True,
           "blocking_criteria": ["real_pmic_capture",
                                 "hw_suspend_resume_rollback",
                                 "deivison_explicit_ok"]}
    print(json.dumps(out, sort_keys=True))
    return 0 if not errs else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
