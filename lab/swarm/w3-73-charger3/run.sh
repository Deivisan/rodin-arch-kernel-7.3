#!/usr/bin/env bash
# w3-73-charger3: valida pass (exit 0) e exige bloqueio de todas as fixtures fail.
set -u
cd "$(dirname "$0")"
python3 check_charger3.py fixtures/pass-transicoes-offline.json >/dev/null || { echo "FAIL pass bloqueado"; exit 1; }
n=0
for f in fixtures/fail-*.json; do
  n=$((n+1))
  if python3 check_charger3.py "$f" >/dev/null; then echo "FAIL fixture passou: $f"; exit 1; fi
done
[ "$n" -ge 12 ] || { echo "FAIL fixtures fail=$n < 12"; exit 1; }
echo "OK w3-73-charger3 pass + $n fixtures fail bloqueadas (sem carga, NAO-FLASHABLE)"
