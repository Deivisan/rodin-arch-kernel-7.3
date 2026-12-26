#!/usr/bin/env python3
"""Checker fail-closed placar5: manifest + fixtures. rc=0 PASS, rc=3 BLOCKED."""
import json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from placar5_core import check_manifest

HERE = pathlib.Path(__file__).parent

def main():
    errs = check_manifest(json.loads((HERE / "manifest.json").read_text()))
    fx = sorted((HERE / "fixtures").glob("*.json"))
    n_fail = 0
    for f in fx:
        e = check_manifest(json.loads(f.read_text()))
        if f.name.startswith("pass-") and e:
            errs.append(f"fixture {f.name} devia passar: {e}")
        if f.name.startswith("fail-"):
            n_fail += 1
            if not e:
                errs.append(f"fixture {f.name} devia falhar e passou")
    if n_fail < 12:
        errs.append(f"fixtures negativas {n_fail} < 12")
    if errs:
        print("BLOCKED placar5 (NAO-FLASHABLE, authorizes=false)")
        for e in errs:
            print(" -", e)
        return 3
    print(f"PASS placar5: 54/190=28,42% offline, HW 0/190, "
          f"{len(fx)} fixtures ({n_fail} negativas), NAO-FLASHABLE")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
