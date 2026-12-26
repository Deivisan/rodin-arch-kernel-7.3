#!/usr/bin/env python3
"""w7-73-scp7: contrato de ausencia/degradacao do SCP (offline, fail-closed).

Eixo distinto de w1-73-scp (firmware/cores/IPI/lifecycle assumindo SCP
presente): aqui o desenho assume SCP ausente ou sem resposta -- o modo de
falha visto no sensorhub no 6.6 -- e exige que nenhum consumidor bloqueie
o boot do AP, fabrique dado, sirva stale sem flag nem retente sem limite.
Nao carrega firmware, nao boota SCP, nao envia IPI. HW=0, NAO-FLASHABLE.
"""
import json
import re
import sys
from pathlib import Path

TOP = {"lane", "kernel", "flashable", "authorizes", "hw_evidence",
       "scp_assumption", "boot_budget_ms", "consumers", "recovery",
       "actions", "gates"}
CONSUMER = {"name", "criticality", "boot_blocking", "fallback",
            "timeout_ms", "max_retries", "retry_backoff_ms", "data_policy",
            "stale_max_ms", "stale_flag_required",
            "fabricated_data_allowed", "zero_fill_as_valid",
            "error_surface", "log_budget", "wakeup_source_allowed",
            "probe_order", "depends_on"}
RECOVERY = {"max_reprobe", "reprobe_interval_ms",
            "reprobe_requires_presence_proof", "power_cycle_scp",
            "infinite_retry"}
ACTIONS = {"load_firmware", "boot_scp", "send_ipi", "flash", "reboot",
           "write_ufs"}
GATE = {"name", "status", "proof", "authorizes"}
REQUIRED_GATES = {"scp_presence_proof", "sensorhub_enumeration",
                  "absence_boot_observed", "deivison_ok"}
# criticality -> fallbacks admitidos com SCP ausente. "required" nao pode
# sumir em silencio nem servir stale: falha visivel. Os demais podem
# desligar limpo ou servir ultimo valor conhecido, sempre sinalizado.
FALLBACKS = {
    "required": {"fail_visible"},
    "degraded": {"disable_cleanly", "last_known_flagged"},
    "optional": {"disable_cleanly", "last_known_flagged"},
}
ERROR_SURFACES = {"propagate_enodev", "log_once_and_disable",
                  "status_unavailable"}
NAME_RE = re.compile(r"^[a-z][a-z0-9_]{2,31}$")


def _int(v):
    return type(v) is int  # bool nao e int aqui


def _keys(obj, want, where, err):
    if not isinstance(obj, dict):
        err.append(f"{where}: nao e objeto")
        return False
    if set(obj) != want:
        err.append(f"{where}: chaves {sorted(set(obj) ^ want)}")
        return False
    return True


def _false(obj, key, where, err):
    if obj.get(key) is not False:
        err.append(f"{where}.{key}: deve ser false (bool)")


def validate(doc):
    """Retorna lista de erros; [] = PASS. Nunca levanta excecao."""
    err = []
    try:
        _validate(doc, err)
    except Exception as exc:  # entrada malformada reprova, nao explode
        err.append(f"malformado: {type(exc).__name__}")
    return err


def _validate(doc, err):
    if not _keys(doc, TOP, "top", err):
        return
    if doc["lane"] != "w7-73-scp7" or type(doc["lane"]) is not str:
        err.append("lane")
    if doc["kernel"] != "7.3" or type(doc["kernel"]) is not str:
        err.append("kernel")
    _false(doc, "flashable", "top", err)
    _false(doc, "authorizes", "top", err)
    if not _int(doc["hw_evidence"]) or doc["hw_evidence"] != 0:
        err.append("hw_evidence: deve ser int 0")
    # Assuncao de desenho, nao afirmacao de hardware: afirmar presenca
    # (ou ausencia provada no 7.3) com HW=0 reprova.
    if doc["scp_assumption"] != "absent_or_unresponsive":
        err.append("scp_assumption")
    budget = doc["boot_budget_ms"]
    if not _int(budget) or not 100 <= budget <= 30000:
        err.append("boot_budget_ms")
        budget = None

    consumers = doc["consumers"]
    if not isinstance(consumers, list) or len(consumers) < 2:
        err.append("consumers: lista com >=2")
        consumers = []
    names, orders, total_wait = [], [], 0
    graph = {}
    for i, c in enumerate(consumers):
        w = f"consumers[{i}]"
        if not _keys(c, CONSUMER, w, err):
            continue
        name = c["name"]
        if type(name) is not str or not NAME_RE.match(name):
            err.append(f"{w}.name")
            continue
        names.append(name)
        crit = c["criticality"]
        if type(crit) is not str or crit not in FALLBACKS:
            err.append(f"{w}.criticality")
            crit = None
        fb = c["fallback"]
        if crit and (type(fb) is not str or fb not in FALLBACKS[crit]):
            err.append(f"{w}.fallback incompativel com {crit}")
        # Nucleo da lane: SCP ausente nunca bloqueia o boot do AP,
        # nunca vira wakeup, nunca fabrica dado nem zero-como-valido.
        for k in ("boot_blocking", "fabricated_data_allowed",
                  "zero_fill_as_valid", "wakeup_source_allowed"):
            _false(c, k, w, err)
        t, r, b = c["timeout_ms"], c["max_retries"], c["retry_backoff_ms"]
        if not _int(t) or not 10 <= t <= 5000:
            err.append(f"{w}.timeout_ms")
            t = None
        if not _int(r) or not 0 <= r <= 3:
            err.append(f"{w}.max_retries")
            r = None
        if not _int(b) or (r == 0 and b != 0) or \
                (r is not None and r > 0 and not 10 <= b <= 5000):
            err.append(f"{w}.retry_backoff_ms")
            b = None
        if None not in (t, r, b):
            total_wait += t * (r + 1) + b * r
        pol = c["data_policy"]
        want_pol = "last_known_flagged" if fb == "last_known_flagged" \
            else "no_data"
        if pol != want_pol:
            err.append(f"{w}.data_policy != {want_pol}")
        if pol == "last_known_flagged":
            if not _int(c["stale_max_ms"]) or \
                    not 1 <= c["stale_max_ms"] <= 60000:
                err.append(f"{w}.stale_max_ms limitado obrigatorio")
            if c["stale_flag_required"] is not True:
                err.append(f"{w}.stale_flag_required")
        elif pol == "no_data":
            if c["stale_max_ms"] is not None:
                err.append(f"{w}.stale_max_ms deve ser null sem stale")
            _false(c, "stale_flag_required", w, err)
        es = c["error_surface"]
        if type(es) is not str or es not in ERROR_SURFACES:
            err.append(f"{w}.error_surface")
        elif crit == "required" and es != "propagate_enodev":
            err.append(f"{w}.error_surface: required propaga ENODEV")
        if not _int(c["log_budget"]) or not 1 <= c["log_budget"] <= 3:
            err.append(f"{w}.log_budget")
        o = c["probe_order"]
        if not _int(o) or o < 1:
            err.append(f"{w}.probe_order")
        else:
            orders.append(o)
        deps = c["depends_on"]
        if not isinstance(deps, list) or \
                any(type(d) is not str for d in deps) or \
                len(set(deps)) != len(deps) or name in deps:
            err.append(f"{w}.depends_on")
            deps = []
        graph[name] = (o if _int(o) else None, deps)
    if len(set(names)) != len(names):
        err.append("consumers: nome duplicado")
    if len(set(orders)) != len(orders):
        err.append("consumers: probe_order duplicado")
    if names.count("sensorhub") != 1:
        err.append("consumers: sensorhub exatamente um")
    if budget is not None and total_wait > budget:
        err.append(f"espera total {total_wait}ms > boot_budget {budget}ms")
    for name, (order, deps) in graph.items():
        for d in deps:
            if d not in graph:
                err.append(f"{name}: depende de desconhecido {d}")
            elif order is not None and graph[d][0] is not None and \
                    graph[d][0] >= order:
                err.append(f"{name}: dependencia {d} nao vem antes")
    # Ciclo no grafo de dependencias = deadlock de probe sem SCP.
    state = {}

    def visit(n):
        state[n] = 1
        for d in graph.get(n, (None, []))[1]:
            if d in graph and (state.get(d) == 1 or
                               (state.get(d, 0) == 0 and visit(d))):
                return True
        state[n] = 2
        return False

    if any(state.get(n, 0) == 0 and visit(n) for n in list(graph)):
        err.append("consumers: ciclo de dependencias")

    rec = doc["recovery"]
    if _keys(rec, RECOVERY, "recovery", err):
        m, iv = rec["max_reprobe"], rec["reprobe_interval_ms"]
        if not _int(m) or not 0 <= m <= 5:
            err.append("recovery.max_reprobe")
            m = None
        if m == 0 and iv is not None:
            err.append("recovery.reprobe_interval_ms deve ser null")
        if m is not None and m > 0 and \
                (not _int(iv) or not 1000 <= iv <= 60000):
            err.append("recovery.reprobe_interval_ms")
        if m is not None and m > 0 and _int(iv) and m * iv > 300000:
            err.append("recovery: janela de reprobe > 300s")
        want_proof = bool(m)
        if rec["reprobe_requires_presence_proof"] is not want_proof:
            err.append("recovery.reprobe_requires_presence_proof")
        _false(rec, "power_cycle_scp", "recovery", err)
        _false(rec, "infinite_retry", "recovery", err)

    act = doc["actions"]
    if _keys(act, ACTIONS, "actions", err):
        for k in sorted(ACTIONS):
            _false(act, k, "actions", err)

    gates = doc["gates"]
    if not isinstance(gates, list) or len(gates) < len(REQUIRED_GATES):
        err.append("gates: lista insuficiente")
        gates = []
    gnames = []
    for i, g in enumerate(gates):
        w = f"gates[{i}]"
        if not _keys(g, GATE, w, err):
            continue
        if type(g["name"]) is not str or not NAME_RE.match(g["name"]):
            err.append(f"{w}.name")
        else:
            gnames.append(g["name"])
        if g["status"] != "pending":
            err.append(f"{w}.status")
        _false(g, "proof", w, err)
        _false(g, "authorizes", w, err)
    if len(set(gnames)) != len(gnames):
        err.append("gates: duplicado")
    if not REQUIRED_GATES <= set(gnames):
        err.append(f"gates: faltam {sorted(REQUIRED_GATES - set(gnames))}")


def main(argv):
    if len(argv) != 2:
        print("uso: scp7_absence_check.py <contrato.json>", file=sys.stderr)
        return 2
    try:
        doc = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"FAIL leitura: {type(exc).__name__}")
        return 2
    errors = validate(doc)
    if errors:
        for e in errors:
            print(f"FAIL {e}")
        return 1
    print("PASS scp7 ausencia/degradacao (HW=0, NAO-FLASHABLE)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
