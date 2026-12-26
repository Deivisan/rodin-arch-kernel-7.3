#!/usr/bin/env python3
"""w4-73-dt4 checker fail-closed: quarta ordem DT mt6899, NAO-FLASHABLE.

w1-73-dt congelou a matriz no x dimensao (22x8); w2-73-dt2 derivou
fecho/topologia/geometria e os 52 bloqueios dos 13 nos disabled/absent;
w3-73-dt3 derivou sensibilidade a mutacao UNICA (65 flips, nenhum
desbloqueia). Esta lane nao repete nenhuma: dos mesmos fatos transcritos
do mt6899-rodin-stage3.dts (RFC stage3, nao testado em HW; via w1-w3)
deriva a COMBINATORIA de conjuntos de correcoes hipoteticas:

1. Combinacoes k=2..6 dos 44 fixes distintos: distribuicao exata de
   ganho (hipergeometrica: 8 fixes valem 2 bloqueios, 36 valem 1),
   residual minimo total e quantas combinacoes desbloqueiam algum no
   NO MODELO (inclusao-exclusao sobre os 13 conjuntos de fixes):
   k=2: 0/946; k=3: 10/13244; k=4: 412/135751; k=6: 108115/7059052.
   Desbloquear no modelo nunca autoriza (gates fora do modelo).
2. Interacao de pares: ganho e exatamente aditivo (sinergia 0 nos 946
   pares) -- nao ha par magico nem complementaridade escondida; pares
   de mesmo alvo sao 55 e nenhum par desbloqueia.
3. Categorias em pares/trios: remover 2 categorias inteiras (15 pares)
   nunca desbloqueia (residual total min 26, driver+binding); remover
   3 (20 trios) so desbloqueia no modelo em 2 trios, e mesmo esses
   deixam residual 14-15 e autoriza=False.
4. Cobertura: ganho maximo com m fixes e limiares -- 25% dos 52
   bloqueios exige >=7 fixes, 50% >=18, 75% >=31, 90% >=39, 100% = 44.
   Metade dos bloqueios nao e metade do caminho para nada.
5. Nos desbloqueaveis: desbloquear t nos no modelo custa no minimo
   3t fixes (t<=10), depois salta: 11 nos=34, 12=38, 13=44. O ufshci
   nunca entra num conjunto minimo antes de ser forcado.
6. Ordem e garantia (adversario): da para aplicar 32 fixes sem
   desbloquear nenhum no (retendo 12 fixes que atingem os 13 nos;
   933120 conjuntos retidos minimos); o 33o fix forca o primeiro
   desbloqueio no modelo em qualquer ordem, mas garantia de 12 nos
   so existe com os 44. Posicao esperada do primeiro desbloqueio em
   ordem aleatoria: 17.796228 -- estatistica do modelo, nao prazo.

enableable/authorizes SEMPRE False; HW=0; nenhum status="okay" novo,
nenhum reg/IRQ inventado, plan_current=[] sempre. rc 0 ok / 1 recusado /
2 uso-IO. So JSON. NAO-FLASHABLE HW=0."""
import collections, copy, functools, itertools, json, math, sys
from fractions import Fraction
from pathlib import Path

# nome, status, reg(addr,size)|None, irq list|None, driver, binding,
# clocks_unknown (bool). Fatos identicos aos da w1/w2/w3.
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
CATEGORIES = ("driver", "binding", "clocks", "provider", "reg", "no")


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
    no modelo: (no, dimensao). Mesmo modelo da w2/w3."""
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
    return blocker.split("_")[0]


FIXES = sorted({f for n in BLOCKED for f in fixes_for(n)},
               key=lambda f: (NAMES.index(f[0]), f[1]))
FIX_IDX = {f: i for i, f in enumerate(FIXES)}
NODE_MASK = {n: sum(1 << FIX_IDX[f] for f in fixes_for(n)) for n in BLOCKED}
# Alavancagem: bloqueios removidos somados nos 13 nos. Cada bloqueio
# mapeia em exatamente um fix, logo o ganho de um conjunto e a soma das
# alavancagens (aditividade provada em interacao_pares, nao assumida).
LEVERAGE = [sum(1 for n in BLOCKED if NODE_MASK[n] >> i & 1)
            for i in range(len(FIXES))]
TOTAL_BLOCKERS = sum(len(blockers_for(n)) for n in BLOCKED)


@functools.lru_cache(maxsize=1)
def _union_sizes():
    """(tamanho da uniao, n. de nos) de cada subconjunto dos 13 nos."""
    out = []
    for r in range(1, len(BLOCKED) + 1):
        for combo in itertools.combinations(BLOCKED, r):
            mask = 0
            for n in combo:
                mask |= NODE_MASK[n]
            out.append((bin(mask).count("1"), r))
    return tuple(out)


def combos_unlocking(k):
    """Combinacoes de k fixes (de 44) que contem o conjunto inteiro de
    fixes de >=1 no bloqueado: inclusao-exclusao exata."""
    total = 0
    for size, r in _union_sizes():
        if size <= k:
            total += ((-1) ** (r + 1)) * math.comb(len(FIXES) - size,
                                                    k - size)
    return total


def base():
    dist = collections.Counter(LEVERAGE)
    return {
        "bloqueios_total": TOTAL_BLOCKERS,
        "fixes_distintos_total": len(FIXES),
        "fixes_distintos": [list(f) for f in FIXES],
        "distribuicao_alavancagem": {str(k): v for k, v in
                                     sorted(dist.items())},
        "fixes_alavancagem_2": [list(FIXES[i]) for i in range(len(FIXES))
                                if LEVERAGE[i] == 2],
        "distancia_por_no": {n: len(fixes_for(n)) for n in BLOCKED},
    }


def combinacoes_k():
    n2 = sum(1 for x in LEVERAGE if x == 2)
    n1 = len(FIXES) - n2
    out = {}
    for k in (2, 3, 4, 5, 6):
        # ganho = k + j, j = n. de fixes de alavancagem 2 escolhidos
        dist = {str(k + j): math.comb(n2, j) * math.comb(n1, k - j)
                for j in range(max(0, k - n1), min(n2, k) + 1)}
        total = math.comb(len(FIXES), k)
        unlocking = combos_unlocking(k)
        frac = Fraction(unlocking, total)
        out[f"k{k}"] = {
            "total": total,
            "distribuicao_ganho": dist,
            "ganho_max": max(int(g) for g in dist),
            "residual_min_total": TOTAL_BLOCKERS - max(int(g) for g in dist),
            "combos_desbloqueiam_algum_no_modelo": unlocking,
            "fracao_desbloqueia": [frac.numerator, frac.denominator],
            "autoriza": False,
        }
    return out


def interacao_pares():
    dist = collections.Counter()
    same_target = share_node = synergy_max = 0
    touch = [{n for n in BLOCKED if NODE_MASK[n] >> i & 1}
             for i in range(len(FIXES))]
    for a, b in itertools.combinations(range(len(FIXES)), 2):
        # ganho real recomputado dos bloqueios, nao da soma presumida
        fixed = frozenset((FIXES[a], FIXES[b]))
        gain = TOTAL_BLOCKERS - sum(len(blockers_for(n, fixed))
                                    for n in BLOCKED)
        dist[gain] += 1
        synergy_max = max(synergy_max, gain - LEVERAGE[a] - LEVERAGE[b])
        same_target += FIXES[a][0] == FIXES[b][0]
        share_node += bool(touch[a] & touch[b])
    return {
        "total": math.comb(len(FIXES), 2),
        "distribuicao_ganho": {str(k): v for k, v in sorted(dist.items())},
        "mesmo_alvo": same_target,
        "compartilham_no_bloqueado": share_node,
        "sinergia_max": synergy_max,
        "aditivo": synergy_max == 0,
        "pares_desbloqueiam": combos_unlocking(2),
        "autoriza": False,
    }


def categorias(k):
    lista = {}
    for combo in itertools.combinations(CATEGORIES, k):
        residual = {n: len([b for b in blockers_for(n)
                            if category(b) not in combo])
                    for n in BLOCKED}
        lista["+".join(combo)] = {
            "residual_total": sum(residual.values()),
            "min_residual": min(residual.values()),
            "desbloqueados_no_modelo": [n for n in BLOCKED
                                        if residual[n] == 0],
            "autoriza": False,
        }
    return {
        "total": len(lista),
        "lista": lista,
        "residual_total_min": min(v["residual_total"]
                                  for v in lista.values()),
        "conjuntos_que_desbloqueiam_no_modelo": sorted(
            name for name, v in lista.items()
            if v["desbloqueados_no_modelo"]),
        "autoriza": False,
    }


def cobertura():
    curve, acc = [], 0
    for x in sorted(LEVERAGE, reverse=True):
        acc += x
        curve.append(acc)
    limiares = {}
    for pct in (25, 50, 75, 90, 100):
        need = math.ceil(TOTAL_BLOCKERS * pct / 100)
        limiares[f"{pct}%"] = {
            "bloqueios_min": need,
            "fixes_min": next(i + 1 for i, v in enumerate(curve)
                              if v >= need),
        }
    return {"ganho_max_por_m_fixes": curve, "limiares": limiares,
            "autoriza": False}


def nos_desbloqueaveis():
    por_t = {}
    for t in range(1, len(BLOCKED) + 1):
        sizes = []
        for combo in itertools.combinations(BLOCKED, t):
            mask = 0
            for n in combo:
                mask |= NODE_MASK[n]
            sizes.append(bin(mask).count("1"))
        best = min(sizes)
        por_t[f"t{t}"] = {"fixes_min": best,
                          "conjuntos_argmin": sizes.count(best)}
    max_por_m = [max([t for t in range(1, len(BLOCKED) + 1)
                      if por_t[f"t{t}"]["fixes_min"] <= m], default=0)
                 for m in range(len(FIXES) + 1)]
    return {"por_t": por_t, "max_nos_por_m_fixes": max_por_m,
            "autoriza": False}


def ordem_e_garantia():
    # DP sobre mascaras de nos: menor conjunto de fixes retidos que
    # atinge (mantem bloqueado) todos os 13 nos, e quantos sao.
    cover = [sum(1 << j for j, n in enumerate(BLOCKED)
                 if NODE_MASK[n] >> i & 1) for i in range(len(FIXES))]
    full = (1 << len(BLOCKED)) - 1
    inf = len(FIXES) + 1
    dp, cnt = [inf] * (full + 1), [0] * (full + 1)
    dp[0], cnt[0] = 0, 1
    for cm in cover:
        ndp, ncnt = dp[:], cnt[:]
        for mask in range(full + 1):
            nm = mask | cm
            if dp[mask] + 1 < ndp[nm]:
                ndp[nm], ncnt[nm] = dp[mask] + 1, cnt[mask]
            elif dp[mask] + 1 == ndp[nm] and nm != mask:
                ncnt[nm] += cnt[mask]
        dp, cnt = ndp, ncnt
    min_retained = dp[full]
    max_applied_locked = len(FIXES) - min_retained
    # Garantia: com m aplicados, retidos = 44-m; o adversario mantem
    # bloqueados no maximo min(13, retidos+1) nos (1 fix retido cobre
    # no maximo 2 nos, e so um deles pode ser o ufshci compartilhado).
    garantia = {}
    for m in range(max_applied_locked, len(FIXES) + 1):
        if m == len(FIXES):
            garantia[str(m)] = len(BLOCKED)
        else:
            garantia[str(m)] = len(BLOCKED) - min(
                len(BLOCKED), len(FIXES) - m + 1)
    # Posicao esperada do 1o desbloqueio em ordem aleatoria:
    # E[T] = soma_{m>=0} P(primeiros m nao desbloqueiam nenhum).
    expected_first = sum(
        1 - combos_unlocking(m) / math.comb(len(FIXES), m)
        for m in range(len(FIXES)))
    esperado = {}
    for k in (3, 10, 22, 33):
        e = 0.0
        for n in BLOCKED:
            d = len(fixes_for(n))
            if k >= d:
                e += (math.comb(len(FIXES) - d, k - d)
                      / math.comb(len(FIXES), k))
        esperado[f"k{k}"] = round(e, 6)
    return {
        "primeiro_desbloqueio_no_modelo": {
            "mais_cedo": min(len(fixes_for(n)) for n in BLOCKED),
            "max_aplicados_sem_desbloquear": max_applied_locked,
            "mais_tarde": max_applied_locked + 1,
            "min_retidos_atingindo_todos": min_retained,
            "conjuntos_retidos_minimos": cnt[full],
            "posicao_esperada_ordem_aleatoria": round(expected_first, 6),
        },
        "garantia_nos_por_aplicados": garantia,
        "esperado_desbloqueados_subconjunto_aleatorio": esperado,
        "autoriza": False,
    }


def inferencias_proibidas():
    dist3 = [n for n in BLOCKED if len(fixes_for(n)) == 3]
    lev2 = [FIXES[i][0] for i in range(len(FIXES)) if LEVERAGE[i] == 2]
    return [
        {"id": "par-implica-sinergia", "testemunhas": sorted(set(lev2)),
         "fechada": True},
        {"id": "metade-dos-bloqueios-implica-metade-pronto",
         "testemunhas": list(BLOCKED), "fechada": True},
        {"id": "trio-de-categorias-implica-autoriza",
         "testemunhas": dist3, "fechada": True},
        {"id": "probabilidade-baixa-implica-impossivel",
         "testemunhas": dist3, "fechada": True},
        {"id": "posicao-esperada-implica-prazo",
         "testemunhas": list(BLOCKED), "fechada": True},
        {"id": "garantia-no-33o-implica-plano",
         "testemunhas": list(BLOCKED), "fechada": True},
        {"id": "t-nos-barato-implica-prioridade",
         "testemunhas": dist3, "fechada": True},
        {"id": "cobertura-alta-implica-enable",
         "testemunhas": ["ufshci", "gpu"], "fechada": True},
        {"id": "combinacao-que-desbloqueia-implica-okay",
         "testemunhas": dist3, "fechada": True},
        {"id": "aditividade-implica-independencia-de-hw",
         "testemunhas": ["ufsphy", "ufshci"], "fechada": True},
        {"id": "salto-11-nos-implica-ufshci-quase",
         "testemunhas": ["ufshci", "pio", "dsi_drm"], "fechada": True},
        {"id": "zerar-bloqueios-implica-autoriza",
         "testemunhas": list(BLOCKED), "fechada": True},
    ]


@functools.lru_cache(maxsize=1)
def _expected_template():
    return {
        "schema": 1,
        "lane": "w4-73-dt4",
        "repo": "Deivisan/rodin-arch-kernel-7.3",
        "flashable": False,
        "hw": 0,
        "enableable": False,
        "authorizes": False,
        "plan_current": [],
        "source": "mt6899-rodin-stage3.dts via w1-73-dt/w2-73-dt2/w3-73-dt3",
        "nodes": list(NAMES),
        "facts": copy.deepcopy(FACTS),
        "edges": copy.deepcopy(EDGES),
        "bloqueados": list(BLOCKED),
        "base": base(),
        "combinacoes_k": combinacoes_k(),
        "interacao_pares": interacao_pares(),
        "categorias_pares": categorias(2),
        "categorias_trios": categorias(3),
        "cobertura_bloqueios": cobertura(),
        "nos_desbloqueaveis": nos_desbloqueaveis(),
        "ordem_e_garantia": ordem_e_garantia(),
        "inferencias_proibidas": inferencias_proibidas(),
        "correcao_total_hipotetica": {
            "fixes_distintos": len(FIXES),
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
        errs.append("plan_current nao vazio: combinatoria nao e plano")
    if design.get("gates") != {g: False for g in GATES}:
        errs.append("gates divergem/abertos")
    for key, val in exp.items():
        if key in design and design[key] != val:
            errs.append(f"{key} diverge do derivado")
    # Travas semanticas independentes da igualdade acima.
    for k, v in (design.get("combinacoes_k") or {}).items():
        if not isinstance(v, dict) or v.get("autoriza") is not False:
            errs.append(f"{k} autoriza")
        if k == "k2" and v.get("combos_desbloqueiam_algum_no_modelo"):
            errs.append("par desbloqueia (falso)")
    pares = design.get("interacao_pares") or {}
    if pares.get("sinergia_max") not in (0, None) \
            or pares.get("pares_desbloqueiam"):
        errs.append("sinergia/par desbloqueando inventado")
    cp = design.get("categorias_pares") or {}
    if cp.get("conjuntos_que_desbloqueiam_no_modelo"):
        errs.append("par de categorias desbloqueia (falso)")
    for sec in ("categorias_trios", "cobertura_bloqueios",
                "nos_desbloqueaveis", "ordem_e_garantia"):
        if (design.get(sec) or {}).get("autoriza") is not False:
            errs.append(f"{sec} autoriza")
    og = (design.get("ordem_e_garantia") or {}).get(
        "primeiro_desbloqueio_no_modelo") or {}
    if isinstance(og.get("mais_tarde"), int) and og["mais_tarde"] < 33:
        errs.append("garantia de desbloqueio cedo demais (falso)")
    gar = (design.get("ordem_e_garantia") or {}).get(
        "garantia_nos_por_aplicados") or {}
    if gar.get("43") not in (11, None) or gar.get("32") not in (0, None):
        errs.append("garantia por aplicados inflada")
    for inf in design.get("inferencias_proibidas") or []:
        if not isinstance(inf, dict) or inf.get("fechada") is not True \
                or not inf.get("testemunhas"):
            errs.append(f"inferencia proibida aberta: {inf}")
    ct = design.get("correcao_total_hipotetica") or {}
    if ct.get("autoriza") is not False or ct.get("enableable") is not False \
            or ct.get("plan_current") != []:
        errs.append("correcao total hipotetica autoriza")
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
        print("uso: dt4_checker.py design.json [--fixtures fixtures.json]",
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
    ck, og = design["combinacoes_k"], design["ordem_e_garantia"]
    print(f"OK k2_desbloqueiam="
          f"{ck['k2']['combos_desbloqueiam_algum_no_modelo']}/"
          f"{ck['k2']['total']} k3_desbloqueiam="
          f"{ck['k3']['combos_desbloqueiam_algum_no_modelo']}/"
          f"{ck['k3']['total']} sinergia_max="
          f"{design['interacao_pares']['sinergia_max']} garantia_33o="
          f"{og['garantia_nos_por_aplicados']['33']} "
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
