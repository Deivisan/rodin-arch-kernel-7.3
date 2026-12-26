#!/bin/sh
# w1-73-overlay: matriz canonica + fixtures pass (offline, sem HW).
set -eu
cd "$(dirname "$0")"
python3 check_overlay.py matriz.json fixtures/pass_*.json
