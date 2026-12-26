#!/usr/bin/env python3
"""w6-73-boot6 checker: mapa de memoria/orcamento de regioes 7.3.

NAO-FLASHABLE, HW0, authorizes=false, STOP_BEFORE_FLASH. Recomputa
intervalos, overlap, guard gap, ordem de layout, tetos, totais e matriz
em vez de confiar neles: regiao mapeada exige offset/size/align validos
e dono canonico; nao-mapeada exige zeros (residuo e erro); intervalos
que se cruzam ou encostam sem guard sao erro; reservada writable antes
do kernel e erro. Offsets sao proposta abstrata, nao o mapa do MT6899.

Checker fail-closed (stdlib): tipo errado (bool nao e int), chave
desconhecida, prior_layers/chain_order/deps/matriz divergentes,
evidencia fraca/reutilizada/fora do gate sao ERRO (rc=1). Criterio
aberto e bloqueio sao FAIL honesto (rc=1, errors=0). PASS (rc=0) =
consistencia interna do sintetico apenas; nunca autoriza escrita.

Uso: boot6_checker.py <manifest.json>  (rc 0=PASS, 1=FAIL/ERRO, 2=uso/IO)
"""
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from boot6_catalog import (  # noqa: E402
    ALIGN_ALLOWED_KIB, BENCH_GATES, BLOCKERS, CHAIN_ORDER, GATE_ORDER,
    GATES, GUARD_MIN_KIB, HUMAN_GATES, HW_GATES, KIND_STRENGTH, LANE,
    PRIOR_LAYERS, QEMU_GATES, REGION_CAP_KIB, REGION_IDS, REGION_KEYS,
    REGION_OWNER, REGION_WRITABLE_ALLOWED, SCHEMA, TOTAL_CAP_KIB,
    TOTALS_KEYS)

TOP_KEYS = {"schema", "lane", "target", "kernel", "flashable", "authorizes",
            "stop_before_flash", "synthetic", "hw_proof", "note",
            "prior_layers", "chain_order", "region_registry",
            "region_totals", "evidence_registry", "gates", "matrix"}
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
                   "mapa real do mt6899", "enderecos reais do rodin",
                   "regiao conferida no rodin")
PRIVATE_RE = re.compile(
    r"(\b\d{1,3}(?:\.\d{1,3}){3}\b|/ho" r"me/|BEGIN [A-Z ]*PRIVATE KEY|"
    r"\b(?:token|secret|password|senha)\s*[:=])", re.IGNORECASE)
SHA_RE = re.compile(r"^[0-9a-f]{64}$")


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def region_totals(regions):
    """Totais recomputados: contagem, soma de tamanhos, span (KiB)."""
    mapped = [r for r in regions if r.get("mapped") is True
              and _is_int(r.get("offset_kib"))
              and _is_int(r.get("size_kib"))]
    if not mapped:
        return {"mapped_count": 0, "total_kib": 0, "span_kib": 0}
    start = min(r["offset_kib"] for r in mapped)
    end = max(r["offset_kib"] + r["size_kib"] for r in mapped)
    return {"mapped_count": len(mapped),
            "total_kib": sum(r["size_kib"] for r in mapped),
            "span_kib": end - start}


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

    # ---- regioes: conjunto/ordem canonicos, geometria recomputada
    regions = {}
    reg = m["region_registry"]
    if not isinstance(reg, list):
        err("E_REGION_TYPE", repr(reg)[:80])
        reg = []
    ids = []
    for r in reg:
        if not isinstance(r, dict) or set(r) != REGION_KEYS:
            err("E_REGION_KEYS", repr(r)[:80])
            continue
        ids.append(r["id"])
        regions[r["id"]] = r
        if r["id"] not in REGION_OWNER:
            continue  # conjunto errado cai em E_REGION_SET abaixo
        if r["owner"] != REGION_OWNER[r["id"]]:
            err("E_REGION_OWNER", f"{r['id']}:{r['owner']!r}")
        if not isinstance(r["mapped"], bool):
            err("E_REGION_TYPE", f"{r['id']}:mapped={r['mapped']!r}")
            continue
        if not isinstance(r["writable_pre_kernel"], bool):
            err("E_REGION_TYPE",
                f"{r['id']}:writable={r['writable_pre_kernel']!r}")
        elif r["writable_pre_kernel"] and not REGION_WRITABLE_ALLOWED[r["id"]]:
            err("E_REGION_WRITABLE", r["id"])
        for field in ("offset_kib", "size_kib", "align_kib"):
            if not _is_int(r[field]):
                err("E_REGION_GEOMETRY", f"{r['id']}:{field}={r[field]!r}")
        if not all(_is_int(r[f]) for f in
                   ("offset_kib", "size_kib", "align_kib")):
            continue
        if r["mapped"]:
            if r["offset_kib"] < 0 or r["size_kib"] <= 0:
                err("E_REGION_GEOMETRY",
                    f"{r['id']}:offset={r['offset_kib']} size={r['size_kib']}")
            if r["align_kib"] not in ALIGN_ALLOWED_KIB:
                err("E_REGION_ALIGN", f"{r['id']}:align={r['align_kib']}")
            elif r["offset_kib"] % r["align_kib"] != 0:
                err("E_REGION_ALIGN",
                    f"{r['id']}:offset {r['offset_kib']} % {r['align_kib']}")
            if r["size_kib"] > REGION_CAP_KIB[r["id"]]:
                err("E_REGION_SIZE_CAP",
                    f"{r['id']}:{r['size_kib']}>{REGION_CAP_KIB[r['id']]}")
        elif (r["offset_kib"] != 0 or r["size_kib"] != 0
              or r["align_kib"] != 0 or r["writable_pre_kernel"] is not False):
            err("E_REGION_UNMAPPED_DIRTY", r["id"])
    if ids != REGION_IDS:
        err("E_REGION_SET", repr(ids))
    if len(set(ids)) != len(ids):
        err("E_REGION_DUP", repr(ids))

    ordered = [regions[i] for i in REGION_IDS if i in regions]
    mapped = [r for r in ordered if r.get("mapped") is True
              and _is_int(r.get("offset_kib"))
              and _is_int(r.get("size_kib")) and r["size_kib"] > 0]
    # ordem de layout: offsets estritamente crescentes na ordem canonica
    offsets = [r["offset_kib"] for r in mapped]
    if offsets != sorted(offsets) or len(set(offsets)) != len(offsets):
        err("E_REGION_ORDER", repr(offsets))
    # overlap e guard entre vizinhos ordenados por offset
    by_offset = sorted(mapped, key=lambda r: r["offset_kib"])
    for prev, cur in zip(by_offset, by_offset[1:]):
        prev_end = prev["offset_kib"] + prev["size_kib"]
        if cur["offset_kib"] < prev_end:
            err("E_REGION_OVERLAP",
                f"{prev['id']}[{prev['offset_kib']},{prev_end}) x "
                f"{cur['id']}@{cur['offset_kib']}")
        elif cur["offset_kib"] - prev_end < GUARD_MIN_KIB:
            err("E_REGION_GUARD",
                f"{prev['id']}->{cur['id']}:gap="
                f"{cur['offset_kib'] - prev_end}<{GUARD_MIN_KIB}")
    expected_totals = region_totals(ordered)
    totals = m["region_totals"]
    if not isinstance(totals, dict) or set(totals) != TOTALS_KEYS:
        err("E_REGION_TOTALS_KEYS", repr(totals)[:80])
    elif totals != expected_totals:
        err("E_REGION_TOTALS",
            f"declarado={totals!r} recomputado={expected_totals!r}")
    if expected_totals["total_kib"] > TOTAL_CAP_KIB:
        err("E_REGION_TOTAL_CAP",
            f"{expected_totals['total_kib']}>{TOTAL_CAP_KIB}")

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
            ids_ev = c["evidence_ids"]
            if not isinstance(ids_ev, list) or any(
                    not isinstance(i, str) for i in ids_ev):
                err("E_EVIDENCE_IDS", cid)
                continue
            if len(set(ids_ev)) != len(ids_ev):
                err("E_DUP_EVIDENCE_REF", cid)
            evs = []
            for eid in ids_ev:
                if eid not in registry:
                    err("E_EVIDENCE_UNKNOWN", f"{cid}:{eid}")
                else:
                    evs.append(registry[eid])
                    kinds_used.add(registry[eid]["kind"])
                    owner = evidence_owner.setdefault(eid, cid)
                    if owner != cid:
                        err("E_EVIDENCE_REUSE", f"{eid}:{owner}+{cid}")
            if not c["satisfied"]:
                if ids_ev:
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
        print("uso: boot6_checker.py <manifest.json>", file=sys.stderr)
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
