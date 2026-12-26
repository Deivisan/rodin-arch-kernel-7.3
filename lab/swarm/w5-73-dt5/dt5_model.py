"""w5-73-dt5: completamentos das deps desconhecidas e invariancia.

Eixo novo vs w1 (matriz), w2 (grafo/geometria), w3 (mutacao unica de
fato conhecido) e w4 (combinacoes de fixes): aqui o desconhecido e a
ESTRUTURA -- as arestas de clock dos 12 nos com clocks_unknown. Cada
completamento atribui a cada um um subconjunto dos 9 candidatos a
provider (sem auto-aresta): 2^100 mundos consistentes com a evidencia
atual. Pergunta: quais conclusoes valem em TODOS eles (invariantes),
quais sao contingentes, e quanta evidencia falta p/ distinguir.

Monotonicidade: aresta extra p/ provider disabled so ADICIONA
bloqueios (status/clocks/driver do provider); p/ clk26m (implicit,
upstream, clocks conhecidos) adiciona zero. Logo min = completamento
vazio (= os 52 bloqueios da w2), max = completamento cheio, e nenhum
completamento desbloqueia no -- nem o mais favoravel. Contagem
uniforme de completamentos NAO e probabilidade de hardware.
NAO-FLASHABLE, HW=0, authorizes sempre False.
"""
import itertools
from fractions import Fraction
from math import comb

from dt5_facts import (BLOCKED, CANDIDATES, FACTS, GATES, KNOWN_EDGES,
                       NAMES, OKAY_LIKE, REG_MISSING, UNKNOWN)


def potential_edges(node):
    """Arestas possiveis (desconhecidas) de `node`: candidatos != ele."""
    if node not in UNKNOWN:
        return []
    return [c for c in CANDIDATES if c != node]


def base_blockers(node):
    """Bloqueios sem nenhuma aresta desconhecida (= modelo w2)."""
    f, out = FACTS[node], []
    if f["status"] == "absent":
        out.append("no_ausente")
    if node in REG_MISSING:
        out.append("reg_missing")
    if f["driver"] != "upstream":
        out.append("driver_" + f["driver"])
    if f["binding"] != "upstream":
        out.append("binding_" + f["binding"])
    if f["clocks_unknown"]:
        out.append("clocks_desconhecidos")
    for p in KNOWN_EDGES.get(node, []):
        out.extend(provider_blockers(p))
    return out


def provider_blockers(p):
    f, out = FACTS[p], []
    if f["status"] not in OKAY_LIKE:
        out.append(f"provider_nao_okay:{p}")
    if f["clocks_unknown"]:
        out.append(f"provider_clocks_desconhecidos:{p}")
    if f["driver"] != "upstream":
        out.append(f"provider_driver_nao_upstream:{p}")
    return out


def blockers_in(node, extra_edges):
    """Bloqueios de `node` num completamento (arestas extras dele)."""
    out = list(base_blockers(node))
    known = set(KNOWN_EDGES.get(node, []))
    for p in extra_edges:
        if p not in known:  # aresta conhecida nao conta duas vezes
            out.extend(provider_blockers(p))
    return out


def dag_count(n):
    """DAGs rotulados em n nos (inclusao-exclusao sobre fontes)."""
    a = [0] * (n + 1)
    a[0] = 1
    for m in range(1, n + 1):
        a[m] = sum(((-1) ** (k + 1)) * comb(m, k)
                   * (2 ** (k * (m - k))) * a[m - k]
                   for k in range(1, m + 1))
    return a[n]


def build():
    per_node_bits = {n: len(potential_edges(n)) for n in UNKNOWN}
    bits = sum(per_node_bits.values())
    total = 2 ** bits
    # Aciclicidade: so o subgrafo entre os 8 candidatos disabled pode
    # ciclar (clk26m nao tem aresta desconhecida de saida; os 4 nos
    # desconhecidos nao-candidatos nao recebem aresta do modelo).
    disabled_cand = [c for c in CANDIDATES if c != "clk26m"]
    free_bits = bits - len(disabled_cand) * (len(disabled_cand) - 1)
    acyclic = dag_count(len(disabled_cand)) * (2 ** free_bits)
    frac = Fraction(acyclic, total)

    ranges = {}
    for n in BLOCKED:
        lo = len(blockers_in(n, []))
        hi = len(blockers_in(n, potential_edges(n)))
        ranges[n] = [lo, hi]
    closure_range = {n: [0, len(potential_edges(n))] for n in UNKNOWN}
    # Consumidores possiveis de cada candidato: conhecidos + desconhecidos.
    consumer_range = {}
    for c in CANDIDATES:
        known = sum(1 for v in KNOWN_EDGES.values() if c in v)
        possible = sum(1 for n in UNKNOWN if c in potential_edges(n))
        consumer_range[c] = [known, known + possible]

    forbidden = [
        ("completamento_vazio_e_o_real", UNKNOWN),
        ("fracao_aciclica_e_probabilidade_hw", ["ciclo_possivel"]),
        ("desconhecido_e_independente", UNKNOWN),
        ("invariante_e_prova_hw", BLOCKED),
        ("pior_caso_e_previsao", BLOCKED),
        ("melhor_caso_desbloqueia", BLOCKED),
        ("bits_de_incerteza_e_prazo", ["100_bits"]),
        ("candidato_e_provider_real", CANDIDATES),
        ("watchdog_fora_dos_bloqueados_e_seguro", ["watchdog"]),
        ("ufshci_invariante_e_pronto", ["ufshci"]),
        ("resolver_deps_autoriza", UNKNOWN),
        ("zerar_incerteza_e_enable", BLOCKED),
    ]
    return {
        "schema": "w5-73-dt5/1",
        "lane": "w5-73-dt5",
        "kernel": "7.3",
        "soc": "mt6899",
        "device": "rodin",
        "flashable": False,
        "hw": 0,
        "enableable": False,
        "authorizes": False,
        "plan_current": [],
        "facts_summary": {
            "nodes": len(NAMES),
            "blocked": list(BLOCKED),
            "unknown_clock_nodes": list(UNKNOWN),
            "known_edges": sum(len(v) for v in KNOWN_EDGES.values()),
            "candidate_providers": list(CANDIDATES),
        },
        "completions": {
            "per_node_bits": per_node_bits,
            "potential_edges": bits,
            "uncertainty_bits": bits,
            "total": total,
            "acyclic": acyclic,
            "cyclic": total - acyclic,
            "acyclic_fraction": [frac.numerator, frac.denominator],
            "dag8": dag_count(8),
            "empty_completion_blockers":
                sum(len(base_blockers(n)) for n in BLOCKED),
            "full_completion_blockers":
                sum(r[1] for r in ranges.values()),
        },
        "invariants": {
            "blocked_in_all_completions": len(BLOCKED),
            "unblocked_in_some_completion": 0,
            "min_total_blockers": sum(r[0] for r in ranges.values()),
            "max_total_blockers": sum(r[1] for r in ranges.values()),
            "per_node_blocker_range": ranges,
            "ufshci_blockers_exact": ranges["ufshci"][0],
            "prova_hw_73": 0,
            "authorizes_in_all_completions": False,
            "enableable_in_all_completions": False,
        },
        "contingent": {
            "topological_order_guaranteed": False,
            "cycle_possible": acyclic < total,
            "acyclic_possible": acyclic > 0,
            "closure_size_range": closure_range,
            "provider_consumer_range": consumer_range,
            "watchdog_blockers_range":
                [len(blockers_in("watchdog", [])),
                 len(blockers_in("watchdog",
                                 potential_edges("watchdog")))],
        },
        "evidence_needed": {
            "binary_observations_min": bits,
            "clock_properties_to_read": len(UNKNOWN),
            "expanded_candidate_bits": len(UNKNOWN) * (len(NAMES) - 1),
            "expanded_candidate_total_exp": len(UNKNOWN) * (len(NAMES) - 1),
            "invariants_survive_expansion": True,
        },
        "forbidden_inferences": [
            {"id": i, "witnesses": list(w), "open": False}
            for i, w in forbidden],
        "gates": {g: False for g in GATES},
    }
