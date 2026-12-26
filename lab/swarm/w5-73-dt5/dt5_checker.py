#!/usr/bin/env python3
"""checker w5-73-dt5 fail-closed. rc 0 ok / 1 recusado / 2 uso-IO.

Uso: dt5_checker.py design.json [--fixtures fixtures.json]
Fixtures: lista de {"id":..., "mutacao": <design adulterado>} -- todas
devem ser RECUSADAS; qualquer uma aceita reprova (rc 1).
NAO-FLASHABLE HW=0 authorizes=False sempre. So stdlib, so JSON.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dt5_validate import validate  # noqa: E402


def main(argv):
    args = [a for a in argv[1:] if not a.startswith("--")]
    fixtures_path = None
    if "--fixtures" in argv:
        i = argv.index("--fixtures")
        if i + 1 >= len(argv):
            print("uso: dt5_checker.py design.json [--fixtures f.json]",
                  file=sys.stderr)
            return 2
        fixtures_path = argv[i + 1]
        args = [a for a in args if a != fixtures_path]
    if len(args) != 1:
        print("uso: dt5_checker.py design.json [--fixtures f.json]",
              file=sys.stderr)
        return 2
    try:
        design = json.loads(Path(args[0]).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"IO/JSON: {e}", file=sys.stderr)
        return 2
    errs = validate(design)
    if errs:
        for e in errs:
            print(f"RECUSADO: {e}", file=sys.stderr)
        return 1
    if fixtures_path:
        try:
            fixtures = json.loads(
                Path(fixtures_path).read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            print(f"IO/JSON fixtures: {e}", file=sys.stderr)
            return 2
        if not isinstance(fixtures, list) or len(fixtures) < 12:
            print("RECUSADO: fixtures < 12", file=sys.stderr)
            return 1
        for fx in fixtures:
            if not isinstance(fx, dict) or "mutacao" not in fx \
                    or not validate(fx["mutacao"]):
                print(f"RECUSADO: fixture aceita {fx.get('id')!r}",
                      file=sys.stderr)
                return 1
        print(f"ok: design valido, {len(fixtures)} fixtures recusadas, "
              "authorizes=false hw=0 NAO-FLASHABLE")
    else:
        print("ok: design valido, authorizes=false hw=0 NAO-FLASHABLE")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
