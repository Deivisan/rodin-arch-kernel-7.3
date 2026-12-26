#!/bin/sh
# Varre fixtures: pass-*.json rc=0, fail-*.json rc!=0. Offline, sem HW.
set -u
cd "$(dirname "$0")" || exit 2
rc=0
python3 scp7_absence_check.py contract.json || rc=1
for f in fixtures/pass-*.json; do
  python3 scp7_absence_check.py "$f" >/dev/null || { echo "FAIL esperado-pass: $f"; rc=1; }
done
for f in fixtures/fail-*.json; do
  if python3 scp7_absence_check.py "$f" >/dev/null; then
    echo "FAIL esperado-fail passou: $f"; rc=1
  fi
done
[ "$rc" -eq 0 ] && echo "PASS run.sh scp7 (contract + fixtures)"
exit "$rc"
