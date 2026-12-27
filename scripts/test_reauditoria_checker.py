#!/usr/bin/env python3
"""Teste focado + mutantes. Rodar: python3 test_reauditoria_checker.py"""
import copy, sys
from reauditoria_checker import EXPECTED, eligibility, recount

README = ("os 82,11% (156/190) divulgados em auditoria externa\n"
          "o pin\nna main é 54/190 e o auditado estrito é 37/190 = 19,47%.\n"
          "Hardware segue **0/190**.")
ROADMAP = "Estado: **28,42% offline (54/190 células), HW 0/190, NAO-FLASHABLE.**"
HEAD = "524f775795c9124a2315f62b9cb7282524b0f93b"
ok_runs = [{"name": w, "status": "completed", "conclusion": "success",
            "head_sha": HEAD} for w in EXPECTED]

passed = failed = 0
def check(name, cond):
    global passed, failed
    print(("PASS " if cond else "FAIL ") + name)
    passed, failed = passed + bool(cond), failed + (not cond)

# --- focados ---
r = recount(README, ROADMAP)
check("reconta pin54/estrito37/refutado156/hw0", (r["pin"], r["estrito"], r["refutado"], r["hw"]) == (54, 37, 156, 0))
check("baseline+roadmap conferem", r["confere_baseline"] and r["roadmap_confere_pin"])
check("7/7 verde HEAD parado = elegivel", eligibility(HEAD, HEAD, ok_runs)["elegivel"])
check("sem credito implicito: verdes 7/7", eligibility(HEAD, HEAD, ok_runs)["verdes"] == "7/7")

# --- mutantes (cada um DEVE quebrar elegibilidade/recontagem) ---
m = copy.deepcopy(ok_runs); m[1]["status"], m[1]["conclusion"] = "in_progress", None
check("mutante ci-build in_progress -> nao elegivel", not eligibility(HEAD, HEAD, m)["elegivel"])
m = copy.deepcopy(ok_runs); m[2]["conclusion"] = "failure"
check("mutante ci-dtbs failure -> nao elegivel", not eligibility(HEAD, HEAD, m)["elegivel"])
m = [x for x in ok_runs if x["name"] != "qemu-smoke"]
check("mutante qemu missing -> nao elegivel 6/7",
      not eligibility(HEAD, HEAD, m)["elegivel"] and eligibility(HEAD, HEAD, m)["verdes"] == "6/7")
check("mutante HEAD movido -> nao elegivel",
      not eligibility(HEAD, "65df6610000000000000000000000000000000aa", ok_runs)["elegivel"])
m = copy.deepcopy(ok_runs); [x.update(head_sha="65df661" + "0" * 33) for x in m]
check("mutante CI de outro HEAD -> nao elegivel", not eligibility(HEAD, HEAD, m)["elegivel"])
check("mutante pin 54->55 detectado", recount(README.replace("54/190", "55/190"))["confere_baseline"] is False)
try:
    recount(README.replace("37/190", "37/191")); check("mutante denominador 191 rejeitado", False)
except ValueError:
    check("mutante denominador 191 rejeitado", True)
try:
    recount("sem placar"); check("mutante fonte sem padrao fail-closed", False)
except ValueError:
    check("mutante fonte sem padrao fail-closed", True)

print(f"{passed}/{passed + failed} testes (incl. 8 mutantes)")
sys.exit(1 if failed else 0)
