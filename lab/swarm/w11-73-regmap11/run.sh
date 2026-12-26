#!/bin/sh
# Matriz canonica + fixtures pass (offline, BLOCKED, HW=0).
set -eu
cd "$(dirname "$0")"
python3 regmap11_checker.py matriz.json
for f in fixtures/pass_*.json; do
  python3 regmap11_checker.py "$f"
done
