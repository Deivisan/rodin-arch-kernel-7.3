"""placar8: cadeia de custodia (hash-chain) dos snapshots do placar 7.3.

Eixo novo vs placares anteriores (pin w1, ledger w3, formato de evidencia
placar2, intake credito-0 placar4/6/7/fx8, representacao w5): nenhum deles
impede REESCRITA RETROATIVA -- trocar um snapshot antigo mantendo o numero
final pinado. Aqui cada snapshot e um elo: prev_sha256 = sha256 do elo
anterior canonico. Adulterar, reordenar, pular, bifurcar ou inserir elo
retroativo quebra a cadeia (fail-closed).

Placar pinado: 28,42% offline = 54/190, HW 0/190, NAO-FLASHABLE,
authorizes=false. Delta so com prova (evidencia rc=0 + sha256 completo +
ref relativa); esta lane traz delta 0 -- nenhuma prova nova.
"""
import hashlib
import json
import re
from fractions import Fraction

KERNEL = "7.3"
VERDICT = "NAO-FLASHABLE"
DENOMINATOR = 190
BASELINE_CELLS = 54
HW_CELLS = 0
GENESIS_PREV = "0" * 64
SCHEMA = "placar8-hashchain-v1"
LANE_RE = re.compile(r"^w[0-9]+-73-placar[0-9]*$")
SHA_RE = re.compile(r"^[0-9a-f]{64}$")

MANIFEST_KEYS = {"schema", "kernel", "verdict", "authorizes", "denominator",
                 "offline_cells", "hw_cells", "pct_x100", "links"}
LINK_KEYS = {"seq", "lane", "kernel", "verdict", "authorizes", "denominator",
             "offline_cells", "hw_cells", "pct_x100", "delta_cells",
             "evidence", "prev_sha256"}
EVIDENCE_KEYS = {"ref", "rc", "sha256"}


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def pct_x100(cells, denominator=DENOMINATOR):
    """Percentual x100 (2842 == 28,42%), half-up exato via Fraction."""
    exact = Fraction(10000 * cells, denominator)
    floor = exact.numerator // exact.denominator
    return floor + (1 if exact - floor >= Fraction(1, 2) else 0)


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True)


def link_hash(link):
    return hashlib.sha256(canonical(link).encode("utf-8")).hexdigest()


def make_link(seq, lane, offline_cells, delta_cells, evidence, prev_sha256):
    return {
        "seq": seq, "lane": lane, "kernel": KERNEL, "verdict": VERDICT,
        "authorizes": False, "denominator": DENOMINATOR,
        "offline_cells": offline_cells, "hw_cells": HW_CELLS,
        "pct_x100": pct_x100(offline_cells), "delta_cells": delta_cells,
        "evidence": evidence, "prev_sha256": prev_sha256,
    }


def build_chain(specs):
    """specs: [(lane, delta_cells, evidence)] a partir da baseline pinada."""
    links, cells, prev = [], BASELINE_CELLS, GENESIS_PREV
    for seq, (lane, delta, evidence) in enumerate(specs):
        if seq:
            cells += delta
        link = make_link(seq, lane, cells, delta if seq else 0, evidence, prev)
        links.append(link)
        prev = link_hash(link)
    return links


def _check_evidence(ev, errs, where):
    if not isinstance(ev, dict) or set(ev) != EVIDENCE_KEYS:
        errs.append(f"{where}: evidencia chaves exatas ref/rc/sha256")
        return
    ref, rc, sha = ev["ref"], ev["rc"], ev["sha256"]
    if (not isinstance(ref, str) or not ref or ref.startswith("/")
            or ".." in ref.split("/") or "://" in ref):
        errs.append(f"{where}: ref deve ser relativa sem .. nem URL")
    if not _is_int(rc) or rc != 0:
        errs.append(f"{where}: rc deve ser int 0")
    if not isinstance(sha, str) or not SHA_RE.match(sha):
        errs.append(f"{where}: sha256 completo hex minusculo exigido")


def check_manifest(m):
    """Retorna lista de erros; [] == PASS. Fail-closed em tudo."""
    errs = []
    if not isinstance(m, dict):
        return ["manifest nao e objeto"]
    if set(m) != MANIFEST_KEYS:
        errs.append(f"chaves do manifest != {sorted(MANIFEST_KEYS)}")
        return errs
    if m["schema"] != SCHEMA:
        errs.append("schema divergente")
    if m["kernel"] != KERNEL:
        errs.append("kernel != 7.3")
    if m["verdict"] != VERDICT:
        errs.append("verdict != NAO-FLASHABLE")
    if m["authorizes"] is not False:
        errs.append("authorizes deve ser false (bool estrito)")
    if not _is_int(m["denominator"]) or m["denominator"] != DENOMINATOR:
        errs.append("denominator pinado 190")
    if not _is_int(m["hw_cells"]) or m["hw_cells"] != HW_CELLS:
        errs.append("hw_cells pinado 0 (HW=0)")
    if not _is_int(m["offline_cells"]) or not 0 <= m["offline_cells"] <= DENOMINATOR:
        errs.append("offline_cells int em [0,190]")
    elif not _is_int(m["pct_x100"]) or m["pct_x100"] != pct_x100(m["offline_cells"]):
        errs.append("pct_x100 nao recomputa (half-up exato)")

    links = m["links"]
    if not isinstance(links, list) or not links:
        errs.append("links: lista nao-vazia exigida")
        return errs
    seen_lanes, seen_prev = set(), set()
    prev_link = None
    for i, link in enumerate(links):
        where = f"link[{i}]"
        if not isinstance(link, dict) or set(link) != LINK_KEYS:
            errs.append(f"{where}: chaves exatas do elo")
            continue
        if not _is_int(link["seq"]) or link["seq"] != i:
            errs.append(f"{where}: seq deve ser {i} (sem gap/reordenacao)")
        lane = link["lane"]
        if not isinstance(lane, str) or not LANE_RE.match(lane):
            errs.append(f"{where}: lane fora do padrao w<N>-73-placar<N>")
        elif lane in seen_lanes:
            errs.append(f"{where}: lane duplicada {lane}")
        seen_lanes.add(lane if isinstance(lane, str) else repr(lane))
        if link["kernel"] != KERNEL or link["verdict"] != VERDICT:
            errs.append(f"{where}: kernel/verdict divergente")
        if link["authorizes"] is not False:
            errs.append(f"{where}: authorizes deve ser false")
        if not _is_int(link["denominator"]) or link["denominator"] != DENOMINATOR:
            errs.append(f"{where}: denominator pinado 190")
        if not _is_int(link["hw_cells"]) or link["hw_cells"] != HW_CELLS:
            errs.append(f"{where}: hw_cells pinado 0")
        cells_ok = _is_int(link["offline_cells"]) and 0 <= link["offline_cells"] <= DENOMINATOR
        if not cells_ok:
            errs.append(f"{where}: offline_cells int em [0,190]")
        elif not _is_int(link["pct_x100"]) or link["pct_x100"] != pct_x100(link["offline_cells"]):
            errs.append(f"{where}: pct_x100 nao recomputa")
        if not _is_int(link["delta_cells"]):
            errs.append(f"{where}: delta_cells int estrito (bool nao passa)")
        # --- cadeia ---
        prev = link["prev_sha256"]
        if not isinstance(prev, str) or not SHA_RE.match(prev):
            errs.append(f"{where}: prev_sha256 completo exigido")
        elif prev in seen_prev:
            errs.append(f"{where}: bifurcacao (prev repetido)")
        seen_prev.add(prev if isinstance(prev, str) else repr(prev))
        if i == 0:
            if prev != GENESIS_PREV:
                errs.append("genesis: prev deve ser zeros")
            if link["offline_cells"] != BASELINE_CELLS or link["delta_cells"] != 0:
                errs.append("genesis: baseline pinada 54/190 delta 0")
            if link["evidence"] is not None:
                errs.append("genesis: evidence deve ser null")
        else:
            if prev_link is not None and prev != link_hash(prev_link):
                errs.append(f"{where}: prev_sha256 != hash do elo anterior "
                            "(reescrita/reordenacao/insercao retroativa)")
            if (cells_ok and _is_int(link["delta_cells"])
                    and isinstance(prev_link, dict)
                    and _is_int(prev_link.get("offline_cells"))
                    and link["offline_cells"]
                    != prev_link["offline_cells"] + link["delta_cells"]):
                errs.append(f"{where}: offline != anterior + delta")
        # --- delta so com prova ---
        if _is_int(link["delta_cells"]) and link["delta_cells"] != 0:
            if link["evidence"] is None:
                errs.append(f"{where}: delta sem prova (evidence null)")
            else:
                _check_evidence(link["evidence"], errs, where)
        elif link["evidence"] is not None and i != 0:
            errs.append(f"{where}: evidence sem delta (prova orfa)")
        prev_link = link
    head = links[-1]
    if isinstance(head, dict):
        if head.get("offline_cells") != m["offline_cells"]:
            errs.append("head da cadeia != offline_cells do manifest")
        if head.get("pct_x100") != m["pct_x100"]:
            errs.append("head da cadeia != pct_x100 do manifest")
    return errs
