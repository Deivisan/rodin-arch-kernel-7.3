#!/bin/sh
# w1-73-disp: matriz canonica + fixtures pass (offline, sem HW).
set -eu
cd "$(dirname "$0")"
python3 check_dsi.py matriz.json fixtures/pass_*.json
