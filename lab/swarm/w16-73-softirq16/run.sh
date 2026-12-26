#!/bin/sh
set -eu
cd "$(dirname "$0")/../../.."
python3 -B lab/swarm/w16-73-softirq16/softirq16_check.py lab/swarm/w16-73-softirq16/inventario.json
python3 -B -m unittest tests/test_swarm_w16_73_softirq16.py -v
