#!/bin/sh
set -eu
cd "$(dirname "$0")"
python3 fprint12_check.py matriz.json
for f in fixtures/pass-*.json; do python3 fprint12_check.py "$f"; done
