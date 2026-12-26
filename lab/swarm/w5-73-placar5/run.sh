#!/bin/sh
set -eu
cd "$(dirname "$0")/../../.."
python3 -B lab/swarm/w5-73-placar5/check_placar5.py
python3 -B -m unittest tests.test_swarm_w5_73_placar5 -v
