#!/usr/bin/env bash
# Lane w3-73-ci3: manifesto canonico + workflow proposto, fail-closed.
set -euo pipefail
cd "$(dirname "$0")/../../.."
python3 -B lab/swarm/w3-73-ci3/check_ci3.py \
  lab/swarm/w3-73-ci3/manifest.json \
  lab/swarm/w3-73-ci3/proposed-mini-build.yml
