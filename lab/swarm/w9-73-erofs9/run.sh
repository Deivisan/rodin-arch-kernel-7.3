#!/bin/sh
# w9-73-erofs9: manifesto honesto + fixtures pass (offline, sem HW).
set -eu
cd "$(dirname "$0")"
python3 -B erofs9_checker.py manifest.json fixtures/pass_*.json
