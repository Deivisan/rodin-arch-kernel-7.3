#!/bin/sh
# w1-73-regulator: fixtures + testes. NAO-FLASHABLE, offline, sem HW.
set -eu
cd "$(dirname "$0")/../../.."
fail=0
for f in lab/swarm/w1-73-regulator/fixtures/*.json; do
  case "$f" in
    *-fail.json)
      if python3 lab/swarm/w1-73-regulator/regulator.py "$f" >/dev/null; then
        echo "UNEXPECTED PASS: $f"; fail=1
      fi ;;
    *)
      python3 lab/swarm/w1-73-regulator/regulator.py "$f" >/dev/null \
        || { echo "UNEXPECTED FAIL: $f"; fail=1; } ;;
  esac
done
python3 -m unittest tests.test_swarm_w1_73_regulator
[ "$fail" -eq 0 ] && echo "w1-73-regulator: OK (NAO-FLASHABLE, HW=0%)"
exit "$fail"
