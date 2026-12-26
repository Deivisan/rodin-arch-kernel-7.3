#!/bin/sh
set -eu
cd "$(dirname "$0")/../../.."
python3 -B lab/swarm/w16-73-net16/net16_check.py lab/swarm/w16-73-net16/inventario.json
python3 -B -m unittest tests/test_swarm_w16_73_net16.py -v
