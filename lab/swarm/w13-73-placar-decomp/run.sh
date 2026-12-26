#!/bin/sh
set -eu
cd "$(dirname "$0")"
python3 -B gen_fixtures.py
python3 -B check_placar_decomp.py
python3 -B -m unittest test_placar_decomp -v
