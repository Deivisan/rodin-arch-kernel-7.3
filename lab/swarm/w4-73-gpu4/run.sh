#!/bin/sh
# Lane w4-73-gpu4: manifesto passa, toda fixture fail-* reprova, testes passam.
set -eu
cd "$(dirname "$0")/../../.."
python3 lab/swarm/w4-73-gpu4/check_gpu4.py lab/swarm/w4-73-gpu4/manifest.json
python3 lab/swarm/w4-73-gpu4/check_gpu4.py lab/swarm/w4-73-gpu4/fixtures/pass-*.json
for f in lab/swarm/w4-73-gpu4/fixtures/fail-*.json; do
    if python3 lab/swarm/w4-73-gpu4/check_gpu4.py "$f" >/dev/null; then
        echo "ERRO: $f devia reprovar" >&2
        exit 1
    fi
done
python3 tests/test_swarm_w4_73_gpu4.py
echo "OK w4-73-gpu4 (NAO-FLASHABLE)"
