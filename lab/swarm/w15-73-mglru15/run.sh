#!/bin/sh
set -eu
cd "$(dirname "$0")/../../.."
python3 -B lab/swarm/w15-73-mglru15/mglru15_gen.py --check
python3 -B lab/swarm/w15-73-mglru15/mglru15_checker.py
python3 -B -m unittest tests/test_swarm_w15_73_mglru15.py -v
