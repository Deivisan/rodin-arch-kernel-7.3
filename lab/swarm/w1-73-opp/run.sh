#!/bin/sh
# Confere fixtures: pass rc=0, cada fail-* rc!=0. Offline, sem HW.
set -eu
cd "$(dirname "$0")"
python3 check_w1_73_opp.py fixtures/pass.json >/dev/null
python3 check_w1_73_opp.py plano.json >/dev/null
n=0
for f in fixtures/fail-*.json; do
    if python3 check_w1_73_opp.py "$f" >/dev/null; then
        echo "FAIL: $f passou e nao devia" >&2
        exit 1
    fi
    n=$((n + 1))
done
echo "run.sh OK: pass+plano rc=0, $n fixtures fail rc!=0"
