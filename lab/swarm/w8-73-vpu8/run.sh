#!/bin/sh
# w8-73-vpu8: checker + testes, offline, sem HW/flash/firmware.
set -eu
cd "$(dirname "$0")/../../.."
python3 -B lab/swarm/w8-73-vpu8/vpu8_check.py \
  lab/swarm/w8-73-vpu8/inventario.json
python3 -B -m unittest tests/test_swarm_w8_73_vpu8.py -v
