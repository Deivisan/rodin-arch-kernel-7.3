#!/bin/sh
set -eu
cd "$(dirname "$0")"
python3 landlock14_gen.py
python3 landlock14_checker.py
python3 landlock14_checker.py fixtures/pass-matriz.json
