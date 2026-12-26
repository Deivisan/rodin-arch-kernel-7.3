#!/bin/sh
# w3-73-disp3: matriz canonica + fixtures pass (offline, sem HW).
set -eu
cd "$(dirname "$0")/../../.."
python3 lab/swarm/w3-73-disp3/check_fusao.py \
  lab/swarm/w3-73-disp3/matriz.json \
  lab/swarm/w3-73-disp3/fixtures/pass_*.json
