#!/bin/sh
# Fail-closed: pass rc=0, cada fail-*.json rc=1. Sem HW/flash/rede.
set -eu
cd "$(dirname "$0")"
python3 -B check_w3_73_opp3.py plano.json
python3 -B check_w3_73_opp3.py fixtures/pass.json
for f in fixtures/fail-*.json; do
  if python3 -B check_w3_73_opp3.py "$f" >/dev/null; then
    echo "FAIL fixture aceita indevidamente: $f" >&2; exit 1
  fi
done
echo "PASS run.sh w3-73-opp3 (1 pass + fails rejeitados)"
