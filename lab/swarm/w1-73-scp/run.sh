#!/bin/sh
# Varre as fixtures: pass-* deve sair 0, fail-* deve sair 1. NAO-FLASHABLE.
set -u
cd "$(dirname "$0")" || exit 2
fail=0
for f in fixtures/*.json; do
    python3 check_scp.py "$f" >/dev/null 2>&1
    rc=$?
    case "$f" in
        fixtures/pass-*) [ "$rc" -eq 0 ] || { echo "FAIL $f rc=$rc (esperado 0)"; fail=1; } ;;
        fixtures/fail-*) [ "$rc" -eq 1 ] || { echo "FAIL $f rc=$rc (esperado 1)"; fail=1; } ;;
        *) echo "FAIL $f nome fora do padrao pass-/fail-"; fail=1 ;;
    esac
done
[ "$fail" -eq 0 ] && echo "PASS fixtures w1-73-scp (NAO-FLASHABLE, HW=0)"
exit "$fail"
