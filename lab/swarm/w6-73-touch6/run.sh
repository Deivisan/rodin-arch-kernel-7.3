#!/bin/sh
set -eu
cd "$(dirname "$0")"
python3 touch6_check.py fixtures/pass-desenho.json | grep -q DESENHO_COMPLETO
for f in fixtures/fail-*.json; do if python3 touch6_check.py "$f" >/dev/null; then echo "NAO BLOQUEOU: $f"; exit 1; fi; done
echo "touch6 fixtures OK: 1 pass + $(ls fixtures/fail-*.json | wc -l) fails"
