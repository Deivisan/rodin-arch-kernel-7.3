#!/bin/sh
# w7-73-fprint7: matriz canonica + fixtures pass (offline, sem HW).
set -eu
cd "$(dirname "$0")"
python3 fprint7_check.py matriz.json fixtures/pass_*.json
