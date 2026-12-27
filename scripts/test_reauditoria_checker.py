#!/usr/bin/env python3
"""Teste focado + mutantes. Rodar: python3 test_reauditoria_checker.py"""
import copy, json, os, sys
from reauditoria_checker import (EXPECTED, LEDGER_PATH, afirmar_itemizado,
                                 derive_ledger, eligibility, recount)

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

# --- ledger pin/estrito itemizado (fail-closed, sem inventar celulas) ---
real = json.load(open(LEDGER_PATH))
d = derive_ledger(real)
check("ledger real NAO-ITEMIZADO deriva 0/0 != alegado 54/37",
      d["estado"] == "NAO-ITEMIZADO" and not d["itemizado"]
      and (d["pin_derivado"], d["estrito_derivado"]) == (0, 0)
      and d["alegado"] == {"pin": 54, "estrito": 37}
      and d["pin_menos_estrito_nao_nomeadas"] == 17)
def reprova(fn):
    try:
        fn(); return False
    except ValueError:
        return True
check("afirmar 54/37 itemizado c/ ledger vazio reprova",
      reprova(lambda: afirmar_itemizado(real)))
m = copy.deepcopy(real); m["estado"] = "ITEMIZADO"
check("mutante estado ITEMIZADO c/ contagem divergente reprova",
      reprova(lambda: derive_ledger(m)))
sha = "a" * 40
sint = {"schema": 1, "estado": "ITEMIZADO", "total": 190, "hw": 0,
        "alegado": {"pin": 2, "estrito": 1},
        "celulas_pin": [{"celula": "usb:dt", "prova": "ci-dtbs run 1", "sha": sha},
                        {"celula": "ufs:dt", "prova": "ci-dtbs run 1", "sha": sha}],
        "celulas_estrito": [{"celula": "usb:dt", "prova": "ci-dtbs run 1", "sha": sha}]}
check("sintetico 2/1 deriva e afirma itemizado",
      afirmar_itemizado(copy.deepcopy(sint))["itemizado"])
m = copy.deepcopy(sint); m["alegado"]["pin"] = 3
check("mutante alegado 3 != derivado 2 reprova", reprova(lambda: derive_ledger(m)))
m = copy.deepcopy(sint); m["celulas_pin"].append(dict(m["celulas_pin"][0]))
check("mutante celula duplicada reprova", reprova(lambda: derive_ledger(m)))
m = copy.deepcopy(sint); m["celulas_pin"][0]["sha"] = "curto"
check("mutante sha nao-40hex reprova", reprova(lambda: derive_ledger(m)))
m = copy.deepcopy(sint); m["celulas_estrito"][0]["celula"] = "nfc:dt"
check("mutante estrito fora do pin reprova", reprova(lambda: derive_ledger(m)))
m = copy.deepcopy(sint); m["celulas_pin"][0]["prova"] = "  "
check("mutante prova vazia reprova", reprova(lambda: derive_ledger(m)))

print(f"{passed}/{passed + failed} testes (incl. mutantes)")
sys.exit(1 if failed else 0)
