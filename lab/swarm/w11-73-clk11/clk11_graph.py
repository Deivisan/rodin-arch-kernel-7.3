"""clk11 graph helpers: parent/mux design topology, rates always null.

Offline design model only. No hardware, no /sys, no rate claims:
every rate field in the bundle must be null (unknown / not asserted),
so this module reasons purely about topology (parents, selector
codes, depth, fanout, criticality, freeze state).
"""
from __future__ import annotations


def selected_parents(clocks):
    """name -> selected parent name or None (source)."""
    return {c["name"]: c["parent"] for c in clocks}


def find_cycle(parents_map):
    """Return a cycle (list of names) in selected-parent map, or None."""
    WHITE, GRAY, BLACK = 0, 1, 2
    color = {n: WHITE for n in parents_map}
    stack = []

    def dfs(node):
        color[node] = GRAY
        stack.append(node)
        parent = parents_map.get(node)
        if parent is not None and parent in parents_map:
            if color[parent] == GRAY:
                return stack[stack.index(parent):] + [parent]
            if color[parent] == WHITE:
                found = dfs(parent)
                if found:
                    return found
        stack.pop()
        color[node] = BLACK
        return None

    for name in parents_map:
        if color[name] == WHITE:
            found = dfs(name)
            if found:
                return found
    return None


def descendants(name, clocks):
    """All clocks that can reach `name` via any declared parent option.

    Option-graph descendants: if a mux lists one of these as a parent
    option, selecting it would close a cycle, so the design itself is
    invalid even while another parent is selected.
    """
    children = {}
    for c in clocks:
        for p in c["parents"]:
            children.setdefault(p, []).append(c["name"])
    seen, queue = set(), list(children.get(name, []))
    while queue:
        cur = queue.pop()
        if cur in seen:
            continue
        seen.add(cur)
        queue.extend(children.get(cur, []))
    return seen


def depths(parents_map):
    """Depth per clock via selected parents (source = 0). Acyclic assumed."""
    memo = {}

    def depth(node, guard):
        if node in memo:
            return memo[node]
        parent = parents_map.get(node)
        if parent is None or node in guard:
            memo[node] = 0
            return 0
        memo[node] = depth(parent, guard | {node}) + 1
        return memo[node]

    return {n: depth(n, set()) for n in parents_map}


def fanouts(parents_map):
    """Selected-children count per clock."""
    out = {n: 0 for n in parents_map}
    for parent in parents_map.values():
        if parent in out:
            out[parent] += 1
    return out


def chain_to_source(name, parents_map):
    """Selected-parent chain from name up to (and including) the source."""
    chain, seen, cur = [], set(), name
    while cur is not None and cur not in seen:
        chain.append(cur)
        seen.add(cur)
        cur = parents_map.get(cur)
    return chain
