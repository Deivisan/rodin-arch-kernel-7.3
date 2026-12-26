#!/usr/bin/env python3
"""Checker offline reset10: valida fixtures de desenho, nunca executa HW.
Uso: python3 reset10_check.py [--json]  (exit 0 = todas conforme esperado)"""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from reset10_model import validar_plano  # noqa: E402

FIX = pathlib.Path(__file__).parent / "fixtures"


def main():
    resultados = []
    ok = True
    for f in sorted(FIX.glob("*.json")):
        plano = json.loads(f.read_text())
        erros = validar_plano(plano)
        esperado_pass = f.name.startswith("pass_")
        conforme = (not erros) if esperado_pass else bool(erros)
        ok &= conforme
        resultados.append({"fixture": f.name, "erros": erros, "conforme": conforme})
    if "--json" in sys.argv:
        print(json.dumps({"ok": ok, "nao_flashable": True, "hw_percent": 0,
                          "authorizes": False, "resultados": resultados}, indent=1))
    else:
        for r in resultados:
            print(("OK " if r["conforme"] else "FALHA ") + r["fixture"],
                  r["erros"] or "")
        print(f"{sum(r['conforme'] for r in resultados)}/{len(resultados)} conformes")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
