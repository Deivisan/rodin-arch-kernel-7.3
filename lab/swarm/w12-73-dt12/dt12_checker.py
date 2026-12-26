#!/usr/bin/env python3
"""CLI dt12: rc 0 ok / 1 recusado / 2 uso-IO."""
import copy
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dt12_validate import Refused, validate  # noqa: E402


def _apply(design, fx):
    d = copy.deepcopy(design)
    node = d
    for seg in fx["path"][:-1]:
        node = node[seg]
    if fx["op"] == "set":
        node[fx["path"][-1]] = fx["value"]
    elif fx["op"] == "delete":
        del node[fx["path"][-1]]
    elif fx["op"] == "append":
        node[fx["path"][-1]].append(fx["value"])
    else:
        raise Refused(f"op desconhecida {fx['op']}")
    return d


def main(argv):
    args, fixtures, rest = [], None, argv[1:]
    while rest:
        if rest[0] == "--fixtures":
            if len(rest) < 2:
                return 2
            fixtures, rest = rest[1], rest[2:]
        elif rest[0].startswith("--"):
            return 2
        else:
            args.append(rest[0])
            rest = rest[1:]
    if len(args) != 1:
        print("uso: dt12_checker.py design.json [--fixtures fixtures.json]",
              file=sys.stderr)
        return 2
    try:
        design = json.loads(Path(args[0]).read_text())
        fx_list = json.loads(Path(fixtures).read_text()) if fixtures else []
    except (OSError, ValueError) as e:
        print(f"io/parse: {e}", file=sys.stderr)
        return 2
    try:
        validate(design)
        for fx in fx_list:
            try:
                validate(_apply(design, fx))
            except Refused:
                continue
            print(f"fixture NAO recusada: {fx['name']}", file=sys.stderr)
            return 1
    except Refused as e:
        print(f"recusado: {e}", file=sys.stderr)
        return 1
    print(f"ok: 44 fixes travados, {len(fx_list)} fixtures recusadas, "
          "authorizes=false hw=0 NAO-FLASHABLE")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
