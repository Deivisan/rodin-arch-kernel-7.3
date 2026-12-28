#!/usr/bin/env python3
"""Fail-closed: README status so afirma o provado (checkpoint 28/12/2026).

Pins do README consolidado: placar real offline auditado
85,26% @04c4667 (162/190 @04c4667, teto 88,95% @04c4667), CI 7/7
verde no SHA auditado e no checkpoint 7ad134b (sem novo placar),
release checkpoint-2026-12-28, HW 0/190,
Modal pausado. NAO-FLASHABLE, HW=0; enforcement apenas.
"""
import pathlib, sys
p = pathlib.Path(__file__).resolve().parents[1] / "README.md"
t = p.read_text(encoding="utf-8")
must = ["NAO-FLASHABLE", "85,26% @04c4667", "162/190 @04c4667",
 "88,95% @04c4667", "CI 7/7", "checkpoint-2026-12-28", "7ad134b",
 "0/190", "72,11% stale", "82,11% refutado",
 "Runner Modal (pausado)", "docs/BUILD.md",
 "fastboot reboot recovery"]
must_not = ["checkpoint-2026-12-27", "placar em re-auditoria",
 "nenhuma porcentagem nova é afirmada",
 "sem SHA pinado aqui", "54/190", "37/190 =",
 "f043fc2", "51927585484", "flashável"]
fails = [f"ausente: {s}" for s in must if s not in t]
fails += [f"obsoleto presente: {s}" for s in must_not if s in t]
assert round(162/190*100, 2) == 85.26
assert round(169/190*100, 2) == 88.95
if fails:
    print("FAIL readme-status"); [print(" -", f) for f in fails]; sys.exit(1)
print(f"PASS readme-status pins={len(must)} obsoletos_ausentes={len(must_not)} offline=162/190@04c4667 HW=0")
