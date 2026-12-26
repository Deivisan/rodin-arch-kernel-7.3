#!/usr/bin/env python3
"""Fail-closed: ledger placar 7.3 54/190=28,42% HW0, credito novo 0.

Sem prova integrada (cell_id+evidencia) nada itemiza: decomposicao honesta
e 0 nomeadas + 54 opacas / 190 nao-alocadas. rc=0 PASS, rc=3 BLOCKED.
Uso: check_ledger.py [ledger.json] [--repo RAIZ]  (--repo confere sha256 fontes)
"""
import hashlib
import json
import pathlib
import sys
from fractions import Fraction

HEAD = "2cab468788ebbfae67cf09967f7ef2d257c3a947"


def pct_x100(n, d=190):
    """Percentual x100 half-up exato via Fraction (2842 == 28,42%)."""
    v = Fraction(10000 * n, d)
    return v.numerator // v.denominator + (1 if v - v.numerator // v.denominator >= Fraction(1, 2) else 0)


def check(m, repo=None):
    errs = []

    def chk(c, msg):
        if not c:
            errs.append(msg)

    s, d = m.get("score", {}), m.get("decomposition", {})
    chk(m.get("repo_head") == HEAD, "head")
    chk(m.get("verdict") == "NAO-FLASHABLE" and m.get("flashable") is False
        and m.get("authorizes_flash") is False and m.get("executes_hardware") is False, "travas")
    chk(type(m.get("credit_cells_this_lane")) is int and m.get("credit_cells_this_lane") == 0
        and m.get("deltas_recorded") == 0, "credito!=0 sem prova integrada")
    chk((s.get("denominator"), s.get("offline_numerator"), s.get("hw_numerator"),
         s.get("complement_cells")) == (190, 54, 0, 136), "score pin 54/190 HW0")
    chk(all(type(s.get(k)) is int for k in
            ("denominator", "offline_numerator", "hw_numerator", "complement_cells")), "bool!=int")
    chk(pct_x100(54) == 2842 and s.get("offline_percent_2dp") == 28.42, "pct offline 28,42")
    chk(pct_x100(136) == 7158 and s.get("complement_percent_2dp") == 71.58, "pct complemento")
    chk(pct_x100(0) == 0 and s.get("hw_percent_2dp") == 0.0, "pct HW")
    chk(54 + 136 == 190, "54+136!=190")
    for k, total in (("denominator", 190), ("offline_numerator", 54),
                     ("complement", 136), ("hw", 0)):
        e = d.get(k, {})
        item = e.get("itemized_cells", e.get("itemized_cell_ids"))
        op = e.get("unallocated_opaque", e.get("opaque_aggregate"))
        chk(e.get("total") == total and type(item) is int and type(op) is int
            and item + op == total, f"decomp {k}: {item}+{op}!={total}")
        chk(item == 0, f"decomp {k}: itemizado sem prova nesta lane")
    subs = m.get("subsystems", [])
    chk(len(subs) == 21 and len({x.get("id") for x in subs}) == 21, "21 subsistemas unicos")
    chk(all(x.get("status") == "not-reaudited" and x.get("allocated_cells") is None
            and x.get("credited_offline_cells") is None
            and x.get("credited_hw_cells") == 0 and x.get("evidence") == [] for x in subs),
        "subsistema com alocacao/credito inventado")
    chk([g.get("status") for g in m.get("gates", [])] ==
        ["pass-offline", "pending", "pending", "pending", "pending", "blocked"], "gates G5 blocked")
    src = m.get("sources", [])
    chk(len(src) == 8 and all(len(x.get("sha256", "")) == 64
                              and not x.get("ref", "").startswith(("/", ".."))
                              and "://" not in x.get("ref", "") for x in src), "fontes sha/ref")
    if repo is not None:
        for x in src:
            p = pathlib.Path(repo) / x["ref"]
            got = hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else "AUSENTE"
            chk(got == x["sha256"], f"fonte divergiu: {x['ref']}")
    return errs


def main(argv):
    repo, args, i = None, [], 0
    while i < len(argv):
        if argv[i] == "--repo":
            if i + 1 >= len(argv):
                print("BLOCKED --repo sem valor")
                return 3
            repo, i = argv[i + 1], i + 2
        elif argv[i].startswith("--"):
            print(f"BLOCKED flag desconhecida {argv[i]}")
            return 3
        else:
            args.append(argv[i])
            i += 1
    p = pathlib.Path(args[0]) if args else pathlib.Path(__file__).with_name("ledger.json")
    try:
        m = json.loads(p.read_text())
    except Exception as e:  # noqa: BLE001
        print(f"BLOCKED parse {e}")
        return 3
    errs = check(m, repo)
    if errs:
        print("BLOCKED")
        for e in errs:
            print(" -", e)
        return 3
    print("PASS ledger 54/190=28,42% offline HW0/190 itemized=0 opaque=54/190 "
          "complement=136 subs=21 credit=0 NAO-FLASHABLE")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
