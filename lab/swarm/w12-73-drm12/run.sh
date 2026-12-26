#!/bin/sh
# Matriz canonica + fixtures pass. BLOCKED/NAO-FLASHABLE/HW=0.
set -eu
cd "$(dirname "$0")"
python3 drm12_cli.py matriz.json
for f in fixtures/pass-*.json; do
    python3 drm12_cli.py "$f"
done
