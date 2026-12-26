#!/bin/sh
set -eu
cd "$(dirname "$0")"
python3 touch5_check.py fixtures/pass-desenho.json | grep -q DESENHO_COMPLETO
for f in fixtures/fail-*.json; do python3 touch5_check.py "$f" | grep -q BLOQUEADO || { echo "NAO BLOQUEOU: $f"; exit 1; }; done
echo "touch5 fixtures OK: 1 pass + $(ls fixtures/fail-*.json | wc -l) fails"
