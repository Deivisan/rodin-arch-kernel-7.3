#!/bin/sh
# Lane w1-73-initramfs (NAO-FLASHABLE): checker + testes, offline.
set -eu
cd "$(dirname "$0")/../../.."
python3 lab/swarm/w1-73-initramfs/check_initramfs.py \
  lab/swarm/w1-73-initramfs/manifest.json \
  lab/swarm/w1-73-initramfs/fixtures/pass-*.json
python3 -m unittest tests.test_swarm_w1_73_initramfs -v
