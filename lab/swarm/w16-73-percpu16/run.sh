#!/bin/sh
set -eu
cd "$(dirname "$0")"
python3 -B percpu16_checker.py
n=0
for f in fixtures/*.json; do
  n=$((n+1))
  if python3 -B percpu16_checker.py "$f" >/dev/null 2>&1; then
    echo "FAIL fixture passou: $f"; exit 1
  fi
done
echo "fixtures negativas OK: $n"
