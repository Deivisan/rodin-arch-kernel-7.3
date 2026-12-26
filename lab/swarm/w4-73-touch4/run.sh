#!/bin/sh
# Offline: pass deve passar; cada fail-* deve bloquear. Nenhum HW.
set -u; cd "$(dirname "$0")"; rc=0
python3 check_touch4.py fixtures/pass-desenho.json >/dev/null || { echo "FAIL pass"; rc=1; }
for f in fixtures/fail-*.json; do
  python3 check_touch4.py "$f" >/dev/null && { echo "FAIL nao bloqueou: $f"; rc=1; }
done
[ $rc -eq 0 ] && echo "run.sh OK: 1 pass + $(ls fixtures/fail-*.json | wc -l) fails bloqueados"
exit $rc
