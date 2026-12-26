#!/bin/bash
# Negativos lane01: cada caso ruim TEM que reprovar; positivo tem que passar.
set -u
S="$(cd "$(dirname "$0")/.." && pwd)"
R="$HOME/workspace/kernel/73-consolidado-local/repo"
fails=0
expect_fail(){ if "$@" >/dev/null 2>&1; then echo "FAIL(neg passou): $1"; fails=$((fails+1)); else echo "ok rejeitou: $*"; fi; }
expect_ok(){ if "$@" >/dev/null 2>&1; then echo "ok passou: $*"; else echo "FAIL(pos reprovou): $*"; fails=$((fails+1)); fi; }

# 1. guarda expandida nao casa consigo mesma nem com staging limpo
expect_ok grep -q "NAO-FLASHABLE" "$S/.github/workflows/mini-build.yml"
if grep -rnE '[|][|][[:space:]]*(:|echo|exit[[:space:]]+0)|set[[:space:]]+[+]e|if:[[:space:]]*always[(][)]' \
  "$S/.github/workflows/" "$S/scripts/ci/" "$S/scripts/qemu-smoke-rodin.sh" "$S/scripts/build-rodin-dtb.sh" >/dev/null; then
  echo "FAIL: guarda casa no staging limpo"; fails=$((fails+1)); else echo "ok: guarda limpa no staging"; fi
# 2. guarda pega mascaramentos plantados
d=$(mktemp -d); trap 'rm -rf "$d"' EXIT
for bad in 'run: make || :' 'run: make || echo ok' 'run: set +e; make' 'if: always()' 'run: make || exit 0'; do
  echo "$bad" > "$d/w.yml"
  expect_ok grep -qE '[|][|][[:space:]]*(:|echo|exit[[:space:]]+0)|set[[:space:]]+[+]e|if:[[:space:]]*always[(][)]' "$d/w.yml"
done
# 3. JOBS invalido reprova antes de qualquer fetch/build (preflight)
for j in abc 0 13 -1 4.5; do
  expect_fail env JOBS="$j" bash "$S/scripts/ci/mini-build.sh"
done
# JOBS valido mas sem defconfig no ROOT do staging reprova (nao passa vazio)
expect_fail env JOBS=4 bash "$S/scripts/ci/mini-build.sh"
# 4. qemu self-test completo (14 neg + 2 verdict PASS)
expect_ok bash "$S/scripts/qemu-smoke-rodin.sh" --self-test
bash "$S/scripts/qemu-smoke-rodin.sh" --self-test | grep -q "25/25" || { echo "FAIL contagem selftest"; fails=$((fails+1)); }
# 5. yaml parse (se pyyaml houver; ausencia = nota, nao PASS falso)
python3 - "$S" <<'PY' || fails=$((fails+1))
import pathlib,sys
try:
    import yaml
except ImportError:
    print("NOTA: pyyaml ausente, yaml nao parseado localmente"); sys.exit(0)
for f in pathlib.Path(sys.argv[1],".github/workflows").glob("*.yml"):
    yaml.safe_load(f.read_text()); print("yaml ok:",f.name)
PY
# 6. diff vs base nao-vazio e so nos 5 arquivos esperados
for f in .github/workflows/mini-build.yml .github/workflows/qemu-smoke.yml scripts/ci/mini-build.sh scripts/build-rodin-dtb.sh scripts/qemu-smoke-rodin.sh; do
  if cmp -s "$R/$f" "$S/$f"; then echo "FAIL sem mudanca: $f"; fails=$((fails+1)); else echo "ok alterado: $f"; fi
done
[ "$fails" -eq 0 ] && echo "LANE01_NEGATIVOS_OK" || { echo "LANE01_NEGATIVOS_FAIL=$fails"; exit 1; }
