#!/usr/bin/env python3
"""Fail-closed: README status so afirma o provado (checkpoint 27/12/2026).

Pins do README consolidado: placar real offline auditado
85,26% @04c4667 (162/190 @04c4667, teto defensavel 87,37% @04c4667;
169/190 nao ratificado), CI 7/7
verde no mesmo SHA, release checkpoint-2026-12-27, HW 0/190,
Modal pausado. NAO-FLASHABLE, HW=0; enforcement apenas.
"""
import pathlib, sys
p = pathlib.Path(__file__).resolve().parents[1] / "README.md"
t = p.read_text(encoding="utf-8")
must = ["NAO-FLASHABLE", "85,26% @04c4667", "162/190 @04c4667",
 "87,37% @04c4667", "166/190 @04c4667", "não ratificado",
 "88,95% @04c4667", "CI 7/7", "checkpoint-2026-12-27",
 "0/190", "72,11% stale", "82,11% refutado",
 "Runner Modal (pausado)", "docs/BUILD.md",
 "fastboot reboot recovery"]
must_not = ["placar em re-auditoria",
 "nenhuma porcentagem nova é afirmada",
 "sem SHA pinado aqui", "54/190", "37/190 =",
 "f043fc2", "51927585484", "flashável"]
# Stale 169: canonicos nao apresentam 169/88,95 como teto vigente;
# so como nao-ratificado (teto defensavel 166/87,37, regra 2).
raiz = p.parent
stale = ["teto offline " + "169/190", "teto offline " + "88,95%",
         "teto rotulado de " + "88,95%",
         "| " + "169/190 @04c4667 = 88,95% @04c4667 | teto rotulado"]
canon = ["AGENTS.md", "README.md", "docs/README.md",
         "docs/roadmap.md", "docs/GATES-E-PLACAR.md"]
stale_fails = [f"stale169 {c}: {s}" for c in canon for s in stale
               if s in (raiz / c).read_text(encoding="utf-8")]
fails = [f"ausente: {s}" for s in must if s not in t] + stale_fails
fails += [f"obsoleto presente: {s}" for s in must_not if s in t]
assert round(162/190*100, 2) == 85.26
assert round(166/190*100, 2) == 87.37
assert round(169/190*100, 2) == 88.95  # so como nao-ratificado
if fails:
    print("FAIL readme-status"); [print(" -", f) for f in fails]; sys.exit(1)
print(f"PASS readme-status pins={len(must)} obsoletos_ausentes={len(must_not)} offline=162/190@04c4667 HW=0")
