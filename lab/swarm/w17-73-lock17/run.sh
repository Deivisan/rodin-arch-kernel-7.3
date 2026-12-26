#!/bin/sh
set -eu
cd "$(dirname "$0")/../../.."
python3 -B lab/swarm/w17-73-lock17/lock17_gen.py --check
python3 -B lab/swarm/w17-73-lock17/lock17_checker.py
python3 -B -m unittest tests/test_swarm_w17_73_lock17.py -v
