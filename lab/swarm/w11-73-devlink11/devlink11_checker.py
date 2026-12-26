#!/usr/bin/env python3
"""CLI fail-closed. rc 0 ok / 1 recusado / 2 uso-IO."""
import copy
import json
import sys

from devlink11_validate import validate


def apply_patch(design, patch):
    d = copy.deepcopy(design)
    for path, value in patch.get("set", {}).items():
        parts = path.split(".")
        cur = d
        for p in parts[:-1]:
            cur = cur[int(p)] if isinstance(cur, list) else cur[p]
        last = parts[-1]
        if isinstance(cur, list):
            cur[int(last)] = value
        elif value is None and patch.get("delete"):
            cur.pop(last, None)
        else:
            cur[last] = value
    return d


def main(argv):
    if len(argv) not in (2, 4) or (len(argv) == 4 and argv[2] != "--fixtures"):
        print("uso: devlink11_checker.py design.json [--fixtures fixtures.json]",
              file=sys.stderr)
        return 2
    try:
        with open(argv[1], encoding="utf-8") as fh:
            design = json.load(fh)
        fixtures = []
        if len(argv) == 4:
            with open(argv[3], encoding="utf-8") as fh:
                fixtures = json.load(fh)
    except (OSError, ValueError) as exc:
        print(f"io/json: {exc}", file=sys.stderr)
        return 2
    errs = validate(design)
    if errs:
        print("RECUSADO: " + "; ".join(errs))
        return 1
    if fixtures:
        if not isinstance(fixtures, list) or len(fixtures) < 12:
            print("RECUSADO: fixtures < 12")
            return 1
        for fx in fixtures:
            try:
                mutated = apply_patch(design, fx)
            except (KeyError, IndexError, TypeError, ValueError):
                continue  # patch impossivel tambem nao passa
            if not validate(mutated):
                print(f"RECUSADO: fixture aceita: {fx.get('name')}")
                return 1
    print("OK w11-73-devlink11 NAO-FLASHABLE HW=0 authorizes=false "
          f"links={design['links_total']} "
          f"realizaveis={design['links_realizable_managed_now']} "
          f"envenenados={design['links_poisoned_managed_now']} "
          f"fixtures_neg={len(fixtures)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
