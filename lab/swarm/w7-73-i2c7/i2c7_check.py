#!/usr/bin/env python3
"""CLI fail-closed: rc 0 coerente, 1 reprovado, 2 uso/IO/JSON."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import i2c7_txn  # noqa: E402


def main(argv):
    if len(argv) != 2:
        print("uso: i2c7_check.py <plano.json>", file=sys.stderr)
        return 2
    try:
        with open(argv[1], encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, ValueError) as exc:
        print(f"erro: {exc}", file=sys.stderr)
        return 2
    errs = i2c7_txn.check(doc)
    for err in errs:
        print(f"FAIL: {err}")
    if errs:
        return 1
    print("OK: plano coerente offline (NAO-FLASHABLE, authorizes=false)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
