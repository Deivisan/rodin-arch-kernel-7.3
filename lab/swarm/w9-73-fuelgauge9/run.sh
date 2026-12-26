#!/usr/bin/env bash
set -u
cd "$(dirname "$0")/../../.." || exit 2
python3 -B lab/swarm/w9-73-fuelgauge9/fuelgauge9_check.py \
  lab/swarm/w9-73-fuelgauge9/fixtures/pass-coulomb-sintetico.json
