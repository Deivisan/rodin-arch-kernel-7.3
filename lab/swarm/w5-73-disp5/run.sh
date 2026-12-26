#!/bin/sh
# w5-73-disp5: matriz canonica + fixtures pass (offline, sem HW).
set -eu
cd "$(dirname "$0")"
python3 disp5_check_planos.py matriz.json fixtures/pass_*.json
