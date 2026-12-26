#!/bin/sh
set -eu
cd "$(dirname "$0")"
python3 mailbox7_check.py fixtures/pass-*.json
for f in fixtures/fail-*.json; do
  if python3 mailbox7_check.py "$f" >/dev/null; then echo "FAIL inesperado PASS: $f"; exit 1; fi
done
echo "mailbox7 fixtures OK"
