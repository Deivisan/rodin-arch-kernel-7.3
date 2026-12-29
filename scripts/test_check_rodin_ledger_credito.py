#!/usr/bin/env python3
"""Teste + mutantes do credito de ledger. Rodar da raiz do repo:
python3 scripts/test_check_rodin_ledger_credito.py"""
import copy
import importlib.util
import os
import sys

_aqui = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location(
    "ledger_credito", os.path.join(_aqui, "check-rodin-ledger-credito.py"))
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
validar, EXPECTED = _mod.validar, _mod.EXPECTED
ROOT = os.path.dirname(_aqui)  # raiz da main
SHA = "06681ae43ee9e0d5f7c74994568aa6e05cb9d9d8"
ART = "scripts/check-rodin-ledger-credito.py"  # artefato real na main

base = {"provado": 1, "teto": 166, "hw": 0, "main_sha": SHA,
        "celulas": [{"celula": "ledger:credito", "tipo": "offline",
                     "artefato": ART, "sha": SHA,
                     "reauditoria": "vigia-0405 lane10"}],
        "d8": {"name": "kernel-d8", "status": "completed",
               "conclusion": "success", "head_sha": SHA},
        "ci": [{"name": w, "status": "completed", "conclusion": "success",
                "head_sha": SHA} for w in EXPECTED]}

passed = failed = 0


def check(nome, cond):
    global passed, failed
    print(("PASS " if cond else "FAIL ") + nome)
    passed, failed = passed + bool(cond), failed + (not cond)


def reprova(mut):
    m = copy.deepcopy(base)
    mut(m)
    return bool(validar(m, ROOT))


check("base 1 celula artefato+D8 mesmo SHA+reauditoria valida",
      validar(copy.deepcopy(base), ROOT) == [])
check("hosted vazio + D8 success valida (D8-only, hosted nao credita)",
      validar({**copy.deepcopy(base), "ci": []}, ROOT) == [])
# mutantes: cada um DEVE reprovar
check("mutante teto 169 como provado reprova",
      reprova(lambda m: m.update(provado=169)))
check("mutante teto 169 nao ratificado reprova (defensavel=166)",
      reprova(lambda m: m.update(teto=169)))
check("mutante teto 167 acima do defensavel reprova",
      reprova(lambda m: m.update(teto=167)))
check("mutante provado 163 (>162) reprova",
      reprova(lambda m: m.update(provado=163)))
check("mutante celula hw sem prova reprova (HW=0)",
      reprova(lambda m: m["celulas"][0].update(tipo="hw")))
check("mutante hw=1 reprova", reprova(lambda m: m.update(hw=1)))
check("mutante sha curto 7 reprova",
      reprova(lambda m: m["celulas"][0].update(sha=SHA[:7])))
check("mutante sha prefixo 1char reprova",
      reprova(lambda m: m["celulas"][0].update(sha=SHA[:1])))
check("mutante sha vazio reprova",
      reprova(lambda m: m["celulas"][0].update(sha="")))
check("mutante main_sha curto reprova",
      reprova(lambda m: m.update(main_sha=SHA[:7])))
check("mutante CI parcial 6/7 reprova",
      reprova(lambda m: m.update(ci=m["ci"][:-1])))
check("mutante CI duplicado no lugar do 7o reprova",
      reprova(lambda m: m["ci"].__setitem__(6, dict(m["ci"][0]))))
check("mutante CI head_sha vazio reprova",
      reprova(lambda m: m["ci"][0].update(head_sha="")))
check("mutante CI head_sha prefixo reprova",
      reprova(lambda m: m["ci"][0].update(head_sha=SHA[:7])))
check("mutante CI outro SHA reprova",
      reprova(lambda m: m["ci"][0].update(head_sha="a" * 40)))
check("mutante CI failure reprova",
      reprova(lambda m: m["ci"][0].update(conclusion="failure")))
check("mutante artefato ausente na main reprova",
      reprova(lambda m: m["celulas"][0].update(
          artefato="scripts/nao-existe-ledger.py")))
check("mutante artefato ../ fora da main reprova",
      reprova(lambda m: m["celulas"][0].update(artefato="../fora.py")))
check("mutante sem reauditoria reprova",
      reprova(lambda m: m["celulas"][0].update(reauditoria="  ")))
check("mutante provado != itemizado reprova",
      reprova(lambda m: m.update(provado=2)))
check("mutante celula duplicada reprova",
      reprova(lambda m: (m["celulas"].append(dict(m["celulas"][0])),
                         m.update(provado=2))))
check("mutante teto < provado reprova",
      reprova(lambda m: m.update(teto=0)))
check("mutante sem d8 reprova (hosted 7/7 nao credita sozinho)",
      reprova(lambda m: m.pop("d8")))
check("mutante d8 failure reprova",
      reprova(lambda m: m["d8"].update(conclusion="failure")))
check("mutante d8 in_progress reprova",
      reprova(lambda m: m["d8"].update(status="in_progress",
                                       conclusion=None)))
check("mutante d8 outro SHA reprova",
      reprova(lambda m: m["d8"].update(head_sha="a" * 40)))
check("mutante d8 nome errado reprova",
      reprova(lambda m: m["d8"].update(name="ci-build")))
check("mutante hosted in_progress reprova (prova pendente)",
      reprova(lambda m: m["ci"][0].update(status="in_progress",
                                          conclusion=None)))
check("mutante hosted nao-dict reprova",
      reprova(lambda m: m.update(ci=[42])))

print(f"{passed}/{passed + failed} testes (incl. mutantes)")
sys.exit(1 if failed else 0)
