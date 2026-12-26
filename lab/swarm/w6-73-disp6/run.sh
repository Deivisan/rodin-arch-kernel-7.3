#!/bin/sh
# w6-73-disp6: matriz canonica + fixtures pass (offline, sem HW).
set -eu
cd "$(dirname "$0")"
python3 disp6_check_cor.py matriz.json fixtures/pass_*.json
