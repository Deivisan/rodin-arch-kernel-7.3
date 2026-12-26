#!/bin/sh
# w3-73-fprint3: matriz canonica + fixtures pass (offline, sem HW).
set -eu
cd "$(dirname "$0")"
python3 check_fprint3.py matriz.json fixtures/pass_*.json
