#!/bin/sh
set -eu
cd "$(dirname "$0")/../../.."
python3 lab/swarm/w7-73-suspend7/suspend7_checker.py
python3 -m unittest tests.test_swarm_w7_73_suspend7 -v
