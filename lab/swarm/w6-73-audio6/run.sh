#!/usr/bin/env bash
# w6-73-audio6: valida pass (exit 0) e exige bloqueio de todas as
# fixtures fail.
set -u
cd "$(dirname "$0")"
python3 audio6_checker.py fixtures/pass-modelo-formal-offline.json \
  >/dev/null || { echo "FAIL pass bloqueado"; exit 1; }
n=0
for f in fixtures/fail-*.json; do
  n=$((n+1))
  if python3 audio6_checker.py "$f" >/dev/null; then
    echo "FAIL fixture passou: $f"; exit 1
  fi
done
[ "$n" -ge 12 ] || { echo "FAIL fixtures fail=$n < 12"; exit 1; }
echo "OK w6-73-audio6 pass + $n fixtures fail bloqueadas (sem DL0/DL1, NAO-FLASHABLE)"
