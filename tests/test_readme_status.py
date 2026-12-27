#!/usr/bin/env python3
"""Fail-closed: README status so afirma o provado (noite-0650).

Pins do README em re-auditoria: placar pin 54/190, estrito
37/190, HW 0/190, 82,11% refutado, Modal pausado. Sem SHA
pinado (apodrece a cada push, dito no proprio README).
NAO-FLASHABLE, HW=0; enforcement apenas, zero celula.
"""
import pathlib, sys
p = pathlib.Path(__file__).resolve().parents[1] / "README.md"
t = p.read_text(encoding="utf-8")
must = ["NAO-FLASHABLE", "placar em re-auditoria",
 "0/190", "54/190", "37/190 = 19,47%",
 "nenhuma porcentagem nova é afirmada",
 "sem SHA pinado aqui", "Runner Modal (pausado)",
 "fastboot reboot recovery"]
must_not = ["54/190 = 28,42%", "EM ANDAMENTO", "f043fc2",
 "51927585484", "flashável", "CI verde completo no HEAD"]
fails = [f"ausente: {s}" for s in must if s not in t]
fails += [f"obsoleto presente: {s}" for s in must_not if s in t]
assert round(37/190*100, 2) == 19.47
if fails:
    print("FAIL readme-status"); [print(" -", f) for f in fails]; sys.exit(1)
print(f"PASS readme-status pins={len(must)} obsoletos_ausentes={len(must_not)} pin=54/190 estrito=37/190 HW=0")
