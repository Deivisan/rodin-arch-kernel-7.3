#!/usr/bin/env bash
# Lane w1-73-ci: manifesto canonico + workflow proposto, fail-closed.
set -euo pipefail
cd "$(dirname "$0")/../../.."
python3 -B lab/swarm/w1-73-ci/check_ci.py \
  lab/swarm/w1-73-ci/manifest.json \
  lab/swarm/w1-73-ci/proposed-mini-build.yml
