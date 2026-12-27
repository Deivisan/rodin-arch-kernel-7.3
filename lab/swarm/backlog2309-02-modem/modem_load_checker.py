"""Checker backlog2309-02: ordem de carga CCCI/CCIF fail-closed.

CLI: 0 PASS, 1 FAIL, 2 entrada ilegivel/ausente (fail-closed).
Passar nao autoriza carregar, bind, probe, reset, escrita ou flash.
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from modem_load_matrix import (  # noqa: E402
    AUTHORIZES_FALSE, DEVICE, ENTRY_KEYS, FALLBACKS, FORBIDDEN_CLAIMS,
    FORBIDDEN_KEYS, GATE_ACTIONS, GATE_KEYS, INVARIANTS, KERNEL,
    LOAD_EXACT, MODEM_NAMES, NAMES, REQUIRED_DEPS, SCHEMA, SOC,
    TOP_KEYS,
)

PID = re.compile(r"^synthetic-[0-9a-f]{8}$")


def _scan(obj, errs):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in FORBIDDEN_KEYS:
                errs.append(f"forbidden_key:{k}")
            _scan(v, errs)
    elif isinstance(obj, list):
        for v in obj:
            _scan(v, errs)
    elif isinstance(obj, str):
        low = obj.lower()
        for claim in FORBIDDEN_CLAIMS:
            if claim in low:
                errs.append(f"forbidden_claim:{claim}:{obj}")


def check(m):
    errs = []
    if not isinstance(m, dict):
        return ["not_object"]
    _scan(m, errs)
    if set(m) != TOP_KEYS:
        errs.append(f"top_keys:{sorted(set(m) ^ TOP_KEYS)}")
        return errs
    if (m["schema"], m["kernel"], m["device"], m["soc"]) != \
            (SCHEMA, KERNEL, DEVICE, SOC):
        errs.append("identity")
    if m["synthetic"] is not True or type(m["hw"]) is not int \
            or m["hw"] != 0:
        errs.append("synthetic_hw")
    for k in AUTHORIZES_FALSE:
        if m[k] is not False:
            errs.append(f"authorizes:{k}")
    if not isinstance(m["proposal_id"], str) \
            or not PID.match(m["proposal_id"]):
        errs.append("proposal_id")
    _check_order(m["load_order"], errs)
    _check_gate(m["gate"], errs)
    inv = m["invariants"]
    if not isinstance(inv, list) or len(inv) != len(set(inv)) \
            or set(inv) != INVARIANTS:
        errs.append("invariants")
    return errs


def _check_order(order, errs):
    if not isinstance(order, list) or not 4 <= len(order) <= 6:
        errs.append("load_order_len")
        return
    names = []
    for i, e in enumerate(order):
        if not isinstance(e, dict) or set(e) != ENTRY_KEYS:
            errs.append(f"entry_keys:{i}")
            return
        name = e["name"]
        names.append(name)
        if name not in NAMES:
            errs.append(f"name:{name}")
            continue
        if type(e["position"]) is not int or e["position"] != i:
            errs.append(f"position:{name}")
        if e["load"] != LOAD_EXACT[name]:
            errs.append(f"load:{name}")
        # 0-primario modem: primary=true so no reserved da posicao 0.
        if name in MODEM_NAMES:
            if e["primary"] is not False:
                errs.append(f"modem_primary:{name}")
            if i == 0:
                errs.append(f"modem_position_zero:{name}")
        elif name == "reserved_primary":
            if e["primary"] is not True or i != 0:
                errs.append("reserved_primary")
        elif e["primary"] is not False:
            errs.append(f"primary:{name}")
        deps = e["depends_on"]
        if not isinstance(deps, list) \
                or tuple(deps) != REQUIRED_DEPS[name]:
            errs.append(f"depends_on:{name}")
        else:
            for d in deps:  # dependencia estritamente anterior
                if d not in names[:-1]:
                    errs.append(f"dep_not_before:{name}:{d}")
    for required in ("reserved_primary", "ccci_core", "ccif_transport"):
        if names.count(required) != 1:
            errs.append(f"count:{required}")
    if names.count("prerequisite_placeholder") < 1:
        errs.append("count:prerequisite_placeholder")
    if "ccci_core" in names and "ccif_transport" in names and \
            names.index("ccci_core") > names.index("ccif_transport"):
        errs.append("ccif_before_ccci")


def _check_gate(g, errs):
    if not isinstance(g, dict) or set(g) != GATE_KEYS:
        errs.append("gate_keys")
        return
    if g["on_missing_dependency"] not in GATE_ACTIONS:
        errs.append("gate_missing_dep")
    if g["on_order_violation"] not in GATE_ACTIONS:
        errs.append("gate_order")
    if g["partial_load_allowed"] is not False:
        errs.append("partial_load")
    if g["auto_retry"] is not False:
        errs.append("auto_retry")
    if type(g["max_attempts"]) is not int or g["max_attempts"] != 0:
        errs.append("max_attempts")
    if g["fallback"] not in FALLBACKS:
        errs.append("fallback")


def main(argv):
    if len(argv) != 2:
        print("FAIL usage: modem_load_checker.py <manifest.json>")
        return 2
    try:
        m = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"FAIL unreadable: {exc}")
        return 2
    errs = check(m)
    if errs:
        print("FAIL " + "; ".join(errs))
        return 1
    print("PASS ordem CCCI/CCIF fail-closed, modem 0-primario, HW=0")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
