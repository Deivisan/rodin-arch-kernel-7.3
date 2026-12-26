#!/bin/sh
set -eu
cd "$(dirname "$0")"
python3 -B socket16_check.py inventario.json
