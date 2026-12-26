#!/bin/sh
# Offline, sem escrita PWM/sysfs/hardware. rc != 0 = FAIL.
set -eu
cd "$(dirname "$0")"
python3 -B pwm9_check.py
for f in fixtures/*.json; do
  if python3 -B pwm9_check.py --fixture "$f" >/dev/null; then
    echo "FAIL fixture passou: $f" >&2; exit 1
  fi
done
echo "OK fixtures negativas todas FAIL"
