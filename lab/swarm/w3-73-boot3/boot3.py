#!/usr/bin/env python3
"""w3-73-boot3: transicoes temporais e modos de falha do boot 7.3 (rodin/MT6899).

NAO-FLASHABLE, HW0, authorizes=false, STOP_BEFORE_FLASH. Terceira camada:
w1-73-boot diz SE pode avancar (gates G0-G5), w2-73-boot2 diz O QUE cada
estagio entrega (handoff H0-H5); aqui cada TRANSICAO (X1 preloader->LK,
X2 LK->kernel, X3 kernel->initramfs, X4 initramfs->root, X5 root->userspace,
X0 abort/rollback) precisa de sinal observavel, orcamento de tempo, assinatura
de falha distinguivel e janela sem escrita. Orcamentos sao TETOS propostos,
nunca medicoes: nenhum tempo foi medido no rodin nesta lane.

Checker fail-closed: tipo errado, chave desconhecida, evidencia fraca/
reutilizada/fora da transicao, ordem, matriz, timing ou prior_layers
divergentes sao ERRO (rc=1). Criterio aberto e bloqueio sao FAIL honesto
(rc=1, errors=0). PASS (rc=0) = consistencia interna do sintetico apenas;
nunca autoriza flash, reboot, troca de slot ou escrita em UFS.

Uso: boot3.py <manifest.json>   (rc 0=PASS, 1=FAIL/ERRO, 2=uso/IO)
"""
import json
import re
import sys

LANE = "w3-73-boot3"
SCHEMA = 1
PRIOR_LAYERS = ["w1-73-boot", "w2-73-boot2"]

KIND_STRENGTH = {"doc": 1, "paper_audit": 2, "static_check": 3, "qemu": 4,
                 "bench_ro": 5, "hw_log": 6, "human_ok": 7}
# Kind forte so na transicao que ele prova: human_ok so abort (X0), hw_log
# so userspace (X5, nunca real aqui), qemu so kernel em diante (X3-X5:
# emulacao nao prova preloader/LK do MT6899), bench_ro so X1/X2 (sonda
# read-only e o unico caminho para sinal de preloader/LK sem escrita).
HUMAN_GATES = {"X0"}
HW_GATES = {"X5"}
QEMU_GATES = {"X3", "X4", "X5"}
BENCH_GATES = {"X1", "X2"}

# transicao -> (dependencias, [(criterio, kind_minimo, qtd_minima)])
GATES = {
    "X0": (["X1", "X2", "X3", "X4", "X5"], [
        ("C-X0-ABORT-TRIGGER-TIME", "paper_audit", 1),
        ("C-X0-ROLLBACK-DEADLINE", "paper_audit", 1),
        ("C-X0-OK", "human_ok", 1),
    ]),
    "X1": ([], [
        ("C-X1-OBSERVABLE", "bench_ro", 1),
        ("C-X1-TIMEOUT", "paper_audit", 1),
        ("C-X1-FAIL-SIGNATURE", "paper_audit", 1),
        ("C-X1-NO-WRITE-WINDOW", "static_check", 1),
    ]),
    "X2": (["X1"], [
        ("C-X2-OBSERVABLE", "bench_ro", 1),
        ("C-X2-HANDOFF-TIME", "bench_ro", 2),
        ("C-X2-WATCHDOG", "paper_audit", 1),
        ("C-X2-FAIL-SIGNATURE", "paper_audit", 1),
    ]),
    "X3": (["X2"], [
        ("C-X3-UNPACK-TIME", "qemu", 1),
        ("C-X3-PANIC-SIGNATURE", "qemu", 1),
        ("C-X3-WATCHDOG-PET", "paper_audit", 1),
        ("C-X3-FAIL-SIGNATURE", "paper_audit", 1),
    ]),
    "X4": (["X3"], [
        ("C-X4-SWITCHROOT-TIME", "qemu", 1),
        ("C-X4-ROOT-WAIT-TIMEOUT", "paper_audit", 1),
        ("C-X4-FAIL-SIGNATURE", "qemu", 1),
        ("C-X4-RO-WINDOW", "paper_audit", 1),
    ]),
    "X5": (["X4"], [
        ("C-X5-FIRST-SERVICE", "qemu", 1),
        ("C-X5-LOGIN-OBSERVABLE", "paper_audit", 1),
        ("C-X5-FAIL-SIGNATURE", "paper_audit", 1),
    ]),
}
CHAIN_ORDER = ["X1", "X2", "X3", "X4", "X5", "X0"]
GATE_ORDER = CHAIN_ORDER

BLOCKERS = {
    "X0": ["B-X0-ABORT-UNDEFINED", "B-X0-ROLLBACK-UNDEFINED", "B-X0-NO-OK"],
    "X1": ["B-X1-NO-OBSERVABLE", "B-X1-TIMEOUT-UNKNOWN",
           "B-X1-FAIL-INDISTINGUISHABLE", "B-X1-WRITE-WINDOW-UNAUDITED"],
    "X2": ["B-X2-NO-OBSERVABLE", "B-X2-HANDOFF-UNMEASURED",
           "B-X2-WATCHDOG-UNKNOWN", "B-X2-FAIL-INDISTINGUISHABLE"],
    "X3": ["B-X3-NO-INITRAMFS", "B-X3-PANIC-UNOBSERVED",
           "B-X3-WATCHDOG-PET-UNKNOWN", "B-X3-FAIL-INDISTINGUISHABLE"],
    "X4": ["B-X4-SWITCHROOT-UNTESTED", "B-X4-ROOT-WAIT-UNBOUNDED",
           "B-X4-FAIL-INDISTINGUISHABLE", "B-X4-RW-RISK"],
    "X5": ["B-X5-NO-USERSPACE", "B-X5-LOGIN-UNOBSERVED",
           "B-X5-FAIL-INDISTINGUISHABLE"],
}

# Tetos de orcamento por transicao (ms). Proposta de teto, NAO medicao:
# declarar budget acima do teto, zero/negativo/bool, ou total que nao e a
# soma recomputada e erro. Abort (X0) tem de caber em menos da metade da
# soma das transicoes normais, senao o rollback nao e saida de emergencia.
TIMING_CAPS_MS = {"X1": 2000, "X2": 3000, "X3": 5000, "X4": 4000,
                  "X5": 8000, "X0": 10000}
TIMING_TOTAL_CAP_MS = sum(TIMING_CAPS_MS.values())  # 32000

TOP_KEYS = {"schema", "lane", "target", "kernel", "flashable", "authorizes",
            "stop_before_flash", "synthetic", "hw_proof", "note",
            "prior_layers", "chain_order", "timing_ms", "evidence_registry",
            "gates", "matrix"}
TIMING_KEYS = set(TIMING_CAPS_MS) | {"total"}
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
                   "hw_proof=1", "validado em hardware", "tempo medido no rodin")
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

    # ---- timing: tetos propostos, soma recomputada, abort curto
    t = m["timing_ms"]
    if not isinstance(t, dict) or set(t) != TIMING_KEYS:
        err("E_TIMING_KEYS", repr(sorted(t)) if isinstance(t, dict) else repr(t))
    else:
        vals = {}
        for gid, cap in TIMING_CAPS_MS.items():
            v = t[gid]
            if not _is_int(v):
                err("E_TIMING_TYPE", f"{gid}:{v!r}")
            elif v <= 0:
                err("E_TIMING_NONPOSITIVE", f"{gid}:{v}")
            elif v > cap:
                err("E_TIMING_OVER_CAP", f"{gid}:{v}>{cap}")
            else:
                vals[gid] = v
        if not _is_int(t["total"]):
            err("E_TIMING_TYPE", f"total:{t['total']!r}")
        elif len(vals) == len(TIMING_CAPS_MS):
            if t["total"] != sum(vals.values()):
                err("E_TIMING_SUM", f"total={t['total']} soma={sum(vals.values())}")
            if t["total"] > TIMING_TOTAL_CAP_MS:
                err("E_TIMING_OVER_CAP", f"total:{t['total']}>{TIMING_TOTAL_CAP_MS}")
            normal = sum(v for g, v in vals.items() if g != "X0")
            if vals["X0"] * 2 >= normal:
                err("E_TIMING_ABORT_LONG", f"X0={vals['X0']} normal={normal}")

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

    # ---- transicoes e criterios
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
        print("uso: boot3.py <manifest.json>", file=sys.stderr)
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
