#!/usr/bin/env bash
# w1-73-import: valida pass (exit 0) e exige bloqueio de todas as fixtures fail.
set -u
cd "$(dirname "$0")"
python3 check_import.py fixtures/pass-inventario-offline.json >/dev/null || { echo "FAIL pass bloqueado"; exit 1; }
n=0
for f in fixtures/fail-*.json; do
  n=$((n+1))
  if python3 check_import.py "$f" >/dev/null; then echo "FAIL fixture passou: $f"; exit 1; fi
done
[ "$n" -ge 12 ] || { echo "FAIL fixtures fail=$n < 12"; exit 1; }
echo "OK w1-73-import pass + $n fixtures fail bloqueadas (sem push, NAO-FLASHABLE)"
