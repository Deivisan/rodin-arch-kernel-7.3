#!/bin/sh
# w3-73-placar3: checker + testes (offline, NAO-FLASHABLE, sem hardware)
set -eu
cd "$(dirname "$0")/../../.."
python3 lab/swarm/w3-73-placar3/check_placar3.py
python3 -m unittest tests.test_swarm_w3_73_placar3 -v
