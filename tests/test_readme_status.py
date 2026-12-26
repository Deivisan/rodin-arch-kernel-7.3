#!/usr/bin/env python3
"""Fail-closed: README status so afirma o provado (lanes 26-29, f043fc2)."""
import pathlib, sys
p = pathlib.Path(__file__).resolve().parents[1] / "README.md"
t = p.read_text(encoding="utf-8")
must = ["NAO-FLASHABLE","f043fc2","51927585484","EM ANDAMENTO",
 "54/190 = 28,42%","HW 0/190","43 das 54","11 seguem unattributed",
 "0001–0128","34.175.488","54.733","1.467 linhas","42/42",
 "0/6 PASS","G5","fastboot reboot recovery","nunca houve run verde completo"]
must_not = ["033dbd7 (metodologia","51920647052, 2 jobs","48.865","208 nós",
 "23.906.312","1.462 linhas","CI verde","flashável","6 símbolos `=m` órfãos que reprovam"]
fails = [f"ausente: {s}" for s in must if s not in t]
fails += [f"obsoleto presente: {s}" for s in must_not if s in t]
assert round(54/190*100,2)==28.42 and 43+11==54
if fails:
    print("FAIL readme-status"); [print(" -",f) for f in fails]; sys.exit(1)
print(f"PASS readme-status pins={len(must)} obsoletos_ausentes={len(must_not)} placar=54/190=28,42% HW=0")
