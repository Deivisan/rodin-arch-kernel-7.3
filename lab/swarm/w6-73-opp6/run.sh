#!/bin/sh
set -eu
cd "$(dirname "$0")"
python3 -B opp6_check.py plano.json
python3 -B opp6_check.py fixtures/pass.json
for f in fixtures/fail-*.json; do
  if python3 -B opp6_check.py "$f" >/dev/null 2>&1; then
    echo "FAIL fixture negativa aceita: $f"; exit 1
  fi
done
echo "PASS run.sh opp6 (1 pass + negativas rejeitadas)"
