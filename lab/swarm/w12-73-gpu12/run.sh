#!/bin/sh
set -eu
cd "$(dirname "$0")/../../.."
export PYTHONDONTWRITEBYTECODE=1
python3 lab/swarm/w12-73-gpu12/gpu12_check.py lab/swarm/w12-73-gpu12/manifest.json
python3 tests/test_swarm_w12_73_gpu12.py
