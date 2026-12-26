#!/bin/sh
set -eu
cd "$(dirname "$0")/../../.."
python3 lab/swarm/w9-73-mediac9/mediac9_gen.py
python3 lab/swarm/w9-73-mediac9/mediac9_checker.py
python3 -m unittest tests.test_swarm_w9_73_mediac9
