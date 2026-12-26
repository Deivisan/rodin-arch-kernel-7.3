#!/bin/sh
# Offline apenas: confere matriz/fixtures e roda o checker fail-closed.
set -eu
cd "$(dirname "$0")/../../.."
python3 -B lab/swarm/w16-73-vfs16/vfs16_gen.py --check
python3 -B lab/swarm/w16-73-vfs16/vfs16_checker.py \
  lab/swarm/w16-73-vfs16/vfs16_matriz.json \
  lab/swarm/w16-73-vfs16/fixtures/pass-desenho.json
