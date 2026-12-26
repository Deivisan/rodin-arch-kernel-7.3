#!/bin/sh
# Offline apenas: regenera matriz/fixtures e roda o checker fail-closed.
set -eu
cd "$(dirname "$0")/../../.."
python3 -B lab/swarm/w14-73-livepatch14/livepatch14_gen.py
python3 -B lab/swarm/w14-73-livepatch14/livepatch14_checker.py
