#!/bin/bash
# apply-check da serie patches/rodin sobre a base pinada - NAO-FLASHABLE, HW=0.
#
# Por que existe: o mini-build monta a arvore por overlay de arquivos
# in-tree e NUNCA aplica patches/rodin/*.patch. Sem este check a serie
# integrada apodrece em silencio: patch editado, renomeado
# ou com contexto quebrado so aparece no proximo rebase manual.
#
# O que prova, fail-closed (qualquer rc != 0 derruba o job):
#   0. a base e a declarada em patches/rodin/SERIES-BASE (SHA40
#      versionado, fonte unica; APPLY_CHECK_PIN de teste que diverge
#      do SERIES-BASE presente reprova, nunca troca a base em silencio);
#   1. series, *.patch no diretorio e SHA256SUMS sao o MESMO conjunto
#      (sem patch orfao, sem entrada fantasma, sem duplicado, n >= 1);
#   2. sha256 de cada patch confere com SHA256SUMS;
#   3. cada patch tem cabecalho "diff --git" (patch manuscrito sem ele
#      ja quebrou o git am uma vez: 0119-0122 regenerados);
#   4. sobre a base pinada limpa, na ordem do series, cada patch passa
#      em "git apply --check" e entra com "git am" (cumulativo: o patch
#      N e conferido sobre o resultado de 1..N-1, nao sobre a base),
#      com saida deterministica "[i/n] OK <patch>" por patch;
#   5. no fim: exatamente n commits sobre a base e arvore limpa.
#
# Seguranca do scratch: TREE so e destruido (checkout -f/clean -fdx) se
# for diretorio novo/vazio ou ja tiver o marcador deste script. TREE
# pre-existente sem marcador = FAIL, nunca apaga trabalho de ninguem.
# Falha no meio da serie: "git am --abort" (se houver am em curso),
# arvore volta ao ultimo patch bom, sem estado rebase-apply pendurado.
#
# Uso local:  bash scripts/ci/apply-check-series.sh
# Overrides (teste/local; o CI nao define nenhum):
#   APPLY_CHECK_PIN, APPLY_CHECK_KERNEL_URL, APPLY_CHECK_TREE,
#   APPLY_CHECK_SERIES_DIR, APPLY_CHECK_ROOT
set -euo pipefail

KERNEL_URL="${APPLY_CHECK_KERNEL_URL:-https://github.com/gregkh/linux.git}"
ROOT="${APPLY_CHECK_ROOT:-$(cd "$(dirname "$0")/../.." && pwd)}"
SERIES_DIR="${APPLY_CHECK_SERIES_DIR:-$ROOT/patches/rodin}"
TREE="${APPLY_CHECK_TREE:-$ROOT/.apply-check-tree}"
MARKER=".git/rodin-apply-check-scratch" # dentro do .git: nao suja o status

fail() { echo "FAIL apply-check: $*" >&2; exit 1; }

# Base: SERIES-BASE versionado e a fonte unica (v7.3.11 pinado).
# Override so para teste sintetico sem SERIES-BASE; divergencia entre
# override e arquivo presente e FAIL, nao troca silenciosa de base.
BASE_FILE="$SERIES_DIR/SERIES-BASE"
if [ -n "${APPLY_CHECK_PIN:-}" ]; then
	PIN="$APPLY_CHECK_PIN"
	if [ -f "$BASE_FILE" ] && [ "$(cat "$BASE_FILE")" != "$PIN" ]; then
		fail "APPLY_CHECK_PIN diverge de $BASE_FILE: $PIN != $(cat "$BASE_FILE")"
	fi
else
	[ -s "$BASE_FILE" ] || fail "SERIES-BASE ausente/vazio: $BASE_FILE (base da serie nao declarada)"
	PIN="$(cat "$BASE_FILE")"
fi

case "$PIN" in
	*[!0-9a-f]*|'') fail "PIN nao e sha hex: '$PIN'" ;;
esac
[ "${#PIN}" -eq 40 ] || fail "PIN nao tem 40 chars: '$PIN'"
for tool in git sha256sum; do
	command -v "$tool" >/dev/null || fail "ferramenta ausente: $tool"
done
[ -d "$SERIES_DIR" ] || fail "SERIES_DIR ausente: $SERIES_DIR"
[ -s "$SERIES_DIR/series" ] || fail "series ausente/vazio em $SERIES_DIR"
[ -s "$SERIES_DIR/SHA256SUMS" ] || fail "SHA256SUMS ausente/vazio em $SERIES_DIR"

# TREE e scratch destrutivo: nunca /, ROOT ou HOME.
case "$TREE" in
	/|"$ROOT"|"$HOME"|"$ROOT/"|"$HOME/") fail "TREE perigoso: $TREE" ;;
esac

# --- 1+2+3: conjunto series == *.patch == SHA256SUMS, hashes e formato
mapfile -t SERIES < <(grep -vE '^[[:space:]]*(#|$)' "$SERIES_DIR/series")
n="${#SERIES[@]}"
[ "$n" -ge 1 ] || fail "series sem nenhum patch"
[ "$(printf '%s\n' "${SERIES[@]}" | sort | uniq -d | wc -l)" -eq 0 ] \
	|| fail "series com patch duplicado"
for p in "${SERIES[@]}"; do
	case "$p" in */*|*..*) fail "entrada suspeita no series: $p" ;; esac
	[ -s "$SERIES_DIR/$p" ] || fail "patch do series ausente/vazio: $p"
	grep -q '^diff --git ' "$SERIES_DIR/$p" \
		|| fail "patch sem cabecalho diff --git: $p"
	grep -q '^@@ ' "$SERIES_DIR/$p" \
		|| fail "patch com diff sem hunk (vazio): $p"
	# self-modify: patch nunca toca o proprio gate (workflow/checker/
	# CI), nem via rename/copy/delete (os dois lados aparecem).
	if grep -qE '^(diff --git [ab]/|rename (from|to) |copy (from|to) |(---|\+\+\+) [ab]/)(\.github/|scripts/(check[-_]|ci/|checkpatch\.pl$|get_maintainer\.pl$)|tools/check)' "$SERIES_DIR/$p"; then
		fail "patch toca gate (.github/scripts-check/ci): $p"
	fi
	# so mode 100644: 100755/symlink 120000/gitlink 160000 fora.
	if grep -E '^(new file mode|deleted file mode|old mode|new mode| create mode) ' "$SERIES_DIR/$p" | grep -qvE ' 100644( |$)'; then
		fail "patch com mode indevido (so 100644): $p"
	fi
done
mapfile -t ON_DISK < <(cd "$SERIES_DIR" && ls -1 -- *.patch | sort)
[ "${#ON_DISK[@]}" -eq "$n" ] \
	|| fail "disco tem ${#ON_DISK[@]} patches, series tem $n (orfao ou fantasma)"
diff <(printf '%s\n' "${SERIES[@]}" | sort) <(printf '%s\n' "${ON_DISK[@]}") >/dev/null \
	|| fail "conjunto do series difere dos *.patch no disco"
mapfile -t SUMS < <(awk '{print $2}' "$SERIES_DIR/SHA256SUMS" | sort)
[ "${#SUMS[@]}" -eq "$n" ] \
	|| fail "SHA256SUMS tem ${#SUMS[@]} entradas, series tem $n"
diff <(printf '%s\n' "${SERIES[@]}" | sort) <(printf '%s\n' "${SUMS[@]}") >/dev/null \
	|| fail "conjunto do SHA256SUMS difere do series"
(cd "$SERIES_DIR" && sha256sum -c --quiet SHA256SUMS) \
	|| fail "sha256 nao confere (patch editado sem atualizar SHA256SUMS)"
echo "apply-check: conjunto OK n=$n sha256 OK"

# --- scratch: so destroi o que este script criou
if [ -e "$TREE" ]; then
	[ -d "$TREE" ] || fail "TREE existe e nao e diretorio: $TREE"
	if [ -n "$(ls -A "$TREE")" ] && [ ! -e "$TREE/$MARKER" ]; then
		fail "TREE pre-existente sem marcador, recusando destruir: $TREE"
	fi
fi
mkdir -p "$TREE"

# hooks desligados e identidade fixa: git am nao pode executar hook da
# arvore nem depender de config global do runner/maquina.
GIT=(git -C "$TREE" -c core.hooksPath=/dev/null
	-c user.name="rodin apply-check" -c user.email="apply-check@rodin.invalid"
	-c commit.gpgsign=false)

abort_am() {
	if [ -e "$TREE/.git/rebase-apply" ]; then
		"${GIT[@]}" am --abort
		echo "apply-check: git am --abort feito, arvore no ultimo patch bom" >&2
	fi
}
trap abort_am ERR

if [ ! -e "$TREE/.git" ]; then
	"${GIT[@]}" init -q
	"${GIT[@]}" remote add origin "$KERNEL_URL"
fi
touch "$TREE/$MARKER"
head_now="$("${GIT[@]}" rev-parse HEAD 2>/dev/null)" || head_now=none
if [ "$head_now" != "$PIN" ]; then
	# fetch so do pin, depth 1: mesmo padrao do mini-build.
	"${GIT[@]}" fetch -q --depth 1 origin "$PIN" \
		|| fail "fetch da base pinada falhou: $PIN"
fi
"${GIT[@]}" checkout -q -f "$PIN"
"${GIT[@]}" clean -q -fdx
[ "$("${GIT[@]}" rev-parse HEAD)" = "$PIN" ] || fail "HEAD != PIN apos checkout"
[ -z "$("${GIT[@]}" status --porcelain)" ] || fail "arvore suja na base pinada"
echo "apply-check: base pinada OK $PIN"

# --- 4: apply --check + am cumulativo, na ordem do series
i=0
for p in "${SERIES[@]}"; do
	i=$((i + 1))
	if ! "${GIT[@]}" apply --check "$SERIES_DIR/$p"; then
		fail "git apply --check reprovou [$i/$n] $p"
	fi
	if ! "${GIT[@]}" am -q --no-gpg-sign "$SERIES_DIR/$p"; then
		abort_am
		fail "git am reprovou [$i/$n] $p"
	fi
	echo "apply-check: [$i/$n] OK $p"
done

# --- 5: contagem exata e arvore limpa no fim
got="$("${GIT[@]}" rev-list --count "$PIN..HEAD")"
[ "$got" -eq "$n" ] || fail "commits sobre a base: $got, esperado $n"
[ -z "$("${GIT[@]}" status --porcelain)" ] || fail "arvore suja apos a serie"
trap - ERR
echo "APPLY_CHECK_OK n=$n base=$PIN head=$("${GIT[@]}" rev-parse HEAD)"
