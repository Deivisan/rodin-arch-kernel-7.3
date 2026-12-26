#!/bin/sh
# Lane w6-73-gpu6: manifesto passa, toda fixture fail-* reprova, testes passam.
# NAO-FLASHABLE: desenho offline, sem execucao de hardware nem autorizacao.
set -eu
cd "$(dirname "$0")/../../.."
python3 lab/swarm/w6-73-gpu6/gpu6_check.py lab/swarm/w6-73-gpu6/manifest.json
python3 lab/swarm/w6-73-gpu6/gpu6_check.py lab/swarm/w6-73-gpu6/fixtures/pass-*.json
for f in lab/swarm/w6-73-gpu6/fixtures/fail-*.json; do
    if python3 lab/swarm/w6-73-gpu6/gpu6_check.py "$f" >/dev/null; then
        echo "ERRO: $f devia reprovar" >&2
        exit 1
    fi
done
python3 tests/test_swarm_w6_73_gpu6.py
echo "OK w6-73-gpu6 (NAO-FLASHABLE)"
