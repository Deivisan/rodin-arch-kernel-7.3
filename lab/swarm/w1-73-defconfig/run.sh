#!/bin/sh
# Offline/HW0: regenera fixtures+fragmento e valida pass (JSON e texto).
set -eu
cd "$(dirname "$0")"
python3 gen_fixtures.py
python3 check_defconfig.py fixtures/pass-fragmento-proposto.json
python3 check_defconfig.py rodin-7.3.fragment
python3 -m py_compile check_defconfig.py gen_fixtures.py
echo "OK w1-73-defconfig NAO-FLASHABLE (teto: pedir revisao)"
