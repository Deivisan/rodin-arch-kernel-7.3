#!/usr/bin/env python3
"""Checker fail-closed w12-73-placar12: rc=0 PASS, rc=3 BLOCKED."""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from placar12_audit import validate  # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent


def load(p):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception as exc:  # fail-closed
        return {"__erro__": str(exc)}


def main():
    errors = []
    manifest = load(HERE / "manifest.json")
    errors += [f"manifest: {e}" for e in validate(manifest)]
    fixtures = sorted((HERE / "fixtures").glob("*.json"))
    if len([f for f in fixtures if f.name.startswith("fail-")]) < 12:
        errors.append("fixtures fail < 12")
    for f in fixtures:
        errs = validate(load(f))
        if f.name.startswith("pass-") and errs:
            errors.append(f"{f.name}: pass rejeitado {errs}")
        if f.name.startswith("fail-") and not errs:
            errors.append(f"{f.name}: fail aceito (inflacao passou)")
    if errors:
        print("BLOCKED w12-73-placar12")
        for e in errors:
            print(" -", e)
        return 3
    print("PASS w12-73-placar12 offline=54/190 pct_x100=2842 hw=0/190 "
          f"vetores={len(manifest['vectors'])} credito=0 NAO-FLASHABLE authorizes=false")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
