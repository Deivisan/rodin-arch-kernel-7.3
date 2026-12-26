#!/bin/sh
set -eu
cd "$(dirname "$0")/../../.."
python3 -B lab/swarm/w12-73-placar12/check_placar12.py
python3 -B -m unittest tests.test_swarm_w12_73_placar12 -v
