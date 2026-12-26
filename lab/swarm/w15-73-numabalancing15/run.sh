#!/bin/sh
set -eu
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
python3 numabalancing15_checker.py matriz.json
python3 - <<'PY'
import json, pathlib, sys
sys.path.insert(0, ".")
import numabalancing15_checker as chk
fx = sorted(pathlib.Path("fixtures").glob("*.json"))
assert len(fx) >= 12, len(fx)
for f in fx:
    erros = chk.validar_fixture(json.loads(f.read_text()))
    assert bool(erros) == f.name.startswith("fail-"), (f.name, erros)
print(f"fixtures OK {len(fx)}")
PY
