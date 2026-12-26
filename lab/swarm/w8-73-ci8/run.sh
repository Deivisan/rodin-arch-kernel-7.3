#!/bin/sh
set -eu
cd "$(dirname "$0")/../../.."
python3 -B lab/swarm/w8-73-ci8/ci8_check.py lab/swarm/w8-73-ci8/ci8_manifest.json
python3 -B -m unittest tests.test_swarm_w8_73_ci8 -v
