#!/usr/bin/env python3
"""w2-73-boot2: contratos de handoff da cadeia de boot 7.3 (rodin/MT6899).

NAO-FLASHABLE, HW0, authorizes=false, STOP_BEFORE_FLASH. Segunda camada
sobre a matriz G0-G5 da w1-73-boot: aqui cada estagio da cadeia
(H1 imagem -> H2 LK -> H3 kernel inicial -> H4 userspace, mais H0
autorizacao e H5 rollback/abort) tem contrato de entrada/saida proprio.
Checker fail-closed: tipo errado, chave desconhecida, evidencia fraca,
reutilizada ou fora do estagio, ordem da cadeia ou matriz divergentes
sao ERRO (rc=1), nunca passe silencioso. Criterio aberto e bloqueio
presente sao FAIL honesto (rc=1, errors=0). PASS (rc=0) so significa
consistencia interna do manifesto sintetico -- nunca autoriza flash,
reboot, troca de slot ou escrita em UFS.

Uso: boot2.py <manifest.json>   (rc 0=PASS, 1=FAIL/ERRO, 2=uso/IO)
"""
import json
import re
import sys

LANE = "w2-73-boot2"
SCHEMA = 1

# Escada de forca da evidencia. QEMU abaixo de bancada de proposito:
# emulacao prova unpack de initramfs/switch_root genericos, mas nao prova
# carga LK, ponteiro de DTB nem console serial do rodin.
KIND_STRENGTH = {
    "doc": 1,
    "paper_audit": 2,
    "static_check": 3,
    "qemu": 4,
    "bench_ro": 5,
    "hw_log": 6,
    "human_ok": 7,
}
# Cada kind forte so e admissivel nos estagios que ele pode provar:
# human_ok so autorizacao/rollback, hw_log so userspace (nunca nesta lane
# de forma real), qemu so kernel inicial/userspace, bench_ro so LK/kernel.
HUMAN_GATES = {"H0", "H5"}
HW_GATES = {"H4"}
QEMU_GATES = {"H3", "H4"}
BENCH_GATES = {"H2", "H3"}

# estagio -> (dependencias canonicas, [(criterio, kind_minimo, qtd_minima)])
GATES = {
    "H0": (["H4"], [
        ("C-H0-W1-REF", "paper_audit", 1),
        ("C-H0-SCOPE", "paper_audit", 1),
        ("C-H0-OK", "human_ok", 1),
    ]),
    "H1": ([], [
        ("C-H1-HEADER", "static_check", 1),
        ("C-H1-OFFSETS", "static_check", 2),
        ("C-H1-SIZE-BUDGET", "static_check", 1),
        ("C-H1-CMDLINE", "paper_audit", 1),
    ]),
    "H2": (["H1"], [
        ("C-H2-LOAD-ADDR", "bench_ro", 1),
        ("C-H2-DTB-PTR", "bench_ro", 1),
        ("C-H2-MEMMAP", "paper_audit", 1),
        ("C-H2-AVB-CHAIN", "static_check", 1),
    ]),
    "H3": (["H2"], [
        ("C-H3-ENTRY", "static_check", 1),
        ("C-H3-CONSOLE", "bench_ro", 1),
        ("C-H3-INITRAMFS-UNPACK", "qemu", 1),
        ("C-H3-RESERVED-MEM", "paper_audit", 1),
    ]),
    "H4": (["H3"], [
        ("C-H4-ROOT-ID", "paper_audit", 1),
        ("C-H4-SWITCHROOT", "qemu", 1),
        ("C-H4-RO-MOUNT", "paper_audit", 1),
    ]),
    "H5": (["H0", "H1", "H2", "H3", "H4"], [
        ("C-H5-ROLLBACK", "paper_audit", 1),
        ("C-H5-ABORT-TRIGGERS", "paper_audit", 1),
        ("C-H5-FLIP-OK", "human_ok", 1),
    ]),
}
# Ordem topologica de derivacao = ordem da cadeia + meta-estagios no fim.
CHAIN_ORDER = ["H1", "H2", "H3", "H4", "H0", "H5"]
GATE_ORDER = CHAIN_ORDER

BLOCKERS = {
    "H0": ["B-H0-W1-OPEN", "B-H0-NO-OK", "B-H0-SCOPE-UNDEFINED"],
    "H1": ["B-H1-NO-IMAGE", "B-H1-HEADER-UNKNOWN",
           "B-H1-OFFSETS-UNKNOWN", "B-H1-SIZE-UNMEASURED"],
    "H2": ["B-H2-LK-LOAD-UNKNOWN", "B-H2-DTB-PTR-UNKNOWN",
           "B-H2-MEMMAP-UNKNOWN", "B-H2-AVB-UNKNOWN"],
    "H3": ["B-H3-ENTRY-UNVERIFIED", "B-H3-CONSOLE-UNKNOWN",
           "B-H3-NO-INITRAMFS", "B-H3-RESERVED-UNAUDITED"],
    "H4": ["B-H4-ROOT-UNKNOWN", "B-H4-SWITCHROOT-UNTESTED",
           "B-H4-RW-RISK"],
    "H5": ["B-H5-NO-ROLLBACK", "B-H5-NO-ABORT-PLAN", "B-H5-NO-FLIP-OK"],
}

TOP_KEYS = {"schema", "lane", "target", "kernel", "flashable", "authorizes",
            "stop_before_flash", "synthetic", "hw_proof", "note",
            "chain_order", "evidence_registry", "gates", "matrix"}
EVIDENCE_KEYS = {"id", "kind", "ref", "sha256"}
GATE_KEYS = {"id", "depends_on", "claimed", "criteria", "blockers"}
CRITERION_KEYS = {"id", "satisfied", "evidence_ids"}
MATRIX_KEYS = {"criteria_total", "criteria_satisfied", "blockers",
               "evidence_kinds", "derived"}

WRITE_TOKENS = ("fastboot flash", "fastboot boot", "fastboot erase",
                "fastboot set_active", "fastboot oem", "oem unlock",
                "oem lock", "dd if=", "mkfs", "> /dev/", "mtkclient",
                "kexec -e", "reboot recovery", "slot_suffix")
# Reivindicar boot de HW em manifesto nao-sintetico e erro: HW segue 0 e
# nenhum log real vive nesta lane.
HW_CLAIM_TOKENS = ("hw boot pass", "boot ok no rodin", "rodin bootou",
                   "hw_proof=1", "validado em hardware")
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
            if m["synthetic"] is False and any(
                    t in low for t in HW_CLAIM_TOKENS):
                err("E_HW_CLAIM", eid)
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

    # ---- estagios e criterios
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
    evidence_owner = {}  # eid -> criterio; uma prova, um contrato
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
        print("uso: boot2.py <manifest.json>", file=sys.stderr)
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
