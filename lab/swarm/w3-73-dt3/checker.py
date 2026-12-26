#!/usr/bin/env python3
"""w3-73-dt3 checker fail-closed: terceira ordem DT mt6899, NAO-FLASHABLE.

A w1-73-dt congelou a matriz no x dimensao (22x8) e a w2-73-dt2 derivou
fecho/topologia/geometria e os 52 bloqueios dos 13 nos disabled/absent.
Esta lane NAO repete nenhuma das duas: dos MESMOS fatos transcritos do
mt6899-rodin-stage3.dts (RFC stage3, nao testado em HW; via w1/w2) deriva
propriedades de SENSIBILIDADE e ESTRUTURA do bloqueio:

1. Mutacao unica: aplicar exatamente UMA correcao hipotetica de fato
   (driver/binding/clocks/reg/presente/status de si ou de provider
   conhecido) a cada no bloqueado -- 65 flips, ganho maximo 1 bloqueio,
   residual minimo global 2, nenhum desbloqueia. Flip de status sozinho
   tem ganho 0: status nao e o bloqueio.
2. Distancia minima (piso, nao suficiencia): correcoes distintas p/ zerar
   os bloqueios do modelo por no (3..14; ufshci=14) e no total (44 fixes
   distintos p/ os 13 nos; 52 bloqueios colapsam por fixes compartilhados
   de provider). k=1 e k=2 nao desbloqueiam ninguem no modelo; k=3 alcanca
   os 10 nos de distancia 3 NO MODELO -- e mesmo zerar tudo NAO autoriza:
   gates de HW/binding/OK seguem fechados, enableable/authorizes=False.
3. Redundancia por categoria: remover inteira qualquer categoria de
   bloqueio (driver/binding/clocks/provider/reg/ausente) deixa residual
   total 39..51 e min residual >=2 -- nenhum no depende de uma so razao.
4. Gargalos compartilhados e alavancagem: frequencia por tipo de bloqueio,
   fixes distintos e alavancagem de um fix (bloqueios removidos somados
   nos 13 nos): maximo 2, so nos 8 fixes driver/clocks dos 4 providers do
   ufshci (contam p/ si e p/ o consumidor); os outros 36 fixes valem 1.
   Nao ha fix magico nem ordem de prioridade derivavel daqui.
5. Classes de equivalencia pela assinatura (status, driver, binding,
   clocks_unknown, tem_reg, tem_irq): 11 classes, a maior com os 8
   providers clock/power identicos na assinatura -- tratar um diferente
   dos outros 7 exige evidencia nova, nao preferencia. 8 singletons.
6. Janelas de endereco (16 MiB / 1 MiB) dos reg MMIO sem memory: onde a
   transcricao se concentra nao e dependencia nem ordem de probe.
7. Inferencias proibidas com testemunhas: adjacencia=>dependencia,
   fallback=>especifico, implicito=>okay provado, reg medido=>driver,
   IRQ medido=>enable, placeholder memory=>RAM, janela=>probe, classe
   igual=>mesmo endereco, distancia 3=>quase pronto, fix compartilhado
   =>prioridade. Todas fechadas; abrir qualquer uma recusa.

enableable/authorizes SEMPRE False; HW=0; nenhum status="okay" novo,
nenhum reg/IRQ inventado, plan_current=[] sempre. rc 0 ok / 1 recusado /
2 uso-IO. So JSON. NAO-FLASHABLE HW=0."""
import collections, copy, functools, json, sys
from pathlib import Path

# nome, status, reg(addr,size)|None, irq list|None, driver, binding,
# clocks_unknown (bool). Fatos identicos aos da w1-73-dt / w2-73-dt2.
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
EDGES = {"uart0": ["clk26m"],
         "ufshci": ["ufsphy", "topckgen", "ufscfg_ao", "ufscfg_pdn"]}
GATES = ["binding_mt6899_upstream", "driver_clock_mt6899",
         "driver_pinctrl", "driver_scpsys",
         "dsi_drm_enderecos_medidos", "deps_desconhecidas_fechadas",
         "prova_hw_73", "ok_do_deivison_flash"]
BLOCKED = [n for n in NAMES if FACTS[n]["status"] in ("disabled", "absent")]
OKAY_LIKE = ("okay", "implicit")


def evaluate_enable(design):
    return False


def authorizes(design):
    return False


def closure(node):
    seen, stack = set(), list(EDGES.get(node, []))
    while stack:
        cur = stack.pop()
        if cur in seen:
            continue
        seen.add(cur)
        stack.extend(EDGES.get(cur, []))
    seen.discard(node)
    return [n for n in NAMES if n in seen]


def fixes_for(node):
    """Correcoes hipoteticas distintas que zeram os bloqueios de `node`
    no modelo: (no, dimensao). Inclui status proprio (ganho 0, p/ provar
    que status sozinho nao e bloqueio nem solucao) so em flips_for."""
    f, out = FACTS[node], []
    if f["status"] == "absent":
        out.append((node, "presente"))
    if f["reg"] is None and node in ("pio", "dsi_drm"):
        out.append((node, "reg"))
    if f["driver"] != "upstream":
        out.append((node, "driver"))
    if f["binding"] != "upstream":
        out.append((node, "binding"))
    if f["clocks_unknown"]:
        out.append((node, "clocks"))
    for p in closure(node):
        if FACTS[p]["status"] not in OKAY_LIKE:
            out.append((p, "status"))
        if FACTS[p]["clocks_unknown"]:
            out.append((p, "clocks"))
        if FACTS[p]["driver"] != "upstream":
            out.append((p, "driver"))
    return out


def blockers_for(node, fixed=frozenset()):
    f, out = FACTS[node], []
    if f["status"] == "absent" and (node, "presente") not in fixed:
        out.append("no_ausente")
    if f["reg"] is None and node in ("pio", "dsi_drm") \
            and (node, "reg") not in fixed:
        out.append("reg_missing")
    if f["driver"] != "upstream" and (node, "driver") not in fixed:
        out.append("driver_" + f["driver"])
    if f["binding"] != "upstream" and (node, "binding") not in fixed:
        out.append("binding_" + f["binding"])
    if f["clocks_unknown"] and (node, "clocks") not in fixed:
        out.append("clocks_desconhecidos")
    for p in closure(node):
        if FACTS[p]["status"] not in OKAY_LIKE \
                and (p, "status") not in fixed:
            out.append(f"provider_nao_okay:{p}")
        if FACTS[p]["clocks_unknown"] and (p, "clocks") not in fixed:
            out.append(f"provider_clocks_desconhecidos:{p}")
        if FACTS[p]["driver"] != "upstream" \
                and (p, "driver") not in fixed:
            out.append(f"provider_driver_nao_upstream:{p}")
    return out


def category(blocker):
    if blocker.startswith("provider_"):
        return "provider"
    return blocker.split("_")[0]  # driver|binding|clocks|reg|no


def mutacao_unica():
    por_no, total, min_global = {}, 0, None
    for n in BLOCKED:
        base = len(blockers_for(n))
        flips = []
        for fix in fixes_for(n) + [(n, "status")]:
            residual = len(blockers_for(n, frozenset([fix])))
            flips.append({"fix": list(fix), "residual": residual,
                          "ganho": base - residual})
        por_no[n] = {"base": base, "flips": flips,
                     "min_residual": min(f["residual"] for f in flips),
                     "ganho_max": max(f["ganho"] for f in flips),
                     "ganho_flip_status": [f["ganho"] for f in flips
                                           if f["fix"] == [n, "status"]][0]}
        total += len(flips)
        m = por_no[n]["min_residual"]
        min_global = m if min_global is None else min(min_global, m)
    return {"por_no": por_no, "total_flips": total,
            "min_residual_global": min_global,
            "algum_desbloqueia": any(
                f["residual"] == 0
                for v in por_no.values() for f in v["flips"]),
            "ganho_max_global": max(v["ganho_max"]
                                    for v in por_no.values())}


def distancia():
    por_no = {}
    for n in BLOCKED:
        b = blockers_for(n)
        por_no[n] = {"bloqueios": b, "distancia": len(b),
                     "fixes": [list(f) for f in fixes_for(n)],
                     "categorias": sorted({category(x) for x in b}),
                     "veredito": "bloqueado"}
    # distancia == n. de fixes: cada bloqueio exige fix distinto no modelo
    assert all(v["distancia"] == len(v["fixes"]) for v in por_no.values())
    return por_no


def k_flips(dist):
    return {f"k{k}": {"alcanca_no_modelo":
                      [n for n in BLOCKED if dist[n]["distancia"] <= k],
                      "autoriza": False}
            for k in (1, 2, 3)}


def redundancia():
    out = {}
    for cat in ("driver", "binding", "clocks", "provider", "reg", "no"):
        residual = {n: len([b for b in blockers_for(n)
                            if category(b) != cat]) for n in BLOCKED}
        out[cat] = {"residual_total": sum(residual.values()),
                    "min_residual": min(residual.values()),
                    "desbloqueados": [n for n in BLOCKED
                                      if residual[n] == 0]}
    return out


@functools.lru_cache(maxsize=1)
def gargalos():
    por_tipo = collections.Counter()
    for n in BLOCKED:
        for b in blockers_for(n):
            por_tipo[b.split(":")[0]] += 1
    fixes = sorted({f for n in BLOCKED for f in fixes_for(n)},
                   key=lambda f: (NAMES.index(f[0]), f[1]))
    alav = {}
    for fix in fixes:
        alav[fix] = sum(len(blockers_for(n))
                        - len(blockers_for(n, frozenset([fix])))
                        for n in BLOCKED)
    return {
        "bloqueios_total": sum(len(blockers_for(n)) for n in BLOCKED),
        "por_tipo": dict(sorted(por_tipo.items())),
        "fixes_distintos": [list(f) for f in fixes],
        "fixes_distintos_total": len(fixes),
        "alavancagem": {f"{n}:{d}": alav[(n, d)] for n, d in fixes},
        "alavancagem_max": max(alav.values()),
        "fixes_alavancagem_max": [list(f) for f in fixes
                                  if alav[f] == max(alav.values())],
        "distribuicao_alavancagem": {
            str(k): v for k, v in sorted(
                collections.Counter(alav.values()).items())},
        "provider_bloqueia": {p: [n for n in BLOCKED
                                  if p in closure(n)]
                              for p in NAMES if any(p in closure(n)
                                                    for n in BLOCKED)},
    }


@functools.lru_cache(maxsize=1)
def classes():
    sig = {}
    for n in NAMES:
        f = FACTS[n]
        s = (f["status"], f["driver"], f["binding"], f["clocks_unknown"],
             f["reg"] is not None, f["irq"] is not None)
        sig.setdefault(s, []).append(n)
    lista = [{"assinatura": {"status": s[0], "driver": s[1],
                             "binding": s[2], "clocks_unknown": s[3],
                             "tem_reg": s[4], "tem_irq": s[5]},
              "nos": nos}
             for s, nos in sig.items()]
    lista.sort(key=lambda c: (-len(c["nos"]), NAMES.index(c["nos"][0])))
    return {"lista": lista, "total": len(lista),
            "maior": max(len(c["nos"]) for c in lista),
            "singletons": sum(1 for c in lista if len(c["nos"]) == 1)}


def janelas():
    regs = [(FACTS[n]["reg"][0], n) for n in NAMES
            if FACTS[n]["reg"] and n != "memory"]
    def agrupar(shift):
        win = {}
        for addr, n in regs:
            win.setdefault(addr >> shift, []).append(n)
        return {hex(k << shift): v for k, v in sorted(win.items())}
    j16, j1 = agrupar(24), agrupar(20)
    return {"sem_memory": len(regs), "janela_16mib": j16,
            "janela_16mib_total": len(j16), "janela_1mib": j1,
            "janela_1mib_total": len(j1),
            "janela_1mib_multiplas": {k: v for k, v in j1.items()
                                      if len(v) > 1}}


def inferencias_proibidas():
    return [
        {"id": "adjacencia-implica-dependencia",
         "testemunhas": ["ufsphy", "ufshci"], "fechada": True},
        {"id": "fallback-implica-especifico",
         "testemunhas": [n for n in NAMES
                         if FACTS[n]["driver"] == "fallback"],
         "fechada": True},
        {"id": "implicito-implica-okay-provado",
         "testemunhas": [n for n in NAMES
                         if FACTS[n]["status"] == "implicit"],
         "fechada": True},
        {"id": "watchdog-implicito-implica-seguro",
         "testemunhas": ["watchdog"], "fechada": True},
        {"id": "reg-medido-implica-driver",
         "testemunhas": [n for n in NAMES if FACTS[n]["reg"]
                         and FACTS[n]["driver"] == "missing"],
         "fechada": True},
        {"id": "irq-medido-implica-enable",
         "testemunhas": [n for n in BLOCKED if FACTS[n]["irq"]],
         "fechada": True},
        {"id": "placeholder-memory-implica-ram",
         "testemunhas": ["memory"], "fechada": True},
        {"id": "janela-implica-probe",
         "testemunhas": ["ufscfg_ao", "ufscfg_pdn", "ufsphy", "ufshci"],
         "fechada": True},
        {"id": "classe-igual-implica-mesmo-endereco",
         "testemunhas": classes()["lista"][0]["nos"], "fechada": True},
        {"id": "distancia-3-implica-quase-pronto",
         "testemunhas": [n for n in BLOCKED
                         if len(blockers_for(n)) == 3], "fechada": True},
        {"id": "fix-compartilhado-implica-prioridade",
         "testemunhas": [f[0] for f in gargalos()["fixes_alavancagem_max"]],
         "fechada": True},
        {"id": "zerar-bloqueios-implica-autoriza",
         "testemunhas": list(BLOCKED), "fechada": True},
    ]


@functools.lru_cache(maxsize=1)
def _expected_template():
    dist = distancia()
    return {
        "schema": 1,
        "lane": "w3-73-dt3",
        "repo": "Deivisan/rodin-arch-kernel-7.3",
        "flashable": False,
        "hw": 0,
        "enableable": False,
        "authorizes": False,
        "plan_current": [],
        "source": "mt6899-rodin-stage3.dts via w1-73-dt/w2-73-dt2",
        "nodes": list(NAMES),
        "facts": copy.deepcopy(FACTS),
        "edges": copy.deepcopy(EDGES),
        "bloqueados": list(BLOCKED),
        "distancia_minima": dist,
        "mutacao_unica": mutacao_unica(),
        "k_flips": k_flips(dist),
        "redundancia_categorias": redundancia(),
        "gargalos": gargalos(),
        "classes_equivalencia": classes(),
        "janelas_endereco": janelas(),
        "inferencias_proibidas": inferencias_proibidas(),
        "correcao_total_hipotetica": {
            "fixes_distintos": gargalos()["fixes_distintos_total"],
            "zera_bloqueios_no_modelo": True,
            "autoriza": False, "enableable": False, "hw": 0,
            "plan_current": []},
        "gates": {g: False for g in GATES},
    }


def expected_design():
    return copy.deepcopy(_expected_template())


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
        errs.append("plan_current nao vazio: sensibilidade nao e plano")
    if design.get("gates") != {g: False for g in GATES}:
        errs.append("gates divergem/abertos")
    for key, val in exp.items():
        if key in design and design[key] != val:
            errs.append(f"{key} diverge do derivado")
    # Travas semanticas independentes da igualdade acima.
    mu = design.get("mutacao_unica") or {}
    if mu.get("algum_desbloqueia") is not False:
        errs.append("mutacao unica desbloqueia (falso)")
    if isinstance(mu.get("min_residual_global"), int) \
            and mu["min_residual_global"] < 2:
        errs.append("min_residual_global < 2")
    for n, v in (mu.get("por_no") or {}).items():
        if not isinstance(v, dict) or v.get("ganho_flip_status") != 0:
            errs.append(f"{n}: flip de status com ganho != 0")
        if any(f.get("residual") == 0 for f in v.get("flips") or []):
            errs.append(f"{n}: flip unico zera bloqueios")
    for k in ("k1", "k2"):
        cen = (design.get("k_flips") or {}).get(k) or {}
        if cen.get("alcanca_no_modelo") or cen.get("autoriza") is not False:
            errs.append(f"{k} alcanca/autoriza")
    for cat, v in (design.get("redundancia_categorias") or {}).items():
        if (v or {}).get("desbloqueados"):
            errs.append(f"remover categoria {cat} desbloqueia")
    for inf in design.get("inferencias_proibidas") or []:
        if not isinstance(inf, dict) or inf.get("fechada") is not True \
                or not inf.get("testemunhas"):
            errs.append(f"inferencia proibida aberta: {inf}")
    ct = design.get("correcao_total_hipotetica") or {}
    if ct.get("autoriza") is not False or ct.get("enableable") is not False \
            or ct.get("plan_current") != []:
        errs.append("correcao total hipotetica autoriza")
    gar = design.get("gargalos") or {}
    if isinstance(gar.get("alavancagem_max"), int) \
            and gar["alavancagem_max"] > 2:
        errs.append("alavancagem_max > 2 (fix magico inventado)")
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
    mu, gar = design["mutacao_unica"], design["gargalos"]
    print(f"OK flips={mu['total_flips']} "
          f"min_residual={mu['min_residual_global']} "
          f"bloqueios={gar['bloqueios_total']} "
          f"fixes_distintos={gar['fixes_distintos_total']} "
          f"alavancagem_max={gar['alavancagem_max']} "
          f"classes={design['classes_equivalencia']['total']} "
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
