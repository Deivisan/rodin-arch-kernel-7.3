#!/bin/sh
# w1-73-pmic: matriz canonica + fixtures pass (offline, sem HW).
set -eu
cd "$(dirname "$0")"
python3 check_pmic.py matriz.json fixtures/pass_*.json
