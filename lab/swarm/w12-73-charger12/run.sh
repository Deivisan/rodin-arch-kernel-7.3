#!/usr/bin/env bash
set -u
cd "$(dirname "$0")/../../.." || exit 2
fail=0
python3 -B lab/swarm/w12-73-charger12/charger12_check.py \
  lab/swarm/w12-73-charger12/fixtures/pass-ignorepkg-travado.json || fail=1
for f in lab/swarm/w12-73-charger12/fixtures/fail-*.json; do
  if python3 -B lab/swarm/w12-73-charger12/charger12_check.py "$f" >/dev/null; then
    echo "FAIL-inesperado-pass: $f"; fail=1
  fi
done
python3 -B -m unittest tests/test_swarm_w12_73_charger12.py || fail=1
exit "$fail"
