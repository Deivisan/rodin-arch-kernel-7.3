#!/usr/bin/env bash
set -u
cd "$(dirname "$0")/../../.." || exit 2
python3 -B lab/swarm/w7-73-charger7/charger7_check.py \
  lab/swarm/w7-73-charger7/fixtures/pass-arbitragem-offline.json || exit 1
python3 -B -m unittest tests/test_swarm_w7_73_charger7.py -v
