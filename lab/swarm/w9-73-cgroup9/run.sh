#!/bin/sh
set -eu
cd "$(dirname "$0")/../../.."
python3 -B lab/swarm/w9-73-cgroup9/cgroup9_check.py lab/swarm/w9-73-cgroup9/inventario.json
python3 -B -m unittest tests/test_swarm_w9_73_cgroup9.py -v
