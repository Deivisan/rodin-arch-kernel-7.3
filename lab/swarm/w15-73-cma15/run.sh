#!/bin/sh
set -eu
cd "$(dirname "$0")/../../.."
python3 -B lab/swarm/w15-73-cma15/cma15_check.py lab/swarm/w15-73-cma15/inventario.json
python3 -B -m unittest tests/test_swarm_w15_73_cma15.py -v
