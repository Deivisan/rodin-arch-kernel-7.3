#!/usr/bin/env bash
# w2-73-audio2: valida pass (exit 0) e exige bloqueio de todas as fixtures fail.
set -u
cd "$(dirname "$0")"
python3 check_audio2.py fixtures/pass-criterios-offline.json >/dev/null || { echo "FAIL pass bloqueado"; exit 1; }
n=0
for f in fixtures/fail-*.json; do
  n=$((n+1))
  if python3 check_audio2.py "$f" >/dev/null; then echo "FAIL fixture passou: $f"; exit 1; fi
done
[ "$n" -ge 12 ] || { echo "FAIL fixtures fail=$n < 12"; exit 1; }
echo "OK w2-73-audio2 pass + $n fixtures fail bloqueadas (sem DL0, NAO-FLASHABLE)"
