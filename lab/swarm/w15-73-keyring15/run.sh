#!/bin/sh
# Offline, somente leitura: gen --check + checker + fixtures negativas.
set -eu
cd "$(dirname "$0")"
python3 -B keyring15_gen.py --check
python3 -B keyring15_checker.py
for f in fixtures/*.json; do
  if python3 -B keyring15_checker.py --fixture "$f" >/dev/null; then
    echo "FIXTURE PASSOU (inesperado): $f" >&2; exit 1
  fi
done
echo "fixtures negativas: todas FAIL como esperado"
