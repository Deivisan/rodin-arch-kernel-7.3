"""CLI do checker w12-73-drm12: exit 0 valido, 1 invalido, 2 uso/IO."""
import sys
from pathlib import Path

from drm12_checker import Drm12Error, validar_texto


def main(argv):
    if len(argv) != 2:
        print("uso: drm12_cli.py <arquivo.json>", file=sys.stderr)
        return 2
    try:
        texto = Path(argv[1]).read_text(encoding="utf-8")
    except OSError as exc:
        print(f"erro de leitura: {exc}", file=sys.stderr)
        return 2
    try:
        validar_texto(texto)
    except Drm12Error as exc:
        print(f"FAIL {argv[1]}: {exc}")
        return 1
    print(f"PASS {argv[1]} (BLOCKED, NAO-FLASHABLE, HW=0)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
