#!/usr/bin/env python3
"""w1-73-boot: matriz gate x evidencia do boot 7.3 (rodin/MT6899).

NAO-FLASHABLE, HW0, authorizes=false, STOP_BEFORE_FLASH. Checker
fail-closed: tipo errado, chave desconhecida, evidencia fraca ou matriz
divergente e ERRO (rc=1), nunca passe silencioso. Criterio aberto e
bloqueio presente sao FAIL honesto (rc=1, errors=0). PASS (rc=0) so
significa consistencia interna do manifesto -- nunca autoriza flash,
reboot ou escrita em UFS, e o exemplo que passa e sintetico.

Uso: boot.py <manifest.json>   (rc 0=PASS, 1=FAIL/ERRO, 2=uso/IO)
"""
import json
import re
import sys

LANE = "w1-73-boot"
SCHEMA = 1

# Escada de forca da evidencia. QEMU fica abaixo de bancada de proposito:
# emulacao sem DTB rodin nao prova carga LK nem comportamento de hardware.
KIND_STRENGTH = {
    "doc": 1,
    "paper_audit": 2,
    "static_check": 3,
    "qemu": 4,
    "bench_ro": 5,
    "hw_log": 6,
    "human_ok": 7,
}
# human_ok so fecha criterio de autorizacao/flip; hw_log so bancada.
HUMAN_GATES = {"G0", "G5"}
HW_GATES = {"G4"}

# gate -> (dependencias canonicas, [(criterio, kind_minimo, qtd_minima)])
GATES = {
    "G0": (["G2"], [
        ("C-G0-OK", "human_ok", 1),
        ("C-G0-WINDOW", "human_ok", 1),
        ("C-G0-SCOPE", "paper_audit", 1),
    ]),
    "G1": ([], [
        ("C-G1-SERIES", "paper_audit", 1),
        ("C-G1-APPLY", "static_check", 1),
        ("C-G1-BUILD", "static_check", 2),
        ("C-G1-CHECKPATCH", "static_check", 1),
    ]),
    "G2": (["G1", "G3"], [
        ("C-G2-IMAGE", "static_check", 1),
        ("C-G2-INITRAMFS", "static_check", 1),
        ("C-G2-LK-LOAD", "bench_ro", 1),
        ("C-G2-AVB", "static_check", 1),
    ]),
    "G3": (["G1"], [
        ("C-G3-DTB", "static_check", 1),
        ("C-G3-DIFF", "paper_audit", 1),
        ("C-G3-HANDOFF", "bench_ro", 1),
    ]),
    "G4": (["G0", "G2", "G3"], [
        ("C-G4-SERIAL", "bench_ro", 1),
        ("C-G4-BENCH", "bench_ro", 1),
        ("C-G4-REHEARSAL", "bench_ro", 1),
    ]),
    "G5": (["G0", "G1", "G2", "G3", "G4"], [
        ("C-G5-BLOCK-PLAN", "paper_audit", 1),
        ("C-G5-FLIP-OK", "human_ok", 1),
        ("C-G5-ROLLBACK", "paper_audit", 1),
    ]),
}
GATE_ORDER = ["G1", "G3", "G2", "G0", "G4", "G5"]  # ordem topologica

BLOCKERS = {
    "G0": ["B-G0-NO-OK", "B-G0-NO-WINDOW"],
    "G1": ["B-G1-RECEIPT-ONLY", "B-G1-BLOCKED-TAIL", "B-G1-NO-SERIES-HASH"],
    "G2": ["B-G2-LK-UNKNOWN", "B-G2-LK-LOAD-ADDR-UNKNOWN",
           "B-G2-LK-DTB-HANDOFF-UNKNOWN", "B-G2-LK-HEADER-UNKNOWN",
           "B-G2-LK-AVB-UNKNOWN", "B-G2-NO-IMAGE", "B-G2-NO-INITRAMFS"],
    "G3": ["B-G3-DT-DIFF", "B-G3-NO-DTB"],
    "G4": ["B-G4-NO-SERIAL", "B-G4-NO-BENCH", "B-G4-NO-LOAD-REHEARSAL"],
    "G5": ["B-G5-NO-BLOCK-PLAN", "B-G5-NO-FLIP-OK"],
}

TOP_KEYS = {"schema", "lane", "target", "kernel", "flashable", "authorizes",
            "stop_before_flash", "synthetic", "hw_proof", "note",
            "evidence_registry", "gates", "matrix"}
EVIDENCE_KEYS = {"id", "kind", "ref", "sha256"}
GATE_KEYS = {"id", "depends_on", "claimed", "criteria", "blockers"}
CRITERION_KEYS = {"id", "satisfied", "evidence_ids"}
MATRIX_KEYS = {"criteria_total", "criteria_satisfied", "blockers",
               "evidence_kinds", "derived"}

WRITE_TOKENS = ("fastboot flash", "fastboot boot", "fastboot erase",
                "oem unlock", "oem lock", "dd if=", "mkfs", "> /dev/",
                "mtkclient", "kexec -e", "reboot recovery")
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
    if not isinstance(m["note"], str) or not m["note"].strip():
        err("E_NOTE", "vazia")
    elif m["synthetic"] is True and "SYNTHETIC_NOT_AUTHORIZATION" not in m["note"]:
        err("E_SYNTHETIC_LABEL", "note sem SYNTHETIC_NOT_AUTHORIZATION")
    elif m["synthetic"] is False and "SYNTHETIC" in m["note"]:
        err("E_SYNTHETIC_LABEL", "note sintetica em manifesto real")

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
            if any(t in low for t in WRITE_TOKENS):
                err("E_WRITE_TOKEN", eid)
            if PRIVATE_RE.search(ref):
                err("E_PRIVATE", eid)
        if kind == "doc":
            if sha != "":
                err("E_SHA", f"{eid}: doc nao carrega sha")
        elif not isinstance(sha, str) or not SHA_RE.match(sha):
            err("E_SHA", f"{eid}: sha256 invalido")
        # Esta lane nunca registra OK humano nem log de HW reais: o OK vive
        # fora do manifesto e HW segue 0. Presenca nao-sintetica = erro.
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
            if not c["satisfied"]:
                if ids:
                    err("E_OPEN_WITH_EVIDENCE", cid)
                fails.append(f"F_CRITERION_OPEN {cid}")
                continue
            # satisfied=true exige prova adequada; senao e erro, nao fail.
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
        matrix[gid] = {
            "criteria_total": len(canon),
            "criteria_satisfied": satisfied,
            "blockers": len(blockers),
            "evidence_kinds": sorted(kinds_used),
            "derived": derived[gid],
        }

    # ---- matriz declarada e recomputada, nunca confiavel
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
        print("uso: boot.py <manifest.json>", file=sys.stderr)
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
