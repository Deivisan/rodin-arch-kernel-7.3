#!/bin/sh
set -eu
cd "$(dirname "$0")"
python3 -B devfreq10_checker.py
for f in fixtures/*.json; do
  if python3 -B devfreq10_checker.py --fixture "$f" >/dev/null 2>&1; then echo "FIXTURE PASSOU: $f" >&2; exit 1; fi
done
echo "fixtures negativas: todas FAIL como esperado"
