#!/bin/sh
set -eu
export PYTHONDONTWRITEBYTECODE=1
cd "$(dirname "$0")/../../.."
for f in lab/swarm/w7-73-regulator7/fixtures/pass_*.json; do
  python3 lab/swarm/w7-73-regulator7/regulator7_checker.py "$f" >/dev/null
done
for f in lab/swarm/w7-73-regulator7/fixtures/fail_*.json; do
  if python3 lab/swarm/w7-73-regulator7/regulator7_checker.py "$f" >/dev/null; then
    echo "FAIL fixture passou: $f" >&2
    exit 1
  fi
done
python3 -m unittest tests.test_swarm_w7_73_regulator7 -v
