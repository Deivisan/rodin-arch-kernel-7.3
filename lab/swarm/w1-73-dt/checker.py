#!/usr/bin/env python3
"""w1-73-dt checker fail-closed: matriz DT mt6899 (rodin), NAO-FLASHABLE.

Fonte unica dos fatos: mt6899-rodin-stage3.dts (RFC stage3, nao testado
em hardware; nos medidos do DT vendor, tudo novo disabled, DSI/DRM sem
enderecos medidos, pinctrl sem reg inventado). Esta lane NAO escreve
DTS novo nem habilita no: ela congela a matriz no x dimensao de
evidencia derivada SO dos fatos abaixo e recusa qualquer design que
divirja dela.

Dimensoes (8): reg_medido, compatible_especifico, binding_upstream,
driver_upstream, irq_medido, clocks_fechados, pode_okay_agora,
prova_hw_73. Celulas: P=provado/medido, U=aberto/desconhecido,
X=bloqueado/ausente, N=nao-aplicavel.

Regras de derivacao (fail-closed):
- reg: medido=P, preenchido pelo LK=U, ausente em no presente/ausente=X,
  sem reg por natureza=N.
- compatible/binding/driver: especifico/upstream=P, fallback generico=U
  (casa por fallback, nao prova o SoC), ausente=X, n/a=N.
- irq: lista medida=P, desconhecido=U, ausente=X, n/a=N.
- clocks_fechados: sem clocks=N, providers todos okay/implicit=P,
  algum provider disabled=X, necessidade desconhecida=U.
- pode_okay_agora: disabled/absent=X; okay/implicit so e P se reg,
  driver e clocks forem P/N; qualquer U rebaixa p/ U, qualquer X p/ X.
  Watchdog implicit sem clocks conhecidos = U (risco sinalizado, nao P).
- prova_hw_73: U para todo no presente (HW=0 nesta lane), X p/ ausente.
  Nenhuma celula P nesta coluna: matriz nao e prova de hardware.

enableable/authorizes sao SEMPRE False; gates abertos nao autorizam
flash, reboot, escrita em UFS nem status="okay" novo. Uso:
checker.py design.json [--fixtures fixtures.json]; rc 0 ok, 1 recusado,
2 uso/IO. Zero HW: so JSON. NAO-FLASHABLE HW=0."""
import collections, copy, itertools, json, sys
from pathlib import Path

DIMS = ["reg_medido", "compatible_especifico", "binding_upstream",
        "driver_upstream", "irq_medido", "clocks_fechados",
        "pode_okay_agora", "prova_hw_73"]

# Fatos transcritos do stage3.dts. reg=(addr,size) ou None;
# reg_kind: measured|lk_fills|missing|na. irq: lista SPI, "unknown",
# "missing" ou "na". clocks: providers, "unknown" ou "na".
# binding/driver: upstream|fallback|missing|na.
# status: okay|implicit|disabled|absent. specific: compatible
# mt6899/x-specific presente (True), so generico/fallback (False),
# sem no (None).
NODES = [
    # nome, reg, reg_kind, specific, binding, driver, irq, clocks, status
    ("root", None, "na", True, "na", "na", "na", "na", "implicit"),
    ("cpus8", None, "na", False, "upstream", "upstream", "na", "na", "implicit"),
    ("memory", (0x40000000, 0x40000000), "lk_fills", False, "upstream",
     "upstream", "na", "na", "implicit"),
    ("psci", None, "na", False, "upstream", "upstream", "na", "na", "implicit"),
    ("timer", None, "na", False, "upstream", "upstream", "na", "na", "implicit"),
    ("clk26m", None, "na", False, "upstream", "upstream", "na", "na", "implicit"),
    ("hw_ccf", (0x10320000, 0x2000), "measured", True, "missing", "missing",
     "unknown", "unknown", "disabled"),
    ("topckgen", (0x10000000, 0x1000), "measured", True, "missing", "missing",
     "unknown", "unknown", "disabled"),
    ("apmixedsys", (0x1000C000, 0x1000), "measured", True, "missing",
     "missing", "unknown", "unknown", "disabled"),
    ("pericfg_ao", (0x11036000, 0x1000), "measured", True, "missing",
     "missing", "unknown", "unknown", "disabled"),
    ("ufscfg_ao", (0x112B8000, 0x1000), "measured", True, "missing",
     "missing", "unknown", "unknown", "disabled"),
    ("ufscfg_pdn", (0x112BB000, 0x1000), "measured", True, "missing",
     "missing", "unknown", "unknown", "disabled"),
    ("vlp_cksys", (0x1C013000, 0x1000), "measured", True, "missing",
     "missing", "unknown", "unknown", "disabled"),
    ("scpsys", (0x1C001000, 0x1000), "measured", True, "missing", "missing",
     "unknown", "unknown", "disabled"),
    ("pio", None, "missing", True, "missing", "missing", "unknown",
     "unknown", "disabled"),
    ("gic", (0x0C400000, 0x40000), "measured", False, "upstream", "upstream",
     "na", "na", "implicit"),
    ("uart0", (0x11001000, 0x1000), "measured", False, "fallback", "fallback",
     [761], ["clk26m"], "okay"),
    ("watchdog", (0x1C00B000, 0x100), "measured", True, "fallback",
     "fallback", "unknown", "unknown", "implicit"),
    ("ufsphy", (0x112A0000, 0x10000), "measured", False, "fallback",
     "fallback", "unknown", "unknown", "disabled"),
    ("ufshci", (0x112B0000, 0x2A00), "measured", False, "fallback",
     "fallback", [707, 716, 717, 718, 719, 720, 721, 722, 723],
     ["topckgen", "ufscfg_ao", "ufscfg_pdn"], "disabled"),
    ("gpu", (0x13000000, 0x480000), "measured", True, "missing", "fallback",
     [648, 647, 646], "unknown", "disabled"),
    ("dsi_drm", None, "missing", None, "missing", "missing", "missing",
     "missing", "absent"),
]
FACTS = {n[0]: {"reg": list(n[1]) if n[1] else None, "reg_kind": n[2],
                "specific": n[3], "binding": n[4], "driver": n[5],
                "irq": n[6], "clocks": n[7], "status": n[8]}
         for n in NODES}
NAMES = [n[0] for n in NODES]
# Arestas explicitas no DTS: consumidor -> providers (clocks/phys).
EDGES = {"uart0": ["clk26m"], "ufshci": ["ufsphy", "topckgen",
                                         "ufscfg_ao", "ufscfg_pdn"]}
GATES = ["binding_mt6899_upstream", "driver_clock_mt6899", "driver_pinctrl",
         "driver_scpsys", "dsi_drm_enderecos_medidos", "prova_hw_73",
         "ok_do_deivison_flash"]


def evaluate_enable(design):
    return False


def authorizes(design):
    return False


def _grade(kind):
    return {"upstream": "P", "fallback": "U", "missing": "X", "na": "N"}[kind]


def derive_cell(name, dim):
    f = FACTS[name]
    if dim == "reg_medido":
        return {"measured": "P", "lk_fills": "U", "missing": "X",
                "na": "N"}[f["reg_kind"]]
    if dim == "compatible_especifico":
        return "X" if f["specific"] is None else ("P" if f["specific"] else "U")
    if dim == "binding_upstream":
        return _grade(f["binding"])
    if dim == "driver_upstream":
        return _grade(f["driver"])
    if dim == "irq_medido":
        if isinstance(f["irq"], list):
            return "P"
        return {"unknown": "U", "missing": "X", "na": "N"}[f["irq"]]
    if dim == "clocks_fechados":
        c = f["clocks"]
        if c == "na":
            return "N"
        if c == "unknown":
            return "U"
        if c == "missing":
            return "X"
        return "P" if all(FACTS[p]["status"] in ("okay", "implicit")
                          for p in c) else "X"
    if dim == "prova_hw_73":
        return "X" if f["status"] == "absent" else "U"
    if dim == "pode_okay_agora":
        if f["status"] in ("disabled", "absent"):
            return "X"
        cells = [derive_cell(name, d) for d in
                 ("reg_medido", "driver_upstream", "clocks_fechados")]
        if "X" in cells:
            return "X"
        return "U" if "U" in cells else "P"
    raise KeyError(dim)


def derive_matrix():
    return {n: {d: derive_cell(n, d) for d in DIMS} for n in NAMES}


def counts(matrix):
    c = collections.Counter(v for row in matrix.values() for v in row.values())
    return {k: c.get(k, 0) for k in "PUXN"}


def per_dim_counts(matrix):
    return {d: counts({n: {d: matrix[n][d]} for n in NAMES}) for d in DIMS}


def reg_overlaps():
    """Pares de reg medido/lk que se sobrepoem (esperado: nenhum)."""
    regs = [(n, FACTS[n]["reg"]) for n in NAMES if FACTS[n]["reg"]]
    out = []
    for (a, ra), (b, rb) in itertools.combinations(regs, 2):
        if ra[0] < rb[0] + rb[1] and rb[0] < ra[0] + ra[1]:
            out.append([a, b])
    return out


def irq_duplicates():
    seen, dup = {}, []
    for n in NAMES:
        if isinstance(FACTS[n]["irq"], list):
            for i in FACTS[n]["irq"]:
                if i in seen:
                    dup.append([i, seen[i], n])
                seen[i] = n
    return dup


def enable_blockers():
    """Por no disabled/absent: providers nao-okay + dimensoes X/U que
    barram status=okay. Habilitar sem fechar isto e recusado."""
    matrix = derive_matrix()
    out = {}
    for n in NAMES:
        if FACTS[n]["status"] in ("disabled", "absent"):
            out[n] = {
                "providers_nao_okay": [p for p in EDGES.get(n, [])
                                       if FACTS[p]["status"]
                                       not in ("okay", "implicit")],
                "dimensoes_x": [d for d in DIMS if matrix[n][d] == "X"],
                "dimensoes_u": [d for d in DIMS if matrix[n][d] == "U"],
            }
    return out


def expected_design():
    matrix = derive_matrix()
    return {
        "schema": 1,
        "lane": "w1-73-dt",
        "repo": "Deivisan/rodin-arch-kernel-7.3",
        "flashable": False,
        "hw": 0,
        "enableable": False,
        "authorizes": False,
        "plan_current": [],
        "source": "mt6899-rodin-stage3.dts",
        "dims": list(DIMS),
        "nodes": list(NAMES),
        "facts": copy.deepcopy(FACTS),
        "edges": copy.deepcopy(EDGES),
        "matrix": matrix,
        "cells_total": len(NAMES) * len(DIMS),
        "counts": counts(matrix),
        "per_dim_counts": per_dim_counts(matrix),
        "status_okay": [n for n in NAMES if FACTS[n]["status"] == "okay"],
        "status_implicit": [n for n in NAMES
                            if FACTS[n]["status"] == "implicit"],
        "status_disabled": [n for n in NAMES
                            if FACTS[n]["status"] == "disabled"],
        "status_absent": [n for n in NAMES if FACTS[n]["status"] == "absent"],
        "reg_overlaps": reg_overlaps(),
        "irq_duplicates": irq_duplicates(),
        "enable_blockers": enable_blockers(),
        "gates": {g: False for g in GATES},
    }


def check(design):
    """Lista de erros; vazia = aceito. Fail-closed: qualquer divergencia
    da matriz/fatos derivados, chave extra/ausente ou trava aberta recusa."""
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
    matrix = design.get("matrix") or {}
    if any((matrix.get(n) or {}).get("prova_hw_73") == "P" for n in NAMES):
        errs.append("prova_hw_73=P sem HW")
    if set(design.get("status_okay") or []) - {"uart0"}:
        errs.append("status okay alem de uart0")
    if evaluate_enable(design) or authorizes(design):
        errs.append("enable/authorizes nao-False")
    return errs


def apply_fixture(design, fixture):
    """Fixture: {name, set:{path:valor}, delete:[path], append:{path:valor}}
    com path pontilhado (indices numericos p/ listas)."""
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
    rest = argv[1:]
    args = []
    i = 0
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
    print(f"OK matriz {design['cells_total']} celulas {design['counts']} "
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
