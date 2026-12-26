#!/bin/sh
# Checker fail-closed w9-73-alsaucm9 (offline, sem HW)
exec python3 -B "$(dirname "$0")/alsaucm9_check.py" "$@"
