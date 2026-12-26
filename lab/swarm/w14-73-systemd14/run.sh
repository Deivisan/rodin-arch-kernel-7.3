#!/bin/sh
set -eu
cd "$(dirname "$0")/../../.."
python3 -B lab/swarm/w14-73-systemd14/systemd14_check.py lab/swarm/w14-73-systemd14/inventario.json
python3 -B -m unittest tests/test_swarm_w14_73_systemd14.py -v
