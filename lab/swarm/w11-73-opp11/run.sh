#!/bin/sh
# Fixtures opp11: pass rc=0, fail rc!=0. Offline, sem HW/flash.
set -u
cd "$(dirname "$0")" || exit 2
falhas=0
python3 -B opp11_checker.py desenho.json >/dev/null || falhas=$((falhas+1))
for p in 0 4 7; do
  python3 -B opp11_parser.py "policy$p" "fixtures/pass-policy$p.dtsi" >/dev/null \
    || { echo "PASS-FALHOU policy$p"; falhas=$((falhas+1)); }
done
for f in fixtures/fail-*.dtsi; do
  if python3 -B opp11_parser.py policy0 "$f" >/dev/null 2>&1; then
    echo "FAIL-ACEITO $f"; falhas=$((falhas+1))
  fi
done
for f in fixtures/fail-manifesto-*.json; do
  if python3 -B opp11_checker.py "$f" >/dev/null 2>&1; then
    echo "FAIL-ACEITO $f"; falhas=$((falhas+1))
  fi
done
# policy errada para tabela valida tambem rejeita
if python3 -B opp11_parser.py policy7 fixtures/pass-policy0.dtsi >/dev/null 2>&1; then
  echo "FAIL-ACEITO policy-trocada"; falhas=$((falhas+1))
fi
[ "$falhas" -eq 0 ] && echo "run.sh OK: 3 pass + 27 fail rejeitados + desenho OK"
exit "$falhas"
