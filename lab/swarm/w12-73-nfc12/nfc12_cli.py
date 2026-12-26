"""CLI: rc 0 pass, 1 fail de desenho, 2 uso/ausente/JSON invalido."""
import json, sys
from nfc12_checker import validate

def main(argv):
    if len(argv) != 2:
        print("uso: nfc12_cli.py <desenho.json>", file=sys.stderr); return 2
    try:
        with open(argv[1], encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, ValueError) as exc:
        print(f"FAIL leitura: {exc}"); return 2
    errors = validate(doc)
    for e in errors: print(f"FAIL {e}")
    print("PASS" if not errors else f"FAIL {len(errors)} violacao(oes)")
    return 0 if not errors else 1

if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
