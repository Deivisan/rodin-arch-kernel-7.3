#!/bin/sh
set -eu
cd "$(dirname "$0")/../../.."
python3 lab/swarm/w11-73-mfd11/mfd11_checker.py lab/swarm/w11-73-mfd11/matriz.json
for f in lab/swarm/w11-73-mfd11/fixtures/pass-*.json; do
  python3 lab/swarm/w11-73-mfd11/mfd11_checker.py "$f"
done
