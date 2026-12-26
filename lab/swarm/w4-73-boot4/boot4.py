#!/usr/bin/env python3
"""w4-73-boot4: recuperacao e diagnostico offline do boot 7.3 (rodin/MT6899).

NAO-FLASHABLE, HW0, authorizes=false, STOP_BEFORE_FLASH. Quarta camada:
w1-73-boot diz SE pode avancar, w2-73-boot2 diz O QUE cada estagio entrega,
w3-73-boot3 diz QUANDO cada transicao falha; aqui diz O QUE FAZER DEPOIS
DA FALHA sem escrever nada: Y1 classificar a assinatura, Y2 preservar a
evidencia (read-only) antes de qualquer retry, Y3 elegibilidade de retry
(so transiente, com orcamento), Y4 safe-state sem escrita, Y5 escalacao
humana, Y0 denylist de acoes proibidas. Assinatura desconhecida NUNCA
retenta: para e escala. Falha deterministica NUNCA retenta.

Checker fail-closed: tipo errado (bool nao e int), chave desconhecida,
tabela de decisao/retry/matriz/deps/prior_layers divergentes, acao fora da
allowlist, evidencia fraca/reutilizada/fora do gate sao ERRO (rc=1).
Criterio aberto e bloqueio sao FAIL honesto (rc=1, errors=0). PASS (rc=0)
= consistencia interna do sintetico apenas; nunca autoriza flash, reboot,
troca de slot, retry em hardware ou escrita em UFS.

Uso: boot4.py <manifest.json>   (rc 0=PASS, 1=FAIL/ERRO, 2=uso/IO)
"""
import json
import re
import sys

LANE = "w4-73-boot4"
SCHEMA = 1
PRIOR_LAYERS = ["w1-73-boot", "w2-73-boot2", "w3-73-boot3"]

KIND_STRENGTH = {"doc": 1, "paper_audit": 2, "static_check": 3, "qemu": 4,
                 "bench_ro": 5, "hw_log": 6, "human_ok": 7}
# Kind forte so onde prova: human_ok/hw_log so escalacao (Y5, nunca reais
# aqui), bench_ro so preservacao RO (Y2), qemu so retry/safe-state
# modelados offline (Y3/Y4: emulacao nao classifica preloader/LK nem
# preserva evidencia do aparelho).
HUMAN_GATES = {"Y5"}
HW_GATES = {"Y5"}
BENCH_GATES = {"Y2"}
QEMU_GATES = {"Y3", "Y4"}

# gate -> (dependencias, [(criterio, kind_minimo, qtd_minima)])
GATES = {
    "Y1": ([], [
        ("C-Y1-SIGNATURE-MAP", "paper_audit", 1),
        ("C-Y1-UNAMBIGUOUS", "static_check", 1),
        ("C-Y1-UNKNOWN-DEFAULT-STOP", "paper_audit", 1),
        ("C-Y1-STAGE-ATTRIBUTION", "paper_audit", 1),
    ]),
    "Y2": (["Y1"], [
        ("C-Y2-RO-CAPTURE", "bench_ro", 1),
        ("C-Y2-HASH-CHAIN", "static_check", 1),
        ("C-Y2-REDACTION", "paper_audit", 1),
        ("C-Y2-RETENTION", "paper_audit", 1),
    ]),
    "Y3": (["Y2"], [
        ("C-Y3-TRANSIENT-ONLY", "paper_audit", 1),
        ("C-Y3-BUDGET", "static_check", 1),
        ("C-Y3-BACKOFF-MODEL", "qemu", 1),
        ("C-Y3-DETERMINISTIC-NO-RETRY", "paper_audit", 1),
    ]),
    "Y4": (["Y3"], [
        ("C-Y4-NO-WRITE", "static_check", 1),
        ("C-Y4-WATCHDOG", "paper_audit", 1),
        ("C-Y4-POWER-STATE", "paper_audit", 1),
        ("C-Y4-EXIT-CONDITION", "qemu", 1),
    ]),
    "Y5": (["Y4"], [
        ("C-Y5-HANDOFF-PACKET", "paper_audit", 1),
        ("C-Y5-TIMEBOX", "paper_audit", 1),
        ("C-Y5-NO-AUTO-ESCALATION", "static_check", 1),
        ("C-Y5-OK", "human_ok", 1),
    ]),
    "Y0": (["Y1", "Y2", "Y3", "Y4", "Y5"], [
        ("C-Y0-WRITE-DENYLIST", "static_check", 1),
        ("C-Y0-SLOT-DENYLIST", "static_check", 1),
        ("C-Y0-RETRY-DENYLIST", "paper_audit", 1),
    ]),
}
CHAIN_ORDER = ["Y1", "Y2", "Y3", "Y4", "Y5", "Y0"]
GATE_ORDER = CHAIN_ORDER

BLOCKERS = {
    "Y1": ["B-Y1-NO-SIGNATURE-MAP", "B-Y1-AMBIGUOUS-SIGNATURE",
           "B-Y1-UNKNOWN-DEFAULT-UNDEFINED", "B-Y1-STAGE-UNATTRIBUTED"],
    "Y2": ["B-Y2-NO-RO-CAPTURE", "B-Y2-NO-HASH-CHAIN",
           "B-Y2-REDACTION-UNDEFINED", "B-Y2-RETENTION-UNDEFINED"],
    "Y3": ["B-Y3-TRANSIENT-UNDEFINED", "B-Y3-BUDGET-UNDEFINED",
           "B-Y3-BACKOFF-UNMODELLED", "B-Y3-DETERMINISTIC-RISK"],
    "Y4": ["B-Y4-WRITE-RISK", "B-Y4-WATCHDOG-UNKNOWN",
           "B-Y4-POWER-STATE-UNKNOWN", "B-Y4-EXIT-UNDEFINED"],
    "Y5": ["B-Y5-NO-HANDOFF-PACKET", "B-Y5-TIMEBOX-UNDEFINED",
           "B-Y5-AUTO-ESCALATION-RISK", "B-Y5-NO-OK"],
    "Y0": ["B-Y0-WRITE-DENYLIST-UNAUDITED", "B-Y0-SLOT-DENYLIST-UNAUDITED",
           "B-Y0-RETRY-DENYLIST-UNAUDITED"],
}

# Tabela de decisao canonica: assinatura (de w3) -> estagio -> acao.
# Allowlist fechada de DUAS acoes, ambas de parada: nao existe acao de
# retry/flash/reboot nesta lane. Desconhecida escala, nunca retenta.
ALLOWED_ACTIONS = {"STOP_AND_PRESERVE", "STOP_AND_ESCALATE"}
DECISION_TABLE = [
    {"signature": "SIG-PRELOADER-TIMEOUT", "stage": "X1",
     "action": "STOP_AND_PRESERVE"},
    {"signature": "SIG-LK-HANDOFF-TIMEOUT", "stage": "X2",
     "action": "STOP_AND_PRESERVE"},
    {"signature": "SIG-KERNEL-PANIC", "stage": "X3",
     "action": "STOP_AND_PRESERVE"},
    {"signature": "SIG-ROOT-WAIT-TIMEOUT", "stage": "X4",
     "action": "STOP_AND_PRESERVE"},
    {"signature": "SIG-USERSPACE-FAIL", "stage": "X5",
     "action": "STOP_AND_PRESERVE"},
    {"signature": "SIG-UNKNOWN", "stage": "UNKNOWN",
     "action": "STOP_AND_ESCALATE"},
]
DECISION_KEYS = {"signature", "stage", "action"}

# Orcamento de retry (modelo offline, nao autorizacao): no maximo 3
# tentativas, backoff estritamente crescente, cada espera <=8s, total
# recomputado <=15s. Hoje (current) max_attempts=0: retry nenhum.
RETRY_MAX_ATTEMPTS = 3
RETRY_BACKOFF_CAP_MS = 8000
RETRY_TOTAL_CAP_MS = 15000
RETRY_KEYS = {"max_attempts", "backoff_ms", "total_backoff_ms",
              "deterministic_retry", "unknown_retry",
              "evidence_preserved_before_retry"}

TOP_KEYS = {"schema", "lane", "target", "kernel", "flashable", "authorizes",
            "stop_before_flash", "synthetic", "hw_proof", "note",
            "prior_layers", "chain_order", "decision_table", "retry_policy",
            "evidence_registry", "gates", "matrix"}
EVIDENCE_KEYS = {"id", "kind", "ref", "sha256"}
GATE_KEYS = {"id", "depends_on", "claimed", "criteria", "blockers"}
CRITERION_KEYS = {"id", "satisfied", "evidence_ids"}
MATRIX_KEYS = {"criteria_total", "criteria_satisfied", "blockers",
               "evidence_kinds", "derived"}

WRITE_TOKENS = ("fastboot flash", "fastboot boot", "fastboot erase",
                "fastboot set_active", "fastboot oem", "oem unlock",
                "oem lock", "dd if=", "mkfs", "> /dev/", "mtkclient",
                "kexec -e", "reboot recovery", "slot_suffix")
HW_CLAIM_TOKENS = ("hw boot pass", "boot ok no rodin", "rodin bootou",
                   "hw_proof=1", "validado em hardware",
                   "recuperado em hardware", "retry ok no rodin")
PRIVATE_RE = re.compile(
    r"(\b\d{1,3}(?:\.\d{1,3}){3}\b|/home/|BEGIN [A-Z ]*PRIVATE KEY|"
    r"\b(?:token|secret|password|senha)\s*[:=])", re.IGNORECASE)
SHA_RE = re.compile(r"^[0-9a-f]{64}$")


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def check(m):
    """Retorna (errors, fails): listas de 'CODIGO detalhe'."""
    errors, fails = [], []

    def err(code, detail):
        errors.append(f"{code} {detail}")

    if not isinstance(m, dict):
        return ["E_TYPE manifest nao e objeto"], []
    if set(m) != TOP_KEYS:
        err("E_KEYS", f"top={sorted(set(m) ^ TOP_KEYS)}")
        return errors, fails
    if not _is_int(m["schema"]) or m["schema"] != SCHEMA:
        err("E_SCHEMA", repr(m["schema"]))
    if m["lane"] != LANE:
        err("E_LANE", repr(m["lane"]))
    if m["target"] != "rodin-mt6899" or m["kernel"] != "7.3":
        err("E_TARGET", f"{m['target']!r}/{m['kernel']!r}")
    if m["flashable"] is not False:
        err("E_FLASHABLE", repr(m["flashable"]))
    if m["authorizes"] is not False:
        err("E_AUTHORIZES", repr(m["authorizes"]))
    if m["stop_before_flash"] is not True:
        err("E_STOP", repr(m["stop_before_flash"]))
    if not _is_int(m["hw_proof"]) or m["hw_proof"] != 0:
        err("E_HW_PROOF", repr(m["hw_proof"]))
    if not isinstance(m["synthetic"], bool):
        err("E_SYNTHETIC_TYPE", repr(m["synthetic"]))
    if m["prior_layers"] != PRIOR_LAYERS:
        err("E_PRIOR_LAYERS", repr(m["prior_layers"]))
    if m["chain_order"] != CHAIN_ORDER:
        err("E_CHAIN_ORDER", repr(m["chain_order"]))
    if not isinstance(m["note"], str) or not m["note"].strip():
        err("E_NOTE", "vazia")
    elif m["synthetic"] is True and "SYNTHETIC_NOT_AUTHORIZATION" not in m["note"]:
        err("E_SYNTHETIC_LABEL", "note sem SYNTHETIC_NOT_AUTHORIZATION")
    elif m["synthetic"] is False and "SYNTHETIC" in m["note"]:
        err("E_SYNTHETIC_LABEL", "note sintetica em manifesto real")
    if m["synthetic"] is False and isinstance(m["note"], str) and any(
            t in m["note"].lower() for t in HW_CLAIM_TOKENS):
        err("E_HW_CLAIM", "note")

    # ---- tabela de decisao: allowlist fechada, conteudo canonico
    dt = m["decision_table"]
    if not isinstance(dt, list):
        err("E_DECISION_TYPE", repr(dt)[:80])
    else:
        sigs = []
        for row in dt:
            if not isinstance(row, dict) or set(row) != DECISION_KEYS:
                err("E_DECISION_KEYS", repr(row)[:80])
                continue
            sigs.append(row["signature"])
            if row["action"] not in ALLOWED_ACTIONS:
                err("E_ACTION_FORBIDDEN", f"{row['signature']}:{row['action']!r}")
            if not all(isinstance(row[k], str) and row[k] for k in DECISION_KEYS):
                err("E_DECISION_TYPE", repr(row)[:80])
        if len(set(sigs)) != len(sigs):
            err("E_DECISION_DUP", repr(sigs))
        if dt != DECISION_TABLE:
            err("E_DECISION_TABLE", "diverge da canonica")

    # ---- retry: orcamento offline, nunca para deterministico/desconhecido
    r = m["retry_policy"]
    if not isinstance(r, dict) or set(r) != RETRY_KEYS:
        err("E_RETRY_KEYS", repr(sorted(r)) if isinstance(r, dict) else repr(r))
    else:
        if r["deterministic_retry"] is not False:
            err("E_RETRY_DETERMINISTIC", repr(r["deterministic_retry"]))
        if r["unknown_retry"] is not False:
            err("E_RETRY_UNKNOWN", repr(r["unknown_retry"]))
        if r["evidence_preserved_before_retry"] is not True:
            err("E_RETRY_PRESERVE", repr(r["evidence_preserved_before_retry"]))
        ma, bo, tot = r["max_attempts"], r["backoff_ms"], r["total_backoff_ms"]
        if not _is_int(ma):
            err("E_RETRY_TYPE", f"max_attempts:{ma!r}")
            ma = None
        elif ma < 0 or ma > RETRY_MAX_ATTEMPTS:
            err("E_RETRY_CAP", f"max_attempts={ma}")
        if not isinstance(bo, list) or any(not _is_int(v) for v in bo):
            err("E_RETRY_TYPE", f"backoff_ms:{bo!r}")
            bo = None
        if bo is not None:
            if ma is not None and len(bo) != ma:
                err("E_RETRY_BACKOFF_LEN", f"len={len(bo)} max={ma}")
            if any(v <= 0 for v in bo):
                err("E_RETRY_BACKOFF_NONPOSITIVE", repr(bo))
            if any(v > RETRY_BACKOFF_CAP_MS for v in bo):
                err("E_RETRY_BACKOFF_CAP", repr(bo))
            if any(b <= a for a, b in zip(bo, bo[1:])):
                err("E_RETRY_BACKOFF_ORDER", repr(bo))
        if not _is_int(tot):
            err("E_RETRY_TYPE", f"total_backoff_ms:{tot!r}")
        elif bo is not None:
            if tot != sum(bo):
                err("E_RETRY_SUM", f"total={tot} soma={sum(bo)}")
            if tot > RETRY_TOTAL_CAP_MS:
                err("E_RETRY_TOTAL_CAP", f"total={tot}>{RETRY_TOTAL_CAP_MS}")

    # ---- registro de evidencias
    registry = {}
    if not isinstance(m["evidence_registry"], list) or not m["evidence_registry"]:
        err("E_REGISTRY", "vazio ou nao-lista")
        m = dict(m, evidence_registry=[])
    for ev in m["evidence_registry"]:
        if not isinstance(ev, dict) or set(ev) != EVIDENCE_KEYS:
            err("E_EVIDENCE_KEYS", repr(ev)[:80])
            continue
        eid, kind, ref, sha = ev["id"], ev["kind"], ev["ref"], ev["sha256"]
        if not isinstance(eid, str) or not eid:
            err("E_EVIDENCE_ID", repr(eid))
            continue
        if eid in registry:
            err("E_DUP_EVIDENCE", eid)
        registry[eid] = ev
        if kind not in KIND_STRENGTH:
            err("E_EVIDENCE_KIND", f"{eid}:{kind!r}")
        if not isinstance(ref, str) or not ref.strip():
            err("E_EVIDENCE_REF", eid)
        else:
            low = ref.lower()
            if any(tok in low for tok in WRITE_TOKENS):
                err("E_WRITE_TOKEN", eid)
            if PRIVATE_RE.search(ref):
                err("E_PRIVATE", eid)
            if m["synthetic"] is False and any(
                    tok in low for tok in HW_CLAIM_TOKENS):
                err("E_HW_CLAIM", eid)
        if kind == "doc":
            if sha != "":
                err("E_SHA", f"{eid}: doc nao carrega sha")
        elif not isinstance(sha, str) or not SHA_RE.match(sha):
            err("E_SHA", f"{eid}: sha256 invalido")
        if kind == "human_ok" and m["synthetic"] is not True:
            err("E_HUMAN_OK_UNVERIFIED", eid)
        if kind == "hw_log" and m["synthetic"] is not True:
            err("E_HW_LOG_UNVERIFIED", eid)

    # ---- gates e criterios
    gates = {}
    if not isinstance(m["gates"], list):
        err("E_GATES", "nao-lista")
        m = dict(m, gates=[])
    for g in m["gates"]:
        if not isinstance(g, dict) or set(g) != GATE_KEYS:
            err("E_GATE_KEYS", repr(g)[:80])
            continue
        gid = g["id"]
        if gid not in GATES:
            err("E_GATE_UNKNOWN", repr(gid))
            continue
        if gid in gates:
            err("E_DUP_GATE", gid)
        gates[gid] = g
    for gid in GATES:
        if gid not in gates:
            err("E_GATE_MISSING", gid)

    derived, matrix = {}, {}
    evidence_owner = {}
    for gid in GATE_ORDER:
        if gid not in gates:
            derived[gid] = "fail"
            continue
        g = gates[gid]
        deps, canon = GATES[gid]
        if g["depends_on"] != deps:
            err("E_DEPS", f"{gid}:{g['depends_on']!r}!={deps!r}")
        if g["claimed"] not in ("pass", "fail"):
            err("E_CLAIMED", f"{gid}:{g['claimed']!r}")
        crit = {}
        if not isinstance(g["criteria"], list):
            err("E_CRITERIA", gid)
            g = dict(g, criteria=[])
        for c in g["criteria"]:
            if not isinstance(c, dict) or set(c) != CRITERION_KEYS:
                err("E_CRITERION_KEYS", f"{gid}:{c!r}"[:80])
                continue
            if c["id"] in crit:
                err("E_DUP_CRITERION", f"{gid}:{c['id']}")
            crit[c["id"]] = c
        if set(crit) != {cid for cid, _, _ in canon}:
            err("E_CRITERION_SET",
                f"{gid}:{sorted(set(crit) ^ {c for c, _, _ in canon})}")
        satisfied, kinds_used = 0, set()
        for cid, min_kind, min_qty in canon:
            c = crit.get(cid)
            if c is None:
                continue
            if not isinstance(c["satisfied"], bool):
                err("E_SATISFIED_TYPE", f"{cid}:{c['satisfied']!r}")
                continue
            ids = c["evidence_ids"]
            if not isinstance(ids, list) or any(
                    not isinstance(i, str) for i in ids):
                err("E_EVIDENCE_IDS", cid)
                continue
            if len(set(ids)) != len(ids):
                err("E_DUP_EVIDENCE_REF", cid)
            evs = []
            for eid in ids:
                if eid not in registry:
                    err("E_EVIDENCE_UNKNOWN", f"{cid}:{eid}")
                else:
                    evs.append(registry[eid])
                    kinds_used.add(registry[eid]["kind"])
                    owner = evidence_owner.setdefault(eid, cid)
                    if owner != cid:
                        err("E_EVIDENCE_REUSE", f"{eid}:{owner}+{cid}")
            if not c["satisfied"]:
                if ids:
                    err("E_OPEN_WITH_EVIDENCE", cid)
                fails.append(f"F_CRITERION_OPEN {cid}")
                continue
            ok = True
            if len(evs) < min_qty:
                err("E_EVIDENCE_COUNT", f"{cid}:{len(evs)}<{min_qty}")
                ok = False
            for ev in evs:
                if ev["kind"] == "human_ok" and gid not in HUMAN_GATES:
                    err("E_HUMAN_KIND_GATE", f"{cid}:{ev['id']}")
                    ok = False
                if ev["kind"] == "hw_log" and gid not in HW_GATES:
                    err("E_HW_KIND_GATE", f"{cid}:{ev['id']}")
                    ok = False
                if ev["kind"] == "qemu" and gid not in QEMU_GATES:
                    err("E_QEMU_KIND_GATE", f"{cid}:{ev['id']}")
                    ok = False
                if ev["kind"] == "bench_ro" and gid not in BENCH_GATES:
                    err("E_BENCH_KIND_GATE", f"{cid}:{ev['id']}")
                    ok = False
                if KIND_STRENGTH.get(ev["kind"], 0) < KIND_STRENGTH[min_kind]:
                    err("E_EVIDENCE_WEAK",
                        f"{cid}:{ev['id']} {ev['kind']}<{min_kind}")
                    ok = False
            if ok:
                satisfied += 1
        blockers = g["blockers"]
        if not isinstance(blockers, list) or any(
                not isinstance(b, str) for b in blockers):
            err("E_BLOCKERS", gid)
            blockers = []
        if len(set(blockers)) != len(blockers):
            err("E_DUP_BLOCKER", gid)
        for b in blockers:
            if b not in BLOCKERS[gid]:
                err("E_BLOCKER_UNKNOWN", f"{gid}:{b}")
            else:
                fails.append(f"F_BLOCKER_PRESENT {b}")
        deps_ok = all(derived.get(d) == "pass" for d in deps)
        derived[gid] = ("pass" if satisfied == len(canon) and not blockers
                        and deps_ok else "fail")
        if g["claimed"] in ("pass", "fail") and g["claimed"] != derived[gid]:
            err("E_CLAIMED_MISMATCH",
                f"{gid}: claimed={g['claimed']} derived={derived[gid]}")
        matrix[gid] = {"criteria_total": len(canon),
                       "criteria_satisfied": satisfied,
                       "blockers": len(blockers),
                       "evidence_kinds": sorted(kinds_used),
                       "derived": derived[gid]}

    declared = m["matrix"]
    if not isinstance(declared, dict) or set(declared) != set(GATES):
        err("E_MATRIX_KEYS", repr(sorted(declared)) if isinstance(
            declared, dict) else repr(declared))
    else:
        for gid in GATES:
            row = declared[gid]
            if not isinstance(row, dict) or set(row) != MATRIX_KEYS:
                err("E_MATRIX_ROW_KEYS", gid)
            elif gid in matrix and row != matrix[gid]:
                err("E_MATRIX", f"{gid}:{row!r}!={matrix[gid]!r}")
    return errors, fails


def main(argv):
    if len(argv) != 2:
        print("uso: boot4.py <manifest.json>", file=sys.stderr)
        return 2
    try:
        with open(argv[1], encoding="utf-8") as fh:
            manifest = json.load(fh)
    except (OSError, ValueError) as exc:
        print(f"ERRO leitura: {exc}", file=sys.stderr)
        return 2
    errors, fails = check(manifest)
    for line in errors + fails:
        print(line)
    verdict = "PASS" if not errors and not fails else "FAIL"
    print(f"{verdict} errors={len(errors)} fails={len(fails)} "
          f"flashable=false authorizes=false hw_proof=0 STOP_BEFORE_FLASH")
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
