#!/bin/sh
# Offline apenas: regenera matriz/fixtures e roda o checker fail-closed.
set -eu
cd "$(dirname "$0")/../../.."
python3 -B lab/swarm/w9-73-kexec9/kexec9_gen.py
python3 -B lab/swarm/w9-73-kexec9/kexec9_checker.py
