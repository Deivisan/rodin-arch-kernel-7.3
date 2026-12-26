#!/usr/bin/env python3
"""Checker fail-closed da arbitragem de propostas (w6-73-modem6).

Julga um manifesto JSON de *escalonamento sintetico* de propostas
somente-leitura do modem no rodin (MT6899, Linux 7.3): leases
shared/exclusive por recurso, teto de concorrencia, grafo wait-for
sem deadlock/inversao de prioridade, fairness (FIFO ou prioridade
com aging, espera limitada, quota por lane) e cooldown apos
excecao. NAO-FLASHABLE, HW=0: nao abre canal, nao le NVRAM, nao
reseta, nao vota power, nao executa nada do manifesto. Duvida,
chave desconhecida, tipo errado ou conflito calculado = FAIL.
Uso: modem6_checker.py MANIFESTO.json (0=PASS, 1=FAIL, 2=ilegivel).
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from modem6_matrix import (  # noqa: E402
    ALLOWED_EXPORT_FORMATS, ALLOWED_INCLUDE, ALLOWED_ON_CONFLICT,
    ALLOWED_ON_DEADLOCK, ALLOWED_POLICY, ALLOWED_PREEMPTION,
    ALLOWED_REDACTION, ALLOWED_STORE, ARBITRATION_KEYS,
    DISPOSITION_KEYS, FORBIDDEN_INCLUDE, FORBIDDEN_KEYS,
    MAX_CONCURRENT, MAX_COOLDOWN_S, MAX_DURATION_S, MAX_HORIZON_S,
    MAX_MAX_WAIT_S, MAX_OFFSET_S, MAX_PER_LANE, MAX_PRIORITY,
    MAX_PROPOSALS, MAX_RETAIN_DAYS, MAX_TOTAL_DURATION_S,
    MAX_WAIT_DEPTH, MAX_WAIT_FOR, MIN_CONCURRENT, MIN_COOLDOWN_S,
    MIN_DISTINCT_LANES, MIN_DURATION_S, MIN_HORIZON_S,
    MIN_MAX_WAIT_S, MIN_PER_LANE, MIN_PRIORITY, MIN_PROPOSALS,
    MIN_RETAIN_DAYS, PROPOSAL_KEYS, REQUIRED_INCLUDE,
    RESOURCE_ACCESS, RETENTION_KEYS, SACRED_RESOURCES, SCHEMA,
    SHORT_WINDOW_MAX_S, SHORT_WINDOW_RESOURCES, SOURCE_LANES,
    TOP_KEYS,
)

_ID_RE = re.compile(r"^synthetic-prop-[0-9a-f]{8}$")


def _scan_forbidden(obj, path, errs):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if not isinstance(k, str):
                errs.append(f"{path}: chave nao-string {k!r}")
                continue
            if k.lower() in FORBIDDEN_KEYS:
                errs.append(f"{path}.{k}: chave proibida "
                            "(conteudo/identidade)")
            _scan_forbidden(v, f"{path}.{k}", errs)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _scan_forbidden(v, f"{path}[{i}]", errs)


def _exact_keys(raw, keys, where, errs):
    if not isinstance(raw, dict):
        errs.append(f"{where}: nao e objeto")
        return False
    extra, missing = set(raw) - keys, keys - set(raw)
    if extra:
        errs.append(f"{where}: chaves desconhecidas {sorted(extra)}")
    if missing:
        errs.append(f"{where}: chaves ausentes {sorted(missing)}")
    return not extra and not missing


def _is_int(v):
    return type(v) is int  # bool nao e int aqui


def _int_range(raw, key, lo, hi, where, errs):
    v = raw.get(key)
    if not _is_int(v) or not lo <= v <= hi:
        errs.append(f"{where}.{key}: int {lo}..{hi} exigido, veio {v!r}")
        return None
    return v


def _false_exact(raw, key, where, errs):
    if raw.get(key) is not False:
        errs.append(f"{where}.{key}: false exato exigido, "
                    f"veio {raw.get(key)!r}")


def _check_arbitration(raw, errs):
    if not _exact_keys(raw, ARBITRATION_KEYS, "arbitration", errs):
        return None
    if raw["policy"] not in ALLOWED_POLICY:
        errs.append(f"arbitration.policy: fora da allowlist "
                    f"{raw['policy']!r}")
    if raw["preemption"] not in ALLOWED_PREEMPTION:
        errs.append("arbitration.preemption: so none (preemptar "
                    "lease de leitura e reset disfarcado)")
    # aging amarrado a politica: prioridade sem aging = starvation;
    # FIFO com aging declarado = politica incoerente.
    if raw["policy"] == "priority_with_aging" \
            and raw["aging_enabled"] is not True:
        errs.append("arbitration.aging_enabled: true exato exigido "
                    "em priority_with_aging")
    if raw["policy"] == "fair_fifo" and raw["aging_enabled"] is not False:
        errs.append("arbitration.aging_enabled: false exato exigido "
                    "em fair_fifo")
    vals = {
        "max_concurrent": _int_range(raw, "max_concurrent",
                                     MIN_CONCURRENT, MAX_CONCURRENT,
                                     "arbitration", errs),
        "max_per_lane": _int_range(raw, "max_per_lane", MIN_PER_LANE,
                                   MAX_PER_LANE, "arbitration", errs),
        "horizon_s": _int_range(raw, "horizon_s", MIN_HORIZON_S,
                                MAX_HORIZON_S, "arbitration", errs),
        "max_wait_s": _int_range(raw, "max_wait_s", MIN_MAX_WAIT_S,
                                 MAX_MAX_WAIT_S, "arbitration", errs),
        "cooldown_s": _int_range(raw, "cooldown_after_exception_s",
                                 MIN_COOLDOWN_S, MAX_COOLDOWN_S,
                                 "arbitration", errs),
    }
    vals["policy"] = raw["policy"]
    return vals


def _check_proposals(raw, arb, errs):
    """Devolve lista de propostas validas (dicts normalizados)."""
    if not isinstance(raw, list) \
            or not MIN_PROPOSALS <= len(raw) <= MAX_PROPOSALS:
        errs.append(f"proposals: lista de {MIN_PROPOSALS}.."
                    f"{MAX_PROPOSALS} exigida")
        return []
    props, ids = [], set()
    for i, p in enumerate(raw):
        where = f"proposals[{i}]"
        if not _exact_keys(p, PROPOSAL_KEYS, where, errs):
            continue
        pid = p["proposal_id"]
        if not isinstance(pid, str) or not _ID_RE.match(pid):
            errs.append(f"{where}.proposal_id: synthetic-prop-<8 hex> "
                        "exigido (id real nao viaja)")
            continue
        if pid in ids:
            errs.append(f"{where}.proposal_id: duplicado {pid}")
            continue
        ids.add(pid)
        if p["source_lane"] not in SOURCE_LANES:
            errs.append(f"{where}.source_lane: fora de w1..w5 "
                        f"{p['source_lane']!r}")
        res = p["resource"]
        if res not in RESOURCE_ACCESS:
            errs.append(f"{where}.resource: fora da allowlist {res!r} "
                        "(sagrado/tty/AT nunca sao recurso)")
        elif p["access"] not in RESOURCE_ACCESS[res]:
            extra = " (NVRAM sagrada: so shared_read)" \
                if res in SACRED_RESOURCES else ""
            errs.append(f"{where}.access: {p['access']!r} nao permitido "
                        f"em {res}{extra}")
        arrival = _int_range(p, "arrival_offset_s", 0, MAX_OFFSET_S,
                             where, errs)
        start = _int_range(p, "start_offset_s", 0, MAX_OFFSET_S,
                           where, errs)
        dur = _int_range(p, "duration_s", MIN_DURATION_S,
                         MAX_DURATION_S, where, errs)
        prio = _int_range(p, "priority", MIN_PRIORITY, MAX_PRIORITY,
                          where, errs)
        wf = p["wait_for"]
        if not isinstance(wf, list) or len(wf) > MAX_WAIT_FOR \
                or not all(isinstance(x, str) for x in wf) \
                or len(set(wf)) != len(wf):
            errs.append(f"{where}.wait_for: lista de ate {MAX_WAIT_FOR} "
                        "ids sem duplicado exigida")
            wf = []
        if pid in wf:
            errs.append(f"{where}.wait_for: espera por si mesma")
        if None in (arrival, start, dur, prio):
            continue
        if res in SHORT_WINDOW_RESOURCES and dur > SHORT_WINDOW_MAX_S:
            errs.append(f"{where}.duration_s: janela de {res} limitada "
                        f"a {SHORT_WINDOW_MAX_S}s")
        if start < arrival:
            errs.append(f"{where}: start antes da chegada")
        if arb and arb["max_wait_s"] is not None \
                and start - arrival > arb["max_wait_s"]:
            errs.append(f"{where}: espera {start - arrival}s acima de "
                        "max_wait_s (starvation)")
        if arb and arb["horizon_s"] is not None \
                and start + dur > arb["horizon_s"]:
            errs.append(f"{where}: termina apos o horizonte")
        props.append({"id": pid, "lane": p["source_lane"],
                      "resource": res, "access": p["access"],
                      "arrival": arrival, "start": start,
                      "end": start + dur, "duration": dur,
                      "priority": prio, "wait_for": list(wf)})
    if len(props) != len(raw):
        return props  # ja falhou; nao calcular sobre resto parcial
    _check_schedule(props, arb, errs)
    return props


def _overlap(a, b):
    return a["start"] < b["end"] and b["start"] < a["end"]


def _check_schedule(props, arb, errs):
    lanes = {}
    for p in props:
        lanes[p["lane"]] = lanes.get(p["lane"], 0) + 1
    if len(lanes) < MIN_DISTINCT_LANES:
        errs.append("proposals: arbitragem exige ao menos "
                    f"{MIN_DISTINCT_LANES} lanes distintas")
    if arb and arb["max_per_lane"] is not None:
        for lane, n in sorted(lanes.items()):
            if n > arb["max_per_lane"]:
                errs.append(f"proposals: lane {lane} com {n} acima da "
                            "quota max_per_lane (monopolio)")
    if sum(p["duration"] for p in props) > MAX_TOTAL_DURATION_S:
        errs.append("proposals: duracao total acima do orcamento de "
                    f"exposicao {MAX_TOTAL_DURATION_S}s")
    # leases: exclusivo exclui qualquer outro no mesmo recurso
    for i, a in enumerate(props):
        for b in props[i + 1:]:
            if a["resource"] == b["resource"] and _overlap(a, b) \
                    and "exclusive_read" in (a["access"], b["access"]):
                errs.append(f"lease: {a['id']} x {b['id']} sobrepoem "
                            f"em {a['resource']} com exclusivo")
    # concorrencia global (fim antes de inicio no mesmo instante)
    if arb and arb["max_concurrent"] is not None:
        events = sorted([(p["end"], -1) for p in props]
                        + [(p["start"], 1) for p in props])
        cur = peak = 0
        for _, delta in events:
            cur += delta
            peak = max(peak, cur)
        if peak > arb["max_concurrent"]:
            errs.append(f"concorrencia: pico {peak} acima de "
                        "max_concurrent")
    # cooldown global apos excecao: ninguem comeca na janela
    if arb and arb["cooldown_s"] is not None:
        for e in props:
            if e["resource"] != "exception_metadata":
                continue
            for p in props:
                if p is not e and e["start"] <= p["start"] \
                        < e["end"] + arb["cooldown_s"]:
                    errs.append(f"cooldown: {p['id']} comeca na janela "
                                f"de excecao/cooldown de {e['id']}")
    # fairness: ultrapassagem conforme a politica
    if arb and arb["policy"] in ALLOWED_POLICY:
        for a in props:
            for b in props:
                if a["arrival"] < b["arrival"] \
                        and a["start"] > b["start"]:
                    if arb["policy"] == "fair_fifo":
                        errs.append(f"fairness: {b['id']} ultrapassa "
                                    f"{a['id']} em fair_fifo")
                    elif b["priority"] >= a["priority"]:
                        errs.append(f"fairness: {b['id']} ultrapassa "
                                    f"{a['id']} sem prioridade maior")
    _check_wait_graph(props, errs)


def _check_wait_graph(props, errs):
    by_id = {p["id"]: p for p in props}
    for p in props:
        for wid in p["wait_for"]:
            w = by_id.get(wid)
            if w is None:
                errs.append(f"wait_for: {p['id']} espera id "
                            f"desconhecido {wid!r}")
                continue
            if p["start"] < w["end"]:
                errs.append(f"wait_for: {p['id']} comeca antes de "
                            f"{wid} terminar")
            if w["priority"] > p["priority"]:
                errs.append(f"wait_for: inversao de prioridade "
                            f"{p['id']} (p{p['priority']}) espera "
                            f"{wid} (p{w['priority']})")
    # ciclo = deadlock; profundidade limitada
    depth, visiting = {}, set()

    def visit(pid):
        if pid in depth:
            return depth[pid]
        if pid in visiting:
            errs.append(f"wait_for: ciclo/deadlock envolvendo {pid}")
            return MAX_WAIT_DEPTH + 1
        visiting.add(pid)
        d = 0
        for wid in by_id[pid]["wait_for"]:
            if wid in by_id and wid != pid:
                d = max(d, visit(wid) + 1)
        visiting.discard(pid)
        depth[pid] = d
        return d

    for p in props:
        if visit(p["id"]) > MAX_WAIT_DEPTH:
            errs.append(f"wait_for: cadeia de {p['id']} acima de "
                        f"{MAX_WAIT_DEPTH} (espera profunda)")
            break


def _check_disposition(raw, errs):
    if not _exact_keys(raw, DISPOSITION_KEYS, "disposition", errs):
        return
    if raw["on_conflict"] not in ALLOWED_ON_CONFLICT:
        errs.append("disposition.on_conflict: so reportar/parar/"
                    "escalar")
    if raw["on_deadlock"] not in ALLOWED_ON_DEADLOCK:
        errs.append("disposition.on_deadlock: so reportar/parar/"
                    "escalar (quebrar lease/reset proibido)")
    if raw["auto_action"] != "none":
        errs.append("disposition.auto_action: none exigido")
    if not _is_int(raw["max_auto_resets"]) or raw["max_auto_resets"] != 0:
        errs.append("disposition.max_auto_resets: 0 exato exigido")
    _false_exact(raw, "wake_lock", "disposition", errs)
    _false_exact(raw, "power_vote", "disposition", errs)


def _check_retention(raw, errs):
    if not _exact_keys(raw, RETENTION_KEYS, "retention", errs):
        return
    _int_range(raw, "retain_days", MIN_RETAIN_DAYS, MAX_RETAIN_DAYS,
               "retention", errs)
    if raw["store"] not in ALLOWED_STORE:
        errs.append("retention.store: metadata_only exigido")
    if raw["redaction_profile"] not in ALLOWED_REDACTION:
        errs.append("retention.redaction_profile: strict exigido")
    if raw["export_format"] not in ALLOWED_EXPORT_FORMATS:
        errs.append("retention.export_format: json/text exigido")
    inc = raw["include"]
    if not isinstance(inc, list) or not inc \
            or not all(isinstance(x, str) for x in inc) \
            or len(set(inc)) != len(inc):
        errs.append("retention.include: lista nao-vazia sem "
                    "duplicado exigida")
    else:
        bad = [x for x in inc if x in FORBIDDEN_INCLUDE
               or x not in ALLOWED_INCLUDE]
        if bad:
            errs.append(f"retention.include: fora da allowlist {bad!r}")
        if not REQUIRED_INCLUDE <= set(inc):
            errs.append("retention.include: schedule+arbitration "
                        "obrigatorios")
    for k in ("include_raw", "include_identity", "include_location"):
        _false_exact(raw, k, "retention", errs)


def check(manifest):
    """Lista de erros; vazia = PASS. Qualquer duvida = erro."""
    errs = []
    if not isinstance(manifest, dict):
        return ["manifesto: objeto JSON exigido"]
    _scan_forbidden(manifest, "$", errs)
    if not _exact_keys(manifest, TOP_KEYS, "$", errs):
        return errs
    if manifest["schema"] != SCHEMA:
        errs.append(f"schema: {SCHEMA} exigido")
    if manifest["kernel"] != "7.3":
        errs.append("kernel: 7.3 exigido")
    if manifest["device"] != "rodin" or manifest["soc"] != "mt6899":
        errs.append("device/soc: rodin/mt6899 exigidos")
    for k in ("flashable", "authorizes_flash", "authorizes_write",
              "authorizes_reset", "authorizes_power"):
        _false_exact(manifest, k, "$", errs)
    if manifest["synthetic"] is not True:
        errs.append("synthetic: true exato exigido (HW=0)")
    arb = _check_arbitration(manifest["arbitration"], errs)
    _check_proposals(manifest["proposals"], arb, errs)
    _check_disposition(manifest["disposition"], errs)
    _check_retention(manifest["retention"], errs)
    return errs


def main(argv):
    if len(argv) != 2:
        print("uso: modem6_checker.py MANIFESTO.json", file=sys.stderr)
        return 2
    try:
        manifest = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
    except Exception as exc:  # ilegivel/ausente tambem e fail-closed
        print(f"FAIL ilegivel: {exc}")
        return 2
    errs = check(manifest)
    if errs:
        for e in errs:
            print(f"FAIL {e}")
        return 1
    print("PASS arbitragem justa sem conflito, sem autorizacao")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
