"""Grafo/desenho recomputados: fingerprint e desenho ASCII canonicos."""
import hashlib
from boot12_model import NODE_IDS, NODE_GATE, EDGES


def fingerprint(edges):
    body = ";".join(f"{s}->{d}@{g}" for s, d, g in edges)
    return hashlib.sha256(body.encode()).hexdigest() if body else ""


def drawing_lines():
    lines = []
    for i, n in enumerate(NODE_IDS):
        lines.append(f"[{NODE_GATE[n]} closed] {n}")
        if i < len(EDGES):
            s, d, g = EDGES[i]
            lines.append(f"  | via {g} (closed, no bypass)")
            lines.append("  v")
    return lines


def has_cycle(edges):
    adj = {}
    for s, d, _ in edges:
        adj.setdefault(s, []).append(d)
    state = {}

    def visit(u):
        state[u] = 1
        for v in adj.get(u, []):
            if state.get(v) == 1 or (state.get(v, 0) == 0 and visit(v)):
                return True
        state[u] = 2
        return False

    return any(state.get(n, 0) == 0 and visit(n) for n in list(adj))
