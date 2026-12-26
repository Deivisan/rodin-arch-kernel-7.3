#!/bin/sh
# Lane w5-73-gpu5: manifesto passa, toda fixture fail-* reprova, testes passam.
# NAO-FLASHABLE: desenho offline, sem execucao de hardware nem autorizacao.
set -eu
cd "$(dirname "$0")/../../.."
python3 lab/swarm/w5-73-gpu5/gpu5_check.py lab/swarm/w5-73-gpu5/manifest.json
python3 lab/swarm/w5-73-gpu5/gpu5_check.py lab/swarm/w5-73-gpu5/fixtures/pass-*.json
for f in lab/swarm/w5-73-gpu5/fixtures/fail-*.json; do
    if python3 lab/swarm/w5-73-gpu5/gpu5_check.py "$f" >/dev/null; then
        echo "ERRO: $f devia reprovar" >&2
        exit 1
    fi
done
python3 tests/test_swarm_w5_73_gpu5.py
echo "OK w5-73-gpu5 (NAO-FLASHABLE)"
