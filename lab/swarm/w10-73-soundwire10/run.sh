#!/bin/sh
# Checker fail-closed w10-73-soundwire10 (offline, sem HW)
exec python3 -B "$(dirname "$0")/soundwire10_check.py" "$@"
