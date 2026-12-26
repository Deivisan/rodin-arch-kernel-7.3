#!/bin/sh
# w8-73-import8: checker no example + testes da lane (offline, HW=0).
set -eu
cd "$(dirname "$0")/../../.."
export PYTHONDONTWRITEBYTECODE=1
python3 lab/swarm/w8-73-import8/import8_checker.py \
  lab/swarm/w8-73-import8/evidence.example.json
python3 -m unittest tests.test_swarm_w8_73_import8 -v
