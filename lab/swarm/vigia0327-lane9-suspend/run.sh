#!/bin/sh
# Gate fail-closed suspend/resume: fixture pass (nao-creditado) rc=0 +
# 11 mutantes de 1 defeito em memoria rc!=0. Sem escrita, sem /tmp.
set -u
cd "$(dirname "$0")" || exit 2
exec "${PYTHON:-python3}" check_suspend_gate.py \
	--selftest fixtures/pass-nao-creditado
