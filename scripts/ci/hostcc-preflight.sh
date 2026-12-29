#!/bin/bash
# hostcc-preflight.sh - matriz toolchain host do kernel rodin 7.3.
# NAO-FLASHABLE, HW=0.
#
# Regra (estudo lane5 / regressoes ff917a2 + D8): o ALVO e clang/ld.lld
# (LLVM, CFI/SCS), mas as ferramentas HOST (fixdep, modpost, ...) sao
# gcc/g++ linkando com ld GNU (bfd). HOSTCC/HOSTCXX clang/clang++ no
# host morre no -shared/crtbeginS ou no collect2 sem 'ld' no meio do
# build; HOSTLDFLAGS=-fuse-ld=lld com gcc idem. Este preflight falha
# ANTES do build, fail-closed, em vez de ignorar env divergente.
#
# Matriz aceita (qualquer outra combinacao = FAIL, sem fallback):
#   HOSTCC      gcc | gcc-<major>            (default: gcc)
#   HOSTCXX     g++ | g++-<major>            (default: g++)
#   HOSTLDFLAGS -fuse-ld=bfd                 (default: -fuse-ld=bfd)
# Rejeita: clang/clang++ (com ou sem sufixo/caminho), cc/c++ (ambiguo:
# pode ser clang via alternatives), args embutidos em HOSTCC/HOSTCXX
# ("gcc -m64": o Makefile trata como um binario so), -fuse-ld=lld/
# gold/mold, HOSTLDFLAGS vazio ou com flag extra.
#
# Alem da matriz, prova real de link: ld.bfd/ld presente, crtbeginS.o
# de gcc E g++, executavel + -shared linkam com -fuse-ld=bfd e rodam.
# --matriz-only: so valida nome/flags (teste da matriz, sem compilar).
#
# Uso:
#   bash scripts/ci/hostcc-preflight.sh [--matriz-only]
#   HOSTCC=clang bash scripts/ci/hostcc-preflight.sh   # FAIL
set -uo pipefail

MATRIZ_ONLY=0
for arg in "$@"; do
	case "$arg" in
	--matriz-only) MATRIZ_ONLY=1 ;;
	*) echo "FAIL hostcc-preflight: argumento desconhecido: $arg" >&2; exit 1 ;;
	esac
done

# Sem ':-': env presente mas vazio e erro de quem chamou, nao default.
HOSTCC="${HOSTCC-gcc}"
HOSTCXX="${HOSTCXX-g++}"
HOSTLDFLAGS="${HOSTLDFLAGS--fuse-ld=bfd}"

fail() { echo "FAIL hostcc-preflight: $*" >&2; exit 1; }

# valida_binario <rotulo> <valor> <regex-basename-aceito>
valida_binario() {
	local rotulo="$1" valor="$2" aceito="$3" base
	case "$valor" in
	*[[:space:]]*) fail "$rotulo com args embutidos nao aceito: '$valor'" ;;
	"") fail "$rotulo vazio" ;;
	esac
	base="$(basename "$valor")"
	case "$base" in
	clang|clang-*|clang++|clang++-*)
		fail "$rotulo=$valor e clang host (rejeitado: host e gcc/g++ + -fuse-ld=bfd; clang e so o alvo LLVM)" ;;
	cc|c++)
		fail "$rotulo=$valor ambiguo (cc/c++ pode ser clang via alternatives; declare gcc/g++)" ;;
	esac
	[[ "$base" =~ $aceito ]] ||
		fail "$rotulo=$valor fora da matriz (aceito: $aceito)"
	command -v "$valor" >/dev/null ||
		fail "$rotulo=$valor ausente no PATH"
}

valida_binario HOSTCC "$HOSTCC" '^gcc(-[0-9]+)?$'
valida_binario HOSTCXX "$HOSTCXX" '^g\+\+(-[0-9]+)?$'

[ "$HOSTLDFLAGS" = "-fuse-ld=bfd" ] ||
	fail "HOSTLDFLAGS='$HOSTLDFLAGS' fora da matriz (unico aceito: -fuse-ld=bfd; lld/gold/mold no host quebram o collect2 do gcc)"

if [ "$MATRIZ_ONLY" = 1 ]; then
	echo "PASS hostcc-preflight matriz HOSTCC=$HOSTCC HOSTCXX=$HOSTCXX HOSTLDFLAGS=$HOSTLDFLAGS (sem prova de link)"
	exit 0
fi

# Prova real (extraida do mini-build.sh, comportamento identico):
# executavel sozinho nao prova crtbeginS.o; gcc E g++ linkam os dois.
if ! command -v ld.bfd >/dev/null && ! command -v ld >/dev/null; then
	fail "ld.bfd/ld ausente p/ HOSTLDFLAGS=-fuse-ld=bfd (HOSTCC=$HOSTCC); instale binutils"
fi
for crt in "$("$HOSTCC" -print-file-name=crtbeginS.o)" \
		"$("$HOSTCXX" -print-file-name=crtbeginS.o)"; do
	[ -f "$crt" ] ||
		fail "crtbeginS.o ausente: $crt (gcc/g++ host nao linka -shared)"
done

host_tmp="$(mktemp -d)" || fail "mktemp -d falhou"
trap 'rm -rf "$host_tmp"' EXIT
printf '#include <stdio.h>\nint main(void){puts("hostcc-ok");return 0;}\n' \
	>"$host_tmp/h.c"
"$HOSTCC" -O2 -Wall -Werror -fuse-ld=bfd "$host_tmp/h.c" -o "$host_tmp/h" ||
	fail "$HOSTCC host nao linka com -fuse-ld=bfd"
[ "$("$host_tmp/h")" = "hostcc-ok" ] ||
	fail "binario host $HOSTCC nao roda"
"$HOSTCC" -O2 -Wall -Werror -fPIC -shared -fuse-ld=bfd \
	"$host_tmp/h.c" -o "$host_tmp/libh.so" ||
	fail "$HOSTCC host nao linka -shared com -fuse-ld=bfd (crtbeginS)"
test -s "$host_tmp/libh.so" ||
	fail "-shared $HOSTCC host vazio (crtbeginS)"
printf '#include <cstdio>\nint main(){std::puts("hostcxx-ok");return 0;}\n' \
	>"$host_tmp/h.cpp"
"$HOSTCXX" -O2 -Wall -Werror -fuse-ld=bfd "$host_tmp/h.cpp" \
	-o "$host_tmp/hpp" ||
	fail "$HOSTCXX host nao linka com -fuse-ld=bfd"
[ "$("$host_tmp/hpp")" = "hostcxx-ok" ] ||
	fail "binario host $HOSTCXX nao roda"
"$HOSTCXX" -O2 -Wall -Werror -fPIC -shared -fuse-ld=bfd \
	"$host_tmp/h.cpp" -o "$host_tmp/libhpp.so" ||
	fail "$HOSTCXX host nao linka -shared com -fuse-ld=bfd (crtbeginS)"
test -s "$host_tmp/libhpp.so" ||
	fail "-shared $HOSTCXX host vazio (crtbeginS)"
rm -rf "$host_tmp"; trap - EXIT

echo "PASS hostcc-preflight HOSTCC=$HOSTCC HOSTCXX=$HOSTCXX HOSTLDFLAGS=$HOSTLDFLAGS (executavel + -shared/crtbeginS; alvo clang/ld.lld intacto)"
