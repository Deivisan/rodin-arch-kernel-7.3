#!/bin/sh
set -eu
cd "$(dirname "$0")/../../.."
python3 -B lab/swarm/w8-73-placar8/check_placar8.py
python3 -B -m unittest tests.test_swarm_w8_73_placar8 -v
