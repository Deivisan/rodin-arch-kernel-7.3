#!/usr/bin/env bash
# Lane w4-73-ci4: manifesto canonico + workflow proposto, fail-closed.
set -euo pipefail
cd "$(dirname "$0")/../../.."
python3 -B lab/swarm/w4-73-ci4/check_ci4.py \
  lab/swarm/w4-73-ci4/manifest.json \
  lab/swarm/w4-73-ci4/proposed-mini-build.yml
