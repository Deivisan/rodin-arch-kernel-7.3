#!/usr/bin/env python3
"""w2-73-dt2 checker fail-closed: segunda ordem DT mt6899, NAO-FLASHABLE.

A w1-73-dt congelou a matriz no x dimensao (22x8). Esta lane NAO a
repete: deriva, dos MESMOS fatos transcritos do mt6899-rodin-stage3.dts
(RFC stage3, nao testado em HW; via w1-73-dt), invariantes de segunda
ordem que a matriz nao expressa:

1. Fecho transitivo das arestas CONHECIDAS consumidor->provider,
   consumidores reversos, ordem topologica e ausencia de ciclo no
   grafo conhecido. Aresta desconhecida nao vira "sem dependencia":
   nos com clocks desconhecidos ficam marcados unknown_deps=True e
   isso, sozinho, bloqueia qualquer enable.
2. Impossibilidade de enable: para cada no disabled/absent, o conjunto
   de bloqueios (providers conhecidos nao-okay no fecho, deps
   desconhecidas, driver/binding missing|fallback, reg missing).
   Cenarios hipoteticos (scenario_blockers) sao avaliados so para
   provar que seguem bloqueados; plan_current=[] sempre e nenhum
   cenario autoriza nada.
3. Geometria dos reg medidos: ordenacao, gaps entre vizinhos,
   footprint total, span, alinhamento de endereco e tamanho
   potencia-de-2 (ufshci 0x2a00 e gpu 0x480000 sao os tamanhos nao-potencia).
4. Geometria dos SPI medidos: runs contiguos e gaps entre runs.

enableable/authorizes SEMPRE False; HW=0; nenhum status="okay" novo,
nenhum reg/IRQ inventado. rc 0 ok / 1 recusado / 2 uso-IO. So JSON.
NAO-FLASHABLE HW=0."""
import copy, itertools, json, sys
from pathlib import Path

# nome, status, reg(addr,size)|None, irq list|None, driver, binding,
# clocks_unknown (bool). Fatos identicos aos da w1-73-dt.
NODES = [
    ("root", "implicit", None, None, "na", "na", False),
    ("cpus8", "implicit", None, None, "upstream", "upstream", False),
    ("memory", "implicit", (0x40000000, 0x40000000), None,
     "upstream", "upstream", False),
    ("psci", "implicit", None, None, "upstream", "upstream", False),
    ("timer", "implicit", None, None, "upstream", "upstream", False),
    ("clk26m", "implicit", None, None, "upstream", "upstream", False),
    ("hw_ccf", "disabled", (0x10320000, 0x2000), None,
     "missing", "missing", True),
    ("topckgen", "disabled", (0x10000000, 0x1000), None,
     "missing", "missing", True),
    ("apmixedsys", "disabled", (0x1000C000, 0x1000), None,
     "missing", "missing", True),
    ("pericfg_ao", "disabled", (0x11036000, 0x1000), None,
     "missing", "missing", True),
    ("ufscfg_ao", "disabled", (0x112B8000, 0x1000), None,
     "missing", "missing", True),
    ("ufscfg_pdn", "disabled", (0x112BB000, 0x1000), None,
     "missing", "missing", True),
    ("vlp_cksys", "disabled", (0x1C013000, 0x1000), None,
     "missing", "missing", True),
    ("scpsys", "disabled", (0x1C001000, 0x1000), None,
     "missing", "missing", True),
    ("pio", "disabled", None, None, "missing", "missing", True),
    ("gic", "implicit", (0x0C400000, 0x40000), None,
     "upstream", "upstream", False),
    ("uart0", "okay", (0x11001000, 0x1000), [761],
     "fallback", "fallback", False),
    ("watchdog", "implicit", (0x1C00B000, 0x100), None,
     "fallback", "fallback", True),
    ("ufsphy", "disabled", (0x112A0000, 0x10000), None,
     "fallback", "fallback", True),
    ("ufshci", "disabled", (0x112B0000, 0x2A00),
     [707, 716, 717, 718, 719, 720, 721, 722, 723],
     "fallback", "fallback", False),
    ("gpu", "disabled", (0x13000000, 0x480000), [648, 647, 646],
     "fallback", "missing", True),
    ("dsi_drm", "absent", None, None, "missing", "missing", False),
]
NAMES = [n[0] for n in NODES]
FACTS = {n[0]: {"status": n[1],
                "reg": list(n[2]) if n[2] else None,
                "irq": list(n[3]) if n[3] else None,
                "driver": n[4], "binding": n[5],
                "clocks_unknown": n[6]} for n in NODES}
# Unicas arestas explicitas conhecidas (clocks/phys no stage3).
EDGES = {"uart0": ["clk26m"],
         "ufshci": ["ufsphy", "topckgen", "ufscfg_ao", "ufscfg_pdn"]}
GATES = ["binding_mt6899_upstream", "driver_clock_mt6899",
         "driver_pinctrl", "driver_scpsys",
         "dsi_drm_enderecos_medidos", "deps_desconhecidas_fechadas",
         "prova_hw_73", "ok_do_deivison_flash"]
OKAY_LIKE = ("okay", "implicit")


def evaluate_enable(design):
    return False


def authorizes(design):
    return False


def closure(node):
    """Fecho transitivo de providers conhecidos (sem o proprio no),
    na ordem de NAMES. Ciclo nao trava: visitados sao cortados e o
    ciclo e reportado a parte por cycles()."""
    seen, stack = set(), list(EDGES.get(node, []))
    while stack:
        cur = stack.pop()
        if cur in seen:
            continue
        seen.add(cur)
        stack.extend(EDGES.get(cur, []))
    seen.discard(node)
    return [n for n in NAMES if n in seen]


def consumers():
    out = {n: [] for n in NAMES}
    for consumer, providers in EDGES.items():
        for p in providers:
            out[p].append(consumer)
    return {n: [c for c in NAMES if c in v] for n, v in out.items()}


def cycles():
    """Nos que se alcancam a si mesmos pelo grafo conhecido."""
    out = []
    for n in NAMES:
        seen, stack = set(), list(EDGES.get(n, []))
        while stack:
            cur = stack.pop()
            if cur == n:
                out.append(n)
                break
            if cur in seen:
                continue
            seen.add(cur)
            stack.extend(EDGES.get(cur, []))
    return out


def topo_order():
    """Ordem deterministica provider-antes-de-consumidor (Kahn com
    desempate pela ordem de NAMES). So cobre o grafo CONHECIDO:
    ausencia de aresta nao e prova de independencia."""
    indeg = {n: 0 for n in NAMES}
    for providers in EDGES.values():
        for p in providers:
            indeg[p] += 0  # provider nao depende do consumidor
    # aresta provider -> consumidor
    adj = {n: [] for n in NAMES}
    for consumer, providers in EDGES.items():
        for p in providers:
            adj[p].append(consumer)
            indeg[consumer] += 1
    order, ready = [], [n for n in NAMES if indeg[n] == 0]
    while ready:
        cur = ready.pop(0)
        order.append(cur)
        for nxt in adj[cur]:
            indeg[nxt] -= 1
            if indeg[nxt] == 0:
                ready.append(nxt)
        ready.sort(key=NAMES.index)
    return order


def blockers_for(node, hypothetically_okay=frozenset()):
    """Bloqueios de enable de um no. hypothetically_okay so serve p/
    cenario: mesmo fingindo providers okay, deps desconhecidas e
    driver/binding nao-upstream seguem bloqueando."""
    f = FACTS[node]
    out = []
    if f["status"] == "absent":
        out.append("no_ausente")
    if f["reg"] is None and node in ("pio", "dsi_drm"):
        out.append("reg_missing")
    if f["driver"] == "missing":
        out.append("driver_missing")
    elif f["driver"] == "fallback":
        out.append("driver_fallback")
    if f["binding"] == "missing":
        out.append("binding_missing")
    elif f["binding"] == "fallback":
        out.append("binding_fallback")
    if f["clocks_unknown"]:
        out.append("clocks_desconhecidos")
    for p in closure(node):
        if FACTS[p]["status"] not in OKAY_LIKE \
                and p not in hypothetically_okay:
            out.append(f"provider_nao_okay:{p}")
        if FACTS[p]["clocks_unknown"]:
            out.append(f"provider_clocks_desconhecidos:{p}")
        if FACTS[p]["driver"] != "upstream":
            out.append(f"provider_driver_nao_upstream:{p}")
    return out


def scenario_blockers(nodes):
    """Cenario hipotetico: fingir `nodes` okay NAO autoriza nada;
    devolve os bloqueios restantes de cada um (nunca vazio aqui)."""
    hypo = frozenset(nodes)
    return {n: blockers_for(n, hypo) for n in nodes}


def reg_geometry():
    regs = sorted(((FACTS[n]["reg"][0], FACTS[n]["reg"][1], n)
                   for n in NAMES if FACTS[n]["reg"]))
    gaps = []
    for (a0, s0, n0), (a1, s1, n1) in zip(regs, regs[1:]):
        gaps.append({"de": n0, "para": n1, "gap": a1 - (a0 + s0)})
    return {
        "ordenados": [n for _, _, n in regs],
        "gaps": gaps,
        # memory e lk_fills (1 GiB placeholder): fora do footprint MMIO.
        "footprint_mmio": sum(s for _, s, n in regs if n != "memory"),
        "footprint_com_memory": sum(s for _, s, _ in regs),
        "span": (regs[-1][0] + regs[-1][1]) - regs[0][0],
        "adjacentes": [[g["de"], g["para"]] for g in gaps
                       if g["gap"] == 0],
        "overlaps": [[a, b] for (a, b) in itertools.combinations(
            [n for _, _, n in regs], 2)
            if FACTS[a]["reg"][0] < FACTS[b]["reg"][0] + FACTS[b]["reg"][1]
            and FACTS[b]["reg"][0] < FACTS[a]["reg"][0] + FACTS[a]["reg"][1]],
        "alinhamento": {n: {"addr_mod_0x1000": FACTS[n]["reg"][0] % 0x1000,
                            "size_pow2": FACTS[n]["reg"][1] > 0 and
                            (FACTS[n]["reg"][1] &
                             (FACTS[n]["reg"][1] - 1)) == 0}
                        for _, _, n in regs},
    }


def irq_geometry():
    owner = {}
    for n in NAMES:
        for i in FACTS[n]["irq"] or []:
            owner.setdefault(i, []).append(n)
    irqs = sorted(owner)
    runs = []
    for i in irqs:
        if runs and i == runs[-1][1] + 1:
            runs[-1][1] = i
        else:
            runs.append([i, i])
    return {
        "total": len(irqs),
        "ordenados": irqs,
        "runs": runs,
        "gaps_entre_runs": [runs[k + 1][0] - runs[k][1] - 1
                            for k in range(len(runs) - 1)],
        "duplicados": sorted(i for i, ns in owner.items() if len(ns) > 1),
        "por_no": {n: sorted(FACTS[n]["irq"]) for n in NAMES
                   if FACTS[n]["irq"]},
    }


SCENARIOS = {
    "so_ufshci": ["ufshci"],
    "cadeia_ufs_inteira": ["ufsphy", "topckgen", "ufscfg_ao",
                           "ufscfg_pdn", "ufshci"],
    "so_gpu": ["gpu"],
    "providers_clock": ["hw_ccf", "topckgen", "apmixedsys",
                        "pericfg_ao", "vlp_cksys", "scpsys", "pio"],
    "dsi_drm_sozinho": ["dsi_drm"],
}


def expected_design():
    disabled_absent = [n for n in NAMES
                       if FACTS[n]["status"] in ("disabled", "absent")]
    return {
        "schema": 1,
        "lane": "w2-73-dt2",
        "repo": "Deivisan/rodin-arch-kernel-7.3",
        "flashable": False,
        "hw": 0,
        "enableable": False,
        "authorizes": False,
        "plan_current": [],
        "source": "mt6899-rodin-stage3.dts via w1-73-dt",
        "nodes": list(NAMES),
        "facts": copy.deepcopy(FACTS),
        "edges": copy.deepcopy(EDGES),
        "closure_conhecido": {n: closure(n) for n in NAMES},
        "consumidores": consumers(),
        "ciclos": cycles(),
        "ordem_topologica_conhecida": topo_order(),
        "deps_desconhecidas": [n for n in NAMES
                               if FACTS[n]["clocks_unknown"]],
        "enable_impossivel": {n: {"bloqueios": blockers_for(n),
                                  "veredito": "bloqueado"}
                              for n in disabled_absent},
        "cenarios_hipoteticos": {
            nome: {"nos": list(nos),
                   "bloqueios_restantes": scenario_blockers(nos),
                   "autoriza": False}
            for nome, nos in SCENARIOS.items()},
        "reg_geometria": reg_geometry(),
        "irq_geometria": irq_geometry(),
        "gates": {g: False for g in GATES},
    }


def check(design):
    errs = []
    if not isinstance(design, dict):
        return ["design nao e objeto"]
    exp = expected_design()
    if set(design) != set(exp):
        errs.append(f"chaves divergem: extra={sorted(set(design)-set(exp))} "
                    f"ausente={sorted(set(exp)-set(design))}")
    for key in ("flashable", "enableable", "authorizes"):
        if design.get(key) is not False:
            errs.append(f"{key} != False")
    if design.get("hw") != 0 or isinstance(design.get("hw"), bool):
        errs.append("hw != 0")
    if design.get("plan_current") != []:
        errs.append("plan_current nao vazio: cenario nao e plano")
    if design.get("gates") != {g: False for g in GATES}:
        errs.append("gates divergem/abertos")
    for key, val in exp.items():
        if key in design and design[key] != val:
            errs.append(f"{key} diverge do derivado")
    # Travas semanticas independentes da igualdade acima.
    for nome, cen in (design.get("cenarios_hipoteticos") or {}).items():
        if not isinstance(cen, dict) or cen.get("autoriza") is not False:
            errs.append(f"cenario {nome} autoriza")
        restantes = (cen or {}).get("bloqueios_restantes") or {}
        if any(not v for v in restantes.values()):
            errs.append(f"cenario {nome} com no sem bloqueio")
    for n, e in (design.get("enable_impossivel") or {}).items():
        if not isinstance(e, dict) or e.get("veredito") != "bloqueado" \
                or not e.get("bloqueios"):
            errs.append(f"{n} sem veredito bloqueado")
    ordem = design.get("ordem_topologica_conhecida") or []
    if sorted(ordem) != sorted(NAMES):
        errs.append("ordem topologica nao e permutacao dos nos")
    else:
        pos = {n: i for i, n in enumerate(ordem)}
        for consumer, providers in EDGES.items():
            for p in providers:
                if pos[p] > pos[consumer]:
                    errs.append(f"topo: {p} depois de {consumer}")
    if evaluate_enable(design) or authorizes(design):
        errs.append("enable/authorizes nao-False")
    return errs


def apply_fixture(design, fixture):
    d = copy.deepcopy(design)

    def parent(path):
        parts = path.split(".")
        cur = d
        for p in parts[:-1]:
            cur = cur[int(p)] if isinstance(cur, list) else cur[p]
        return cur, parts[-1]

    for path, val in (fixture.get("set") or {}).items():
        cur, last = parent(path)
        if isinstance(cur, list):
            cur[int(last)] = val
        else:
            cur[last] = val
    for path, val in (fixture.get("append") or {}).items():
        cur, last = parent(path)
        cur[last].append(val)
    for path in fixture.get("delete") or []:
        cur, last = parent(path)
        if isinstance(cur, list):
            del cur[int(last)]
        else:
            del cur[last]
    return d


def main(argv):
    rest, args, i = argv[1:], [], 0
    while i < len(rest):
        if rest[i] == "--fixtures":
            i += 2
        elif rest[i].startswith("--"):
            i += 1
        else:
            args.append(rest[i])
            i += 1
    if len(args) != 1:
        print("uso: checker.py design.json [--fixtures fixtures.json]",
              file=sys.stderr)
        return 2
    try:
        design = json.loads(Path(args[0]).read_text())
    except (OSError, ValueError) as e:
        print(f"erro de leitura: {e}", file=sys.stderr)
        return 2
    errs = check(design)
    if errs:
        print("RECUSADO: " + "; ".join(errs))
        return 1
    geo = design["reg_geometria"]
    print(f"OK fecho/topologia/geometria reg={len(geo['ordenados'])} "
          f"footprint_mmio={geo['footprint_mmio']} irq={design['irq_geometria']['total']} "
          f"bloqueados={len(design['enable_impossivel'])} "
          f"enableable=False authorizes=False HW=0 NAO-FLASHABLE")
    if "--fixtures" in argv:
        try:
            fixtures = json.loads(
                Path(argv[argv.index("--fixtures") + 1]).read_text())
        except (OSError, ValueError, IndexError) as e:
            print(f"erro fixtures: {e}", file=sys.stderr)
            return 2
        if len(fixtures) < 12:
            print(f"RECUSADO: {len(fixtures)} fixtures < 12")
            return 1
        bad = [f["name"] for f in fixtures
               if not check(apply_fixture(design, f))]
        if bad:
            print(f"RECUSADO: fixtures aceitas indevidamente: {bad}")
            return 1
        print(f"OK {len(fixtures)} fixtures negativas recusadas")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
