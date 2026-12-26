#!/usr/bin/env python3
"""CLI w13. rc 0=PASS_NO_GO, 1=FAIL, 2=erro de leitura/uso."""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from checkpatch13_model import carregar_bundle, validar_bundle  # noqa: E402

AQUI = pathlib.Path(__file__).resolve().parent


def main(argv):
    try:
        if not argv:
            bundle = carregar_bundle(AQUI)
        elif len(argv) == 2 and argv[0] == "--bundle":
            bundle = json.loads(pathlib.Path(argv[1]).read_text(encoding="utf-8"))
        else:
            print("uso: checkpatch13_checker.py [--bundle fixture.json]")
            return 2
    except (OSError, ValueError) as exc:
        print(f"ERRO leitura: {exc} authorizes=false hw=0 NAO-FLASHABLE")
        return 2
    erros = validar_bundle(bundle)
    if erros:
        print("FAIL " + ",".join(erros) + " authorizes=false hw=0 NAO-FLASHABLE")
        return 1
    print("PASS_NO_GO contagens=null estado=AUSENTE vigente=false "
          "authorizes=false hw=0 NAO-FLASHABLE")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
