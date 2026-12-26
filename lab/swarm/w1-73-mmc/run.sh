#!/bin/sh
# w1-73-mmc offline: checker + testes. NAO-FLASHABLE, sem HW, sem push.
set -eu
cd "$(dirname "$0")/../../.."
python3 -B lab/swarm/w1-73-mmc/check_mmc.py
python3 -B -m unittest tests/test_swarm_w1_73_mmc.py -v
