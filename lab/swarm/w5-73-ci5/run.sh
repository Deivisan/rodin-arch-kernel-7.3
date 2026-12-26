#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../../.."
python3 -B lab/swarm/w5-73-ci5/ci5_check.py \
  lab/swarm/w5-73-ci5/ci5_manifest.json \
  lab/swarm/w5-73-ci5/proposed-mini-build.yml
python3 -B -m unittest tests.test_swarm_w5_73_ci5 -v
