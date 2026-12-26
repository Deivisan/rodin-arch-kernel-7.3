#!/usr/bin/env python3
"""Checker offline counter10: valida fixtures, nunca executa HW.
Uso: python3 counter10_check.py [--json]"""
import json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from counter10_model import validar_plano  # noqa: E402
FIX = pathlib.Path(__file__).parent / "fixtures"

def main():
    resultados, ok = [], True
    for f in sorted(FIX.glob("*.json")):
        erros = validar_plano(json.loads(f.read_text()))
        conforme = (not erros) if f.name.startswith("pass_") else bool(erros)
        ok &= conforme
        resultados.append({"fixture": f.name, "erros": erros,
                           "conforme": conforme})
    if "--json" in sys.argv:
        print(json.dumps({"ok": ok, "nao_flashable": True, "hw_percent": 0,
                          "authorizes": False, "presenca": None,
                          "resultados": resultados}, indent=1))
    else:
        for r in resultados:
            print(("OK " if r["conforme"] else "FALHA ") + r["fixture"],
                  r["erros"] or "")
        print(f"{sum(r['conforme'] for r in resultados)}/{len(resultados)} conformes")
    return 0 if ok else 1

if __name__ == "__main__":
    raise SystemExit(main())
