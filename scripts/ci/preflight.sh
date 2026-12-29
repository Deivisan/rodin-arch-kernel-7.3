#!/bin/bash
# preflight local/D8 do kernel rodin 7.3 - NAO-FLASHABLE, HW=0.
#
# Objetivo: derrubar antes do push os erros que hoje so aparecem no CI
# (sintaxe shell/python, pin de defconfig divergente, checker orfao,
# estilo strict, serie de patches inconsistente, HOSTCC que nao linka
# -shared/crtbeginS), em segundos, sem
# rede e sem build de kernel. Fail-closed: base desconhecida, arquivo
# alterado ausente ou checker presente que falha = exit 1, nunca skip
# silencioso. Nao substitui o CI nem o apply-check completo
# (scripts/ci/apply-check-series.sh, que clona a base pinada).
#
# Uso:
#   bash scripts/ci/preflight.sh [--base REF]
#   PREFLIGHT_BASE=origin/main bash scripts/ci/preflight.sh
#   bash scripts/ci/preflight.sh --files arq1 arq2   # fixture/teste
# Instalacao do hook: git config core.hooksPath .githooks
# Overrides: PREFLIGHT_ROOT (raiz da arvore), PREFLIGHT_BASE,
# PREFLIGHT_HOSTCC=1 forca a prova HOSTCC (passo 6) em qualquer lote.
set -uo pipefail

ROOT="${PREFLIGHT_ROOT:-}"
BASE="${PREFLIGHT_BASE:-}"
FILES_MODE=0
declare -a CHANGED=()

while [ $# -gt 0 ]; do
	case "$1" in
	--base) [ $# -ge 2 ] || { echo "FAIL preflight: --base sem REF" >&2; exit 1; }
		BASE="$2"; shift 2 ;;
	--files) FILES_MODE=1; shift; CHANGED=("$@"); break ;;
	*) echo "FAIL preflight: argumento desconhecido: $1" >&2; exit 1 ;;
	esac
done

if [ -z "$ROOT" ]; then
	if [ "$FILES_MODE" = 1 ]; then
		ROOT="$(pwd)"
	else
		ROOT="$(git rev-parse --show-toplevel 2>/dev/null)" || {
			echo "FAIL preflight: fora de repo git (use --files/PREFLIGHT_ROOT)" >&2
			exit 1
		}
	fi
fi
[ -d "$ROOT" ] || { echo "FAIL preflight: ROOT inexistente: $ROOT" >&2; exit 1; }
cd "$ROOT" || exit 1

FAILS=0
step() { echo "== preflight: $*"; }
fail() { echo "FAIL preflight: $*" >&2; FAILS=$((FAILS + 1)); }
ok() { echo "OK preflight: $*"; }

# --- lote alterado ---------------------------------------------------
if [ "$FILES_MODE" = 0 ]; then
	if [ -z "$BASE" ]; then
		if git rev-parse --verify -q origin/main >/dev/null &&
			[ "$(git rev-parse origin/main)" != "$(git rev-parse HEAD)" ]; then
			BASE="$(git merge-base origin/main HEAD)" || BASE=""
		fi
		[ -n "$BASE" ] || BASE="HEAD~1"
	fi
	git rev-parse --verify -q "$BASE^{commit}" >/dev/null || {
		echo "FAIL preflight: base desconhecida: $BASE" >&2; exit 1; }
	mapfile -t CHANGED < <(
		{ git diff --name-only "$BASE" HEAD
		  git diff --name-only
		  git diff --name-only --cached
		} | sort -u)
	step "base=$BASE lote=${#CHANGED[@]} arquivo(s)"
else
	step "modo --files lote=${#CHANGED[@]} arquivo(s) root=$ROOT"
fi

# Arquivo do lote que sumiu da arvore (deletado no diff e ok; listado
# em --files e ausente e erro de quem chamou, fail-closed).
declare -a PRESENT=()
for f in "${CHANGED[@]}"; do
	[ -n "$f" ] || continue
	if [ -f "$f" ]; then
		PRESENT+=("$f")
	elif [ "$FILES_MODE" = 1 ]; then
		fail "arquivo do lote ausente: $f"
	fi
done

# --- 1. sintaxe: bash -n (.sh/hook) + compile (.py) ------------------
step "sintaxe bash -n / python compile do lote"
n=0
for f in "${PRESENT[@]}"; do
	case "$f" in
	*.sh|.githooks/*)
		n=$((n + 1))
		bash -n "$f" 2>&1 | sed "s|^|  |"
		[ "${PIPESTATUS[0]}" = 0 ] || fail "bash -n: $f" ;;
	*.py)
		n=$((n + 1))
		python3 -c 'import sys; compile(open(sys.argv[1],encoding="utf-8").read(), sys.argv[1], "exec")' "$f" \
			2>&1 | tail -3 | sed "s|^|  |"
		[ "${PIPESTATUS[0]}" = 0 ] || fail "python compile: $f" ;;
	esac
done
ok "sintaxe conferida em $n script(s) do lote"

# --- 2. pins do defconfig (embutido + checker do repo) ---------------
step "pins defconfig (duplicado/conflito/espelho de fragmento)"
python3 - <<'PYEOF'
import glob, os, re, sys
errs = []
def parse(path):
    syms = {}
    try:
        lines = open(path, encoding="utf-8").read().splitlines()
    except (OSError, UnicodeDecodeError) as e:
        errs.append(f"{path}: ilegivel: {e}"); return syms
    for i, ln in enumerate(lines, 1):
        m = re.match(r"^(CONFIG_[A-Za-z0-9_]+)=(.*)$", ln)
        ns = re.match(r"^# (CONFIG_[A-Za-z0-9_]+) is not set$", ln)
        if m:
            sym, val = m.group(1), m.group(2)
            if not re.match(r'^(y|m|[0-9]+|0x[0-9a-fA-F]+|".*")$', val):
                errs.append(f"{path}:{i}: valor fora da gramatica: {ln}")
        elif ns:
            sym, val = ns.group(1), "n"
        elif ln.startswith("CONFIG_") or ln.startswith("# CONFIG_"):
            errs.append(f"{path}:{i}: linha malformada: {ln}"); continue
        else:
            continue
        if sym in syms:
            errs.append(f"{path}:{i}: pin duplicado/conflito {sym} "
                        f"({syms[sym]} vs {val})")
        syms[sym] = val
    return syms
cfg = "arch/arm64/configs"
main = os.path.join(cfg, "rodin_defconfig")
if not os.path.isfile(main):
    print(f"FAIL pins: {main} ausente"); sys.exit(1)
pins = parse(main)
if pins.get("CONFIG_ARCH_MEDIATEK") != "y":
    errs.append("rodin_defconfig sem ancora CONFIG_ARCH_MEDIATEK=y")
min_pins = int(os.environ.get("PREFLIGHT_MIN_PINS", "500"))
if len(pins) < min_pins:
    errs.append(f"rodin_defconfig truncado? {len(pins)} simbolos (<{min_pins})")
frag_pins = {}
for frag in sorted(glob.glob(os.path.join(cfg, "rodin-73-*.config"))):
    for sym, val in parse(frag).items():
        if sym in pins and pins[sym] != val:
            errs.append(f"{frag}: espelho divergente {sym}={val} "
                        f"!= defconfig {pins[sym]}")
        if sym in frag_pins and frag_pins[sym][1] != val:
            errs.append(f"{frag}: {sym}={val} diverge de "
                        f"{frag_pins[sym][0]}={frag_pins[sym][1]}")
        frag_pins[sym] = (frag, val)
for e in errs:
    print("FAIL pins:", e)
print(f"pins: defconfig={len(pins)} fragmentos={len(frag_pins)} "
      f"erros={len(errs)}")
sys.exit(1 if errs else 0)
PYEOF
[ $? = 0 ] || fail "pins defconfig (embutido)"
if [ -f scripts/check-defconfig-fonte-unica.py ]; then
	out="$(timeout 60 python3 scripts/check-defconfig-fonte-unica.py 2>&1)" \
		|| { echo "$out" | tail -5; fail "check-defconfig-fonte-unica.py"; }
	ok "check-defconfig-fonte-unica.py"
fi

# --- 3. checkers orfaos ----------------------------------------------
step "orfaos de CI"
if [ -f scripts/ci/check-ci-orfaos.py ]; then
	out="$(timeout 120 python3 scripts/ci/check-ci-orfaos.py 2>&1)" \
		|| { echo "$out" | tail -5; fail "check-ci-orfaos.py"; }
	echo "$out" | tail -1
else
	# Fallback sem o ratchet: checker novo/alterado sem mencao de
	# execucao em workflow = orfao (fail-closed, nao skip).
	for f in "${PRESENT[@]}"; do
		case "$f" in
		scripts/check*.py|scripts/check*.sh|scripts/ci/check*.py|scripts/ci/check*.sh)
			if ! grep -rqF "$(basename "$f")" .github/workflows/ 2>/dev/null &&
			   ! grep -rqF "$(basename "$f")" scripts/ci/run-lane-tests.sh 2>/dev/null; then
				fail "checker orfao (sem workflow/run-lane-tests): $f"
			fi ;;
		esac
	done
	ok "orfaos (fallback embutido; ratchet ausente nesta arvore)"
fi

# --- 4. checkpatch strict do lote ------------------------------------
step "checkpatch strict do lote"
declare -a SRC=()
for f in "${PRESENT[@]}"; do
	case "$f" in
	*.c|*.h|*.dts|*.dtsi|*.py|*.sh|*.yaml|*.yml) SRC+=("$f") ;;
	esac
done
if [ -f scripts/checkpatch.pl ] && [ "${#SRC[@]}" -gt 0 ]; then
	out="$(perl scripts/checkpatch.pl --strict --no-tree --file "${SRC[@]}" 2>&1)" \
		|| { echo "$out" | tail -20; fail "checkpatch --strict"; }
	ok "checkpatch.pl --strict em ${#SRC[@]} arquivo(s)"
else
	# Sem checkpatch.pl (overlay nao traz o upstream): strict-lite
	# deterministico - trailing whitespace, CRLF, sem newline final.
	python3 - "${SRC[@]}" <<'PYEOF'
import sys
errs = 0
for path in sys.argv[1:]:
    data = open(path, "rb").read()
    if b"\r\n" in data:
        print(f"FAIL strict-lite: CRLF em {path}"); errs += 1
    if data and not data.endswith(b"\n"):
        print(f"FAIL strict-lite: sem newline final em {path}"); errs += 1
    for i, ln in enumerate(data.split(b"\n"), 1):
        if ln != ln.rstrip(b" \t"):
            print(f"FAIL strict-lite: trailing whitespace {path}:{i}")
            errs += 1
print(f"strict-lite: {len(sys.argv)-1} arquivo(s), erros={errs}")
sys.exit(1 if errs else 0)
PYEOF
	[ $? = 0 ] || fail "checkpatch strict-lite (checkpatch.pl ausente)"
	ok "strict-lite em ${#SRC[@]} arquivo(s) (checkpatch.pl ausente no overlay)"
fi

# --- 5. apply-check lite da serie (sem rede) --------------------------
step "apply-check lite patches/rodin (series/SHA256SUMS/sha256)"
if [ -d patches/rodin ]; then
	python3 - <<'PYEOF'
import hashlib, os, sys
d = "patches/rodin"
errs = []
def lines(name):
    p = os.path.join(d, name)
    if not os.path.isfile(p):
        errs.append(f"{name} ausente"); return []
    return [l.strip() for l in open(p, encoding="utf-8") if l.strip()]
series = lines("series")
sums = {}
for l in lines("SHA256SUMS"):
    parts = l.split()
    if len(parts) != 2:
        errs.append(f"SHA256SUMS malformado: {l}"); continue
    if parts[1] in sums:
        errs.append(f"SHA256SUMS duplicado: {parts[1]}")
    sums[parts[1]] = parts[0]
ondisk = sorted(f for f in os.listdir(d) if f.endswith(".patch"))
if sorted(series) != ondisk:
    errs.append(f"series != *.patch em disco "
                f"(series-only={sorted(set(series)-set(ondisk))[:3]} "
                f"disco-only={sorted(set(ondisk)-set(series))[:3]})")
if len(series) != len(set(series)):
    errs.append("series com duplicado")
if sorted(sums) != ondisk:
    errs.append("SHA256SUMS != *.patch em disco")
for name in ondisk:
    data = open(os.path.join(d, name), "rb").read()
    if b"diff --git" not in data:
        errs.append(f"{name}: sem cabecalho diff --git")
    if name in sums and hashlib.sha256(data).hexdigest() != sums[name]:
        errs.append(f"{name}: sha256 diverge do SHA256SUMS")
for e in errs:
    print("FAIL apply-lite:", e)
print(f"apply-lite: {len(ondisk)} patch(es), erros={len(errs)}")
sys.exit(1 if errs else 0)
PYEOF
	[ $? = 0 ] || fail "apply-check lite da serie"
	ok "serie consistente (apply completo: scripts/ci/apply-check-series.sh)"
else
	fail "patches/rodin ausente"
fi

# --- 6. HOSTCC unico pre-push ----------------------------------------
# Mesma prova que mini-build.sh (hosted+D8) e kernel-d8.yml rodam
# inline no CI: gcc/g++ + -fuse-ld=bfd linkando executavel E -shared
# (crtbeginS), fail-closed e nomeado. Aqui ela roda ANTES do push,
# mas so quando o lote toca CI/toolchain/defconfig (ou forcada):
# lote de docs nao pode ser barrado por maquina local sem g++/binutils.
# Skip e sempre declarado, nunca silencioso.
step "hostcc gcc/g++ -fuse-ld=bfd (executavel + -shared/crtbeginS)"
hostcc_dispara=0
[ "${PREFLIGHT_HOSTCC:-0}" = 1 ] && hostcc_dispara=1
for f in "${PRESENT[@]}"; do
	case "$f" in
	.github/workflows/*|scripts/ci/*|.githooks/*|arch/arm64/configs/*|*defconfig*)
		hostcc_dispara=1 ;;
	esac
done
if [ "$hostcc_dispara" = 0 ]; then
	ok "hostcc nao disparado (lote sem CI/toolchain; PREFLIGHT_HOSTCC=1 forca)"
else
	hostcc_falhou=0
	for tool in gcc g++; do
		command -v "$tool" >/dev/null || {
			fail "hostcc: $tool ausente (lote toca CI/toolchain)"
			hostcc_falhou=1
		}
	done
	if [ "$hostcc_falhou" = 0 ] &&
	   ! command -v ld.bfd >/dev/null && ! command -v ld >/dev/null; then
		fail "hostcc: ld.bfd/ld ausente p/ HOSTLDFLAGS=-fuse-ld=bfd (HOSTCC=gcc); instale binutils"
		hostcc_falhou=1
	fi
	if [ "$hostcc_falhou" = 0 ]; then
		for crt in "$(gcc -print-file-name=crtbeginS.o)" \
			   "$(g++ -print-file-name=crtbeginS.o)"; do
			[ -f "$crt" ] || {
				fail "hostcc: crtbeginS.o ausente: $crt (gcc/g++ host nao linka -shared)"
				hostcc_falhou=1
			}
		done
	fi
	if [ "$hostcc_falhou" = 0 ]; then
		host_tmp="$(mktemp -d)"
		printf '#include <stdio.h>\nint main(void){puts("hostcc-ok");return 0;}\n' >"$host_tmp/h.c"
		printf '#include <cstdio>\nint main(){std::puts("hostcxx-ok");return 0;}\n' >"$host_tmp/h.cpp"
		gcc -O2 -Wall -Werror -fuse-ld=bfd "$host_tmp/h.c" -o "$host_tmp/h" 2>/dev/null &&
			[ "$("$host_tmp/h")" = "hostcc-ok" ] ||
			{ fail "hostcc: gcc host nao linka/roda executavel com -fuse-ld=bfd"; hostcc_falhou=1; }
		gcc -O2 -Wall -Werror -fPIC -shared -fuse-ld=bfd "$host_tmp/h.c" -o "$host_tmp/libh.so" 2>/dev/null &&
			test -s "$host_tmp/libh.so" ||
			{ fail "hostcc: gcc host nao linka -shared com -fuse-ld=bfd (crtbeginS)"; hostcc_falhou=1; }
		g++ -O2 -Wall -Werror -fuse-ld=bfd "$host_tmp/h.cpp" -o "$host_tmp/hpp" 2>/dev/null &&
			[ "$("$host_tmp/hpp")" = "hostcxx-ok" ] ||
			{ fail "hostcc: g++ host nao linka/roda executavel com -fuse-ld=bfd"; hostcc_falhou=1; }
		g++ -O2 -Wall -Werror -fPIC -shared -fuse-ld=bfd "$host_tmp/h.cpp" -o "$host_tmp/libhpp.so" 2>/dev/null &&
			test -s "$host_tmp/libhpp.so" ||
			{ fail "hostcc: g++ host nao linka -shared com -fuse-ld=bfd (crtbeginS)"; hostcc_falhou=1; }
		rm -rf "$host_tmp"
	fi
	[ "$hostcc_falhou" = 0 ] &&
		ok "hostcc gcc/g++ -fuse-ld=bfd executavel + -shared/crtbeginS"
fi

echo "== preflight: FAILS=$FAILS"
[ "$FAILS" = 0 ] || exit 1
echo "PASS preflight (sem rede, sem build, HW=0)"
