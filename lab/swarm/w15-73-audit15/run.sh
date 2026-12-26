#!/bin/sh
set -eu
cd "$(dirname "$0")/../../.."
python3 -B lab/swarm/w15-73-audit15/audit15_gen.py --check
python3 -B lab/swarm/w15-73-audit15/audit15_checker.py
python3 -B -m unittest tests/test_swarm_w15_73_audit15.py -v
