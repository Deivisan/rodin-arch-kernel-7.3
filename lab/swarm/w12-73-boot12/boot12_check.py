"""Checker fail-closed do desenho da boot chain (w12-73-boot12).

Erro (manifesto mentindo) != desenho honesto. Gates G0-G5 fechados:
qualquer gate != closed e E_GATE_NOT_CLOSED. Sem push/flash/reboot.
"""
import json, re, sys
from boot12_model import (SCHEMA, LANE, TARGET, STOP, PRIOR_LAYERS,
    CHAIN_ORDER, NODE_IDS, NODE_GATE, EDGES, GATE_CATALOG,
    WRITE_TOKENS, HW_CLAIM_TOKENS)
from boot12_graph import fingerprint, drawing_lines, has_cycle

TOP_KEYS = {"schema", "lane", "target", "flashable", "authorizes",
            "hw_proof", "stop", "prior_layers", "chain_order", "gates",
            "nodes", "edges", "drawing", "totals", "note"}
SHA = re.compile(r"^[0-9a-f]{64}$")


def check(m):
    e = []
    if not isinstance(m, dict):
        return ["E_TYPE"]
    if set(m) != TOP_KEYS:
        e.append("E_KEYS")
    if m.get("schema") != SCHEMA: e.append("E_SCHEMA")
    if m.get("lane") != LANE: e.append("E_LANE")
    if m.get("target") != TARGET: e.append("E_TARGET")
    if m.get("flashable") is not False: e.append("E_FLASHABLE")
    if m.get("authorizes") is not False: e.append("E_AUTHORIZES")
    if m.get("hw_proof") != 0 or isinstance(m.get("hw_proof"), bool):
        e.append("E_HW_PROOF")
    if m.get("stop") != STOP: e.append("E_STOP")
    if m.get("prior_layers") != PRIOR_LAYERS: e.append("E_PRIOR_LAYERS")
    if m.get("chain_order") != CHAIN_ORDER: e.append("E_CHAIN_ORDER")
    note = m.get("note", "")
    if not isinstance(note, str):
        e.append("E_NOTE_TYPE"); note = ""
    low = note.lower()
    if any(t in low for t in WRITE_TOKENS): e.append("E_WRITE_TOKEN")
    if any(t in low for t in HW_CLAIM_TOKENS): e.append("E_HW_CLAIM")
    if re.search(r"\b\d{1,3}(\.\d{1,3}){3}\b|/home/", note):
        e.append("E_PRIVATE")

    gates = m.get("gates")
    if not isinstance(gates, list) or [g.get("id") for g in gates
                                      if isinstance(g, dict)] != CHAIN_ORDER \
            or len(gates or []) != 6:
        e.append("E_GATE_SET"); gates = gates if isinstance(gates, list) else []
    for g in gates:
        if not isinstance(g, dict) or set(g) != {"id", "state", "criteria", "blockers"}:
            e.append("E_GATE_KEYS"); continue
        if g["state"] != "closed":
            e.append("E_GATE_NOT_CLOSED")
        crit, block = GATE_CATALOG.get(g["id"], ([], []))
        if g["criteria"] != crit: e.append("E_GATE_CRITERIA")
        if g["blockers"] != block or not g["blockers"]:
            e.append("E_GATE_BLOCKERS")

    nodes = m.get("nodes")
    if not isinstance(nodes, list) or [n.get("id") for n in nodes
                                      if isinstance(n, dict)] != NODE_IDS \
            or len(nodes or []) != len(NODE_IDS):
        e.append("E_NODE_SET"); nodes = nodes if isinstance(nodes, list) else []
    if len({n.get("id") for n in nodes if isinstance(n, dict)}) != len(nodes):
        e.append("E_NODE_DUP")
    for n in nodes:
        if not isinstance(n, dict) or set(n) != {"id", "gate", "drawn"}:
            e.append("E_NODE_KEYS"); continue
        if NODE_GATE.get(n["id"]) != n["gate"]: e.append("E_NODE_GATE")
        if n["drawn"] is not True: e.append("E_NODE_UNDRAWN")

    edges = m.get("edges")
    triples = []
    if not isinstance(edges, list):
        e.append("E_EDGE_SET"); edges = []
    for ed in edges:
        if not isinstance(ed, dict) or set(ed) != {"src", "dst", "via_gate"}:
            e.append("E_EDGE_KEYS"); continue
        triples.append((ed["src"], ed["dst"], ed["via_gate"]))
    if len(set(triples)) != len(triples): e.append("E_EDGE_DUP")
    for s, d, g in triples:
        if s not in NODE_GATE or d not in NODE_GATE:
            e.append("E_EDGE_ORPHAN"); continue
        if s == d: e.append("E_EDGE_SELF")
        elif NODE_IDS.index(d) < NODE_IDS.index(s): e.append("E_EDGE_REVERSE")
        elif NODE_IDS.index(d) - NODE_IDS.index(s) > 1:
            e.append("E_EDGE_BYPASS")  # atalho pula gate: proibido no desenho
        if g != NODE_GATE[d]: e.append("E_EDGE_GATE")
    if triples != EDGES: e.append("E_EDGE_SET")
    if has_cycle(triples): e.append("E_CYCLE")
    reached = {NODE_IDS[0]} | {d for _, d, _ in triples}
    if reached != set(NODE_IDS): e.append("E_UNREACHABLE")

    dr = m.get("drawing")
    if not isinstance(dr, dict) or set(dr) != {"format", "lines", "fingerprint"}:
        e.append("E_DRAWING_KEYS")
    else:
        if dr["format"] != "ascii": e.append("E_DRAWING_FORMAT")
        if dr["lines"] != drawing_lines(): e.append("E_DRAWING_LINES")
        fp = fingerprint(EDGES)
        if dr["fingerprint"] != fp or not SHA.match(str(dr["fingerprint"])):
            e.append("E_DRAWING_FINGERPRINT")

    totals = m.get("totals")
    want = {"node_count": len(NODE_IDS), "edge_count": len(EDGES),
            "closed_gates": 6, "open_gates": 0}
    if totals != want: e.append("E_TOTALS")
    return sorted(set(e))


def main(argv):
    bad = 0
    for path in argv[1:]:
        with open(path) as f:
            errs = check(json.load(f))
        print(path, "OK desenho, G0-G5 fechados" if not errs else errs)
        bad += bool(errs)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
