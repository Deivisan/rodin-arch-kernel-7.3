#!/bin/sh
set -eu
cd "$(dirname "$0")/../../.."
python3 lab/swarm/w8-73-defconfig8/defconfig8_checker.py
python3 -m unittest tests.test_swarm_w8_73_defconfig8 -v
