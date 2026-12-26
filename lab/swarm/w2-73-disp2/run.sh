#!/bin/sh
# w2-73-disp2: matriz canonica + fixtures pass (offline, sem HW).
set -eu
cd "$(dirname "$0")/../../.."
python3 lab/swarm/w2-73-disp2/check_sequencia.py \
  lab/swarm/w2-73-disp2/matriz.json \
  lab/swarm/w2-73-disp2/fixtures/pass_*.json
