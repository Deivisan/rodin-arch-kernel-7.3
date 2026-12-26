#!/bin/sh
# Offline apenas: regenera matriz/fixtures e roda o checker fail-closed.
set -eu
cd "$(dirname "$0")/../../.."
python3 -B lab/swarm/w9-73-efi9/efi9_gen.py
python3 -B lab/swarm/w9-73-efi9/efi9_checker.py
