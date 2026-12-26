#!/bin/sh
# Lane w3-73-gpu3: manifesto passa, toda fixture fail-* reprova, testes passam.
set -eu
cd "$(dirname "$0")/../../.."
python3 lab/swarm/w3-73-gpu3/check_gpu3.py lab/swarm/w3-73-gpu3/manifest.json
python3 lab/swarm/w3-73-gpu3/check_gpu3.py lab/swarm/w3-73-gpu3/fixtures/pass-*.json
for f in lab/swarm/w3-73-gpu3/fixtures/fail-*.json; do
    if python3 lab/swarm/w3-73-gpu3/check_gpu3.py "$f" >/dev/null; then
        echo "ERRO: $f devia reprovar" >&2
        exit 1
    fi
done
python3 tests/test_swarm_w3_73_gpu3.py
echo "OK w3-73-gpu3 (NAO-FLASHABLE)"
