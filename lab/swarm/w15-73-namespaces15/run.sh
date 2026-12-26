#!/bin/sh
# Offline apenas: regenera matriz/fixtures e roda o checker fail-closed.
set -eu
cd "$(dirname "$0")/../../.."
python3 -B lab/swarm/w15-73-namespaces15/namespaces15_gen.py
python3 -B lab/swarm/w15-73-namespaces15/namespaces15_checker.py
