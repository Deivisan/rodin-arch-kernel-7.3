#!/bin/sh
set -eu
cd "$(dirname "$0")/../../.."
python3 -B lab/swarm/w16-73-pagecache16/pagecache16_gen.py --check
python3 -B lab/swarm/w16-73-pagecache16/pagecache16_checker.py
python3 -B -m unittest tests/test_swarm_w16_73_pagecache16.py -v
