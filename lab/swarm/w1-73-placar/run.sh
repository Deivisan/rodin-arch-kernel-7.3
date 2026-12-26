#!/bin/sh
# NAO-FLASHABLE: so leitura/check offline, nada executa hardware.
set -eu
cd "$(dirname "$0")/../../.."
python3 lab/swarm/w1-73-placar/check_placar.py
for f in lab/swarm/w1-73-placar/fixtures/pass-*.json; do
  python3 lab/swarm/w1-73-placar/check_placar.py "$f" >/dev/null
done
for f in lab/swarm/w1-73-placar/fixtures/fail-*.json; do
  if python3 lab/swarm/w1-73-placar/check_placar.py "$f" >/dev/null 2>&1; then
    echo "FAIL fixture negativa passou: $f" >&2; exit 1
  fi
done
python3 -m py_compile lab/swarm/w1-73-placar/check_placar.py \
  tests/test_swarm_w1_73_placar.py
python3 -m unittest tests.test_swarm_w1_73_placar
echo "OK w1-73-placar 28,42% offline HW 0% NAO-FLASHABLE"
