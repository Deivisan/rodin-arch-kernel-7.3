#!/usr/bin/env bash
# ci13 (NAO-FLASHABLE, HW=0): valida manifesto + proposta (sem aplicar).
set -euo pipefail
cd "$(dirname "$0")/../../.."
python3 -B lab/swarm/w13-73-ci13/ci13_check.py \
  lab/swarm/w13-73-ci13/ci13_manifest.json \
  lab/swarm/w13-73-ci13/proposed
python3 -B -m unittest discover -s tests -p 'test_swarm_w13_73_ci13.py' -v
