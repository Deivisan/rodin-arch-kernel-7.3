#!/usr/bin/env python3
"""CLI w10-73-nvmem10: 0 PASS, 1 FAIL, 2 entrada ilegivel (fail-closed).
NAO-FLASHABLE, HW=0. Nao le/escreve NVRAM, nao abre dispositivo."""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from nvmem10_model import validar_plano  # noqa: E402


def main(argv):
    if len(argv) != 2:
        print("uso: nvmem10_check.py <plano.json>", file=sys.stderr)
        return 2
    try:
        plano = json.loads(pathlib.Path(argv[1]).read_text())
    except (OSError, ValueError) as exc:
        print(f"FAIL entrada_ilegivel:{exc}")
        return 2
    erros = validar_plano(plano)
    if erros:
        for e in erros:
            print(f"FAIL {e}")
        return 1
    print("PASS w10-73-nvmem10 NAO-FLASHABLE HW=0 authorizes=false")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
