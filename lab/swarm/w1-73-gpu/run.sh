#!/bin/sh
# Lane w1-73-gpu: manifesto passa, toda fixture fail-* reprova, testes passam.
set -eu
cd "$(dirname "$0")/../../.."
python3 lab/swarm/w1-73-gpu/check_gpu.py lab/swarm/w1-73-gpu/manifest.json
python3 lab/swarm/w1-73-gpu/check_gpu.py lab/swarm/w1-73-gpu/fixtures/pass-*.json
for f in lab/swarm/w1-73-gpu/fixtures/fail-*.json; do
    if python3 lab/swarm/w1-73-gpu/check_gpu.py "$f" >/dev/null; then
        echo "ERRO: $f devia reprovar" >&2
        exit 1
    fi
done
python3 tests/test_swarm_w1_73_gpu.py
echo "OK w1-73-gpu (NAO-FLASHABLE)"
