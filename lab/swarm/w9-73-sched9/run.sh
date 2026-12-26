#!/bin/sh
set -eu
cd "$(dirname "$0")"
python3 -B sched9_checker.py
for f in fixtures/*.json; do
  if python3 -B sched9_checker.py "$f" >/dev/null 2>&1; then
    echo "FAIL fixture passou: $f"; exit 1
  fi
done
echo "fixtures negativas OK: $(ls fixtures/*.json | wc -l)"
