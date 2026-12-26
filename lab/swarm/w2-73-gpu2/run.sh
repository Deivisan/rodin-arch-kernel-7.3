#!/bin/sh
# Lane w2-73-gpu2: manifesto passa, toda fixture fail-* reprova, testes passam.
set -eu
cd "$(dirname "$0")/../../.."
python3 lab/swarm/w2-73-gpu2/check_gpu2.py lab/swarm/w2-73-gpu2/manifest.json
python3 lab/swarm/w2-73-gpu2/check_gpu2.py lab/swarm/w2-73-gpu2/fixtures/pass-*.json
for f in lab/swarm/w2-73-gpu2/fixtures/fail-*.json; do
    if python3 lab/swarm/w2-73-gpu2/check_gpu2.py "$f" >/dev/null; then
        echo "ERRO: $f devia reprovar" >&2
        exit 1
    fi
done
python3 tests/test_swarm_w2_73_gpu2.py
echo "OK w2-73-gpu2 (NAO-FLASHABLE)"
