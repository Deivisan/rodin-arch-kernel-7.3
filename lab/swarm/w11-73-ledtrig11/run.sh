#!/bin/sh
# Offline apenas: checker + testes. Sem HW, sem flash, sem push.
set -eu
cd "$(dirname "$0")/../../.."
python3 -B lab/swarm/w11-73-ledtrig11/ledtrig11_check.py
python3 -B -m unittest tests/test_swarm_w11_73_ledtrig11.py -v
