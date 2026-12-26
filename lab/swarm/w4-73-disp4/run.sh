#!/bin/sh
# w4-73-disp4: matriz canonica + fixtures pass (offline, sem HW).
set -eu
cd "$(dirname "$0")"
python3 check_fusao_dsi.py matriz.json fixtures/pass_*.json
