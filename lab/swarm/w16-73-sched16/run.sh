#!/bin/sh
set -eu
cd "$(dirname "$0")/../../.."
python3 -B lab/swarm/w16-73-sched16/sched16_gen.py --check
python3 -B lab/swarm/w16-73-sched16/sched16_checker.py
for f in lab/swarm/w16-73-sched16/fixtures/*.json; do
  python3 -B lab/swarm/w16-73-sched16/sched16_checker.py --fixture "$f" >/dev/null
done
echo "PASS fixtures sched16 (todas FAIL como esperado)"
python3 -B -m unittest tests/test_swarm_w16_73_sched16.py -v
