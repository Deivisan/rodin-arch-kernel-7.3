#!/bin/sh
set -eu
cd "$(dirname "$0")"
python3 tpm9_gen.py
python3 tpm9_checker.py
python3 tpm9_checker.py fixtures/pass-matriz.json
