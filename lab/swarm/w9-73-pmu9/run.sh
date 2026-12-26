#!/bin/sh
# w9-73-pmu9 offline: checker + testes. NAO-FLASHABLE, sem hardware.
set -eu
cd "$(dirname "$0")/../../.."
python3 -B lab/swarm/w9-73-pmu9/pmu9_checker.py
python3 -B -m unittest tests/test_swarm_w9_73_pmu9.py -v
