#!/bin/sh
# gates8: regenera, checa matriz e roda testes. Sem flash/push/HW.
set -eu
cd "$(dirname "$0")/../../.."
python3 lab/swarm/w8-73-gates8/gates8_gen.py
python3 lab/swarm/w8-73-gates8/gates8_checker.py
python3 -m unittest tests.test_swarm_w8_73_gates8 -v
