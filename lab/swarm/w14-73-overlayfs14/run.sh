#!/bin/sh
# Matriz canonica + fixtures pass. Fail-closed: qualquer FAIL aborta.
set -eu
DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
PYTHONDONTWRITEBYTECODE=1 python3 "$DIR/overlayfs14_checker.py" "$DIR/matriz.json"
for f in "$DIR"/fixtures/pass-*.json; do
  PYTHONDONTWRITEBYTECODE=1 python3 "$DIR/overlayfs14_checker.py" "$f"
done
