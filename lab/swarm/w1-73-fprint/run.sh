#!/bin/sh
# w1-73-fprint: matriz canonica + fixtures pass (offline, sem HW).
set -eu
cd "$(dirname "$0")"
python3 check_fprint.py matriz.json fixtures/pass_*.json
