#!/bin/sh
# w8-73-overlay8: matriz canonica + fixtures pass (offline, sem HW).
set -eu
cd "$(dirname "$0")"
python3 overlay8_checker.py matriz.json fixtures/pass_*.json
