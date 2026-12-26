#!/bin/sh
# Matriz canonica + fixtures pass. Fail-closed: qualquer FAIL aborta.
set -eu
DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
python3 -B "$DIR/f2fs14_gen_fixtures.py" --check
python3 -B "$DIR/f2fs14_checker.py" "$DIR/matriz.json"
for f in "$DIR"/fixtures/pass-*.json; do
  python3 -B "$DIR/f2fs14_checker.py" "$f"
done
