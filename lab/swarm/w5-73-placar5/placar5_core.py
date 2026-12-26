"""w5-73-placar5: representacao/granularidade/arredondamento do placar 7.3.

Eixo novo vs placares anteriores: w1 pina baseline, w3 audita ledger de
deltas, placar2 define evidencia nomeada, placar4/6/7/8 fazem intake de
candidatas. Esta lane audita COMO o numero pinado pode ser citado sem
inflar: arredondamento por precisao, degrau minimo (1 celula), pp vs %
relativo, fracao reduzida vs denominador pinado, complemento e marcos
alcancaveis. Nao concede credito, nao move numero: 54/190 = 28,42%
offline, HW 0/190, NAO-FLASHABLE, authorizes=false.
Fail-closed: qualquer divergencia -> lista de erros nao-vazia (rc=3).
"""
from fractions import Fraction
import re

NUM, DEN, HW = 54, 190, 0
PCT_EXACT = Fraction(100 * NUM, DEN)          # 540/19 = 28.421052...
CELL_PP = Fraction(100, DEN)                  # 10/19 = 0.526315... pp
VERDICT = "NAO-FLASHABLE"
TOP_KEYS = {"lane", "kernel", "verdict", "authorizes", "flashable",
            "executes_hardware", "score", "claims", "milestones", "locks"}
SCORE_KEYS = {"offline_cells", "denominator", "hw_cells", "percent_2dp",
              "percent_ptbr", "complement_cells", "complement_percent_2dp",
              "cell_pp_2dp", "prev_percent_2dp", "next_percent_2dp"}
CLAIM_KEYS = {"kind", "text", "value", "decimals"}
MILESTONE_KEYS = {"target_percent", "cells_needed_total", "extra_cells",
                  "reachable_exact", "percent_at_cells_2dp"}
LOCKS = ["no-flash", "no-reboot", "no-ufs-write", "no-gpt-write", "no-dl0"]
# kind -> (decimals permitidos); texto tem de recomputar na precisao declarada
CLAIM_KINDS = {"percent_ptbr", "percent_machine", "percent_lossy",
               "fraction_cells", "fraction_reduced", "delta_pp",
               "delta_relative_percent", "complement_ptbr", "hw_percent_ptbr"}


def _is_int(x):
    return isinstance(x, int) and not isinstance(x, bool)


def _is_num(x):
    return (isinstance(x, (int, float)) and not isinstance(x, bool))


def round_half_up(fr, decimals):
    """Arredonda Fraction p/ decimals casas, half-up (nunca banker's/float)."""
    scale = 10 ** decimals
    scaled = fr * scale
    floor = scaled.numerator // scaled.denominator
    if scaled - floor >= Fraction(1, 2):
        floor += 1
    return Fraction(floor, scale)


def fmt_ptbr(fr, decimals):
    r = round_half_up(fr, decimals)
    scaled = int(r * (10 ** decimals))
    whole, frac = divmod(scaled, 10 ** decimals)
    if decimals == 0:
        return f"{whole}%"
    return f"{whole},{frac:0{decimals}d}%"


def reachable_percent_2dp():
    return {round_half_up(Fraction(100 * n, DEN), 2) for n in range(DEN + 1)}


def check_claim(c, errs, idx):
    p = f"claims[{idx}]"
    if not isinstance(c, dict) or set(c) != CLAIM_KEYS:
        errs.append(f"{p}: chaves != {sorted(CLAIM_KEYS)}"); return
    kind, text, value, dec = c["kind"], c["text"], c["value"], c["decimals"]
    if kind not in CLAIM_KINDS:
        errs.append(f"{p}: kind desconhecido {kind!r}"); return
    if not isinstance(text, str) or not text or len(text) > 40:
        errs.append(f"{p}: text invalido"); return
    if not _is_int(dec) or not (0 <= dec <= 4):
        errs.append(f"{p}: decimals invalido (bool/str/negativo rejeitado)"); return
    if kind in ("fraction_cells", "fraction_reduced"):
        m = re.fullmatch(r"(\d+)/(\d+)", text)
        if not m or value is not None or dec != 0:
            errs.append(f"{p}: fracao malformada"); return
        n, d = int(m.group(1)), int(m.group(2))
        if kind == "fraction_cells" and (n, d) != (NUM, DEN):
            errs.append(f"{p}: celulas tem de ser {NUM}/{DEN} (denominador pinado)")
        if kind == "fraction_reduced" and (d == 0 or Fraction(n, d) != Fraction(NUM, DEN)):
            errs.append(f"{p}: fracao reduzida nao equivale a {NUM}/{DEN}")
        return
    # claims numericas: value numerico estrito, texto recomputa
    if not _is_num(value):
        errs.append(f"{p}: value nao-numerico (string/bool rejeitado)"); return
    exact = {"percent_ptbr": PCT_EXACT, "percent_machine": PCT_EXACT,
             "percent_lossy": PCT_EXACT,
             "complement_ptbr": Fraction(100 * (DEN - NUM), DEN),
             "hw_percent_ptbr": Fraction(100 * HW, DEN),
             "delta_pp": CELL_PP,                     # +1 celula em pp
             "delta_relative_percent": Fraction(100, NUM)}[kind]  # +1/54 rel.
    expected = round_half_up(exact, dec)
    if Fraction(str(value)) != expected:
        errs.append(f"{p}: {kind}={value} != recomputado {float(expected)} "
                    f"({dec}dp) -- citar acima e inflar")
    if kind == "percent_lossy" and dec != 0:
        errs.append(f"{p}: lossy so com 0dp e rotulo de perda")
    if kind == "percent_ptbr" and dec < 2:
        errs.append(f"{p}: percent_ptbr canonico exige >=2dp (use lossy)")
    want_text = (f"{float(expected):.{dec}f}%".replace(".", ",")
                 if kind.endswith("_ptbr") or kind in
                 ("percent_lossy", "delta_pp", "delta_relative_percent")
                 else f"{float(expected):.{dec}f}%")
    if kind == "delta_pp":
        want_text = "+" + want_text.replace("%", "pp")
    if kind == "delta_relative_percent":
        want_text = "+" + want_text
    if text != want_text:
        errs.append(f"{p}: text {text!r} != canonico {want_text!r}")


def check_manifest(m):
    errs = []
    if not isinstance(m, dict) or not m:
        return ["manifest vazio/nao-objeto"]
    if set(m) != TOP_KEYS:
        errs.append(f"chaves topo != {sorted(TOP_KEYS)}: {sorted(set(m) ^ TOP_KEYS)}")
    if m.get("lane") != "w5-73-placar5":
        errs.append("lane != w5-73-placar5")
    if m.get("kernel") != "7.3":
        errs.append("kernel != 7.3")
    if m.get("verdict") != VERDICT:
        errs.append("verdict != NAO-FLASHABLE")
    for k in ("authorizes", "flashable", "executes_hardware"):
        if m.get(k) is not False:  # "false"/0/None rejeitados
            errs.append(f"{k} tem de ser false booleano")
    if m.get("locks") != LOCKS:
        errs.append("locks divergentes/removidas")
    s = m.get("score")
    if not isinstance(s, dict) or set(s) != SCORE_KEYS:
        errs.append("score: chaves divergentes"); s = {}
    for k, want in (("offline_cells", NUM), ("denominator", DEN),
                    ("hw_cells", HW), ("complement_cells", DEN - NUM)):
        if not _is_int(s.get(k)) or s.get(k) != want:
            errs.append(f"score.{k} != {want} (pinado, int estrito)")
    num_checks = {
        "percent_2dp": round_half_up(PCT_EXACT, 2),
        "complement_percent_2dp": round_half_up(Fraction(100 * (DEN - NUM), DEN), 2),
        "cell_pp_2dp": round_half_up(CELL_PP, 2),
        "prev_percent_2dp": round_half_up(Fraction(100 * (NUM - 1), DEN), 2),
        "next_percent_2dp": round_half_up(Fraction(100 * (NUM + 1), DEN), 2)}
    for k, want in num_checks.items():
        v = s.get(k)
        if not _is_num(v) or Fraction(str(v)) != want:
            errs.append(f"score.{k}={v!r} != recomputado {float(want)}")
    if s.get("percent_ptbr") != fmt_ptbr(PCT_EXACT, 2):
        errs.append(f"score.percent_ptbr != {fmt_ptbr(PCT_EXACT, 2)!r}")
    claims = m.get("claims")
    if not isinstance(claims, list) or not claims:
        errs.append("claims vazio")
    else:
        seen = set()
        for i, c in enumerate(claims):
            check_claim(c, errs, i)
            key = (c.get("kind"), c.get("text")) if isinstance(c, dict) else None
            if key in seen:
                errs.append(f"claims[{i}]: duplicada")
            seen.add(key)
        kinds = {c.get("kind") for c in claims if isinstance(c, dict)}
        if not {"percent_ptbr", "fraction_cells", "hw_percent_ptbr"} <= kinds:
            errs.append("claims: faltam canonicas (percent/fracao/HW)")
    ms = m.get("milestones")
    if not isinstance(ms, list) or not ms:
        errs.append("milestones vazio")
    else:
        for i, x in enumerate(ms):
            p = f"milestones[{i}]"
            if not isinstance(x, dict) or set(x) != MILESTONE_KEYS:
                errs.append(f"{p}: chaves divergentes"); continue
            t = x["target_percent"]
            if not _is_num(t) or not (0 < t <= 100):
                errs.append(f"{p}: target invalido"); continue
            # menor n com 100n/190 >= target (teto, nunca arredondar p/ baixo)
            need = next(n for n in range(DEN + 1)
                        if Fraction(100 * n, DEN) >= Fraction(str(t)))
            if not _is_int(x["cells_needed_total"]) or x["cells_needed_total"] != need:
                errs.append(f"{p}: cells_needed_total != {need} p/ {t}%")
            if not _is_int(x["extra_cells"]) or x["extra_cells"] != need - NUM:
                errs.append(f"{p}: extra_cells != {need - NUM}")
            exact_ok = Fraction(100 * need, DEN) == Fraction(str(t))
            if x["reachable_exact"] is not exact_ok:
                errs.append(f"{p}: reachable_exact != {exact_ok}")
            want_pct = round_half_up(Fraction(100 * need, DEN), 2)
            v = x["percent_at_cells_2dp"]
            if not _is_num(v) or Fraction(str(v)) != want_pct:
                errs.append(f"{p}: percent_at_cells != {float(want_pct)}")
            if want_pct not in reachable_percent_2dp():
                errs.append(f"{p}: percentual inalcancavel na grade 1/190")
    return errs
