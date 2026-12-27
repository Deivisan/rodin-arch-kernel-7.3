#!/bin/bash
# dt-binding fase B upstream 7.3 rodin - NAO-FLASHABLE, HW=0.
# Fail-closed, sem mascarar: o Makefile upstream mascara rc de
# dt-doc-validate/yamllint/dt-check-style (|| tru[e], so toca stamp) e
# de dt-validate (scripts/Makefile.dtbs || tru[e]). Por isso este gate
# NAO confia no rc do make sozinho: roda os checkers direto, exige os
# stamps, e compara violacoes dt-validate (examples+DTB) com baseline
# exata/ratchet (scripts/ci/dt-binding-baseline.txt). Verde aqui =
# 59 schemas validos no meta-schema + examples/DTB sem violacao nova.
# Nao credita HW, nao habilita no, nao autoriza flash.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"
TREE="${KERNEL_TREE:-$ROOT/.kernel-tree}"
OUT="${KERNEL_OUT:-$ROOT/.kernel-out-dtbs}"
DTBS_OUT="${DTBS_OUT:-$ROOT/.dtbs-out/upstream}"
VENV="${DTBS_VENV:-$ROOT/.dtbs-venv}"
JOBS="${JOBS:-4}"
case "$JOBS" in ''|*[!0-9]*) echo "FAIL JOBS nao-inteiro: '$JOBS'" >&2; exit 1;; esac
if [ "$JOBS" -lt 1 ] || [ "$JOBS" -gt 12 ]; then
	echo "FAIL JOBS fora de 1..12: $JOBS" >&2; exit 1
fi
for d in "$TREE" "$OUT" "$VENV"; do
	case "$d" in /|"$ROOT"|"$HOME"|"$ROOT/"|"$HOME/")
		echo "FAIL: path scratch perigoso: $d" >&2; exit 1;; esac
done
for f in scripts/ci/dt-binding-upstream.py \
	scripts/ci/dt-binding-check.sh \
	scripts/ci/dt-binding-expected.txt \
	scripts/ci/dt-binding-baseline.txt \
	scripts/ci/dt-binding-warnings-allowed.txt \
	scripts/ci/requirements-dtbs.txt \
	scripts/ci/mini-build.sh; do
	test -s "$f" || { echo "FAIL dt-binding-upstream: ausente $f" >&2; exit 1; }
done
# PIN unico: o mesmo do mini-build (divergir = FAIL, nao pin proprio).
PIN="$(sed -n 's/^PIN="\([0-9a-f]\{40\}\)".*/\1/p' scripts/ci/mini-build.sh)"
[ -n "$PIN" ] || { echo "FAIL: PIN nao achado em mini-build.sh" >&2; exit 1; }
KERNEL_URL="${KERNEL_URL:-https://github.com/gregkh/linux.git}"
mkdir -p "$DTBS_OUT"
echo "dt-binding fase B: PIN=$PIN JOBS=$JOBS" | tee "$DTBS_OUT/resumo.txt"

# --- venv pinado (versao exata + hash; ferramenta ausente = FAIL) ---
python3 -m venv "$VENV"
"$VENV/bin/pip" install -q --require-hashes \
	-r scripts/ci/requirements-dtbs.txt
"$VENV/bin/pip" freeze >"$DTBS_OUT/pip-freeze.txt"
for tool in dt-doc-validate dt-mk-schema dt-validate dt-extract-example yamllint; do
	test -x "$VENV/bin/$tool" || {
		echo "FAIL: $tool ausente no venv (nunca skip)" >&2; exit 1; }
done
[ "$("$VENV/bin/dt-doc-validate" --version)" = "2026.12" ] || {
	echo "FAIL: dtschema != 2026.12 pinado" >&2; exit 1; }
export PATH="$VENV/bin:$PATH"

# --- fase A (forma/conjunto/mutantes) com o python do venv ---
bash scripts/ci/dt-binding-check.sh 2>&1 | tee "$DTBS_OUT/fase-a.log"
test -s .dtbs-out/cobertura.txt
cp .dtbs-out/cobertura.txt "$DTBS_OUT/cobertura.txt"

# --- arvore pinada limpa + overlay (colisao diferente = FAIL) ---
if [ ! -e "$TREE/.git" ]; then
	mkdir -p "$TREE"
	git -C "$TREE" init -q
	git -C "$TREE" remote add origin "$KERNEL_URL"
fi
head_pin="$(git -C "$TREE" rev-parse HEAD 2>/dev/null)" || head_pin=none
if [ "$head_pin" != "$PIN" ]; then
	git -C "$TREE" fetch -q --depth 1 origin "$PIN"
fi
git -C "$TREE" checkout -q -f "$PIN"
git -C "$TREE" clean -q -fdx
test "$(git -C "$TREE" rev-parse HEAD)" = "$PIN"
test -z "$(git -C "$TREE" status --porcelain)"
python3 scripts/ci/dt-binding-upstream.py overlay "$ROOT" "$TREE" \
	2>&1 | tee "$DTBS_OUT/overlay.log"
SCHEMA_FILES="$(python3 scripts/ci/dt-binding-upstream.py schema-files "$ROOT")"
echo "$SCHEMA_FILES" | tr ':' '\n' >"$DTBS_OUT/schema-files.txt"
NSCHEMA="$(wc -l <"$DTBS_OUT/schema-files.txt")"
[ "$NSCHEMA" -ge 1 ] || { echo "FAIL: DT_SCHEMA_FILES vazio" >&2; exit 1; }
echo "DT_SCHEMA_FILES: $NSCHEMA bindings" | tee -a "$DTBS_OUT/resumo.txt"
# lista @arquivo p/ checkers diretos (paths na arvore)
sed "s|^|$TREE/|" "$DTBS_OUT/schema-files.txt" >"$DTBS_OUT/schema-paths.txt"

# --- checkers diretos fail-closed (rc real, sem mascaramento) ---
# Falha expoe o log no stdout do CI (artifact so sobe em verde).
run_logged() { # $1=log, resto=comando
	local log="$1"; shift
	"$@" >"$log" 2>&1 || { cat "$log" >&2; return 1; }
}
run_logged "$DTBS_OUT/dt-doc-validate.log" \
	dt-doc-validate -n -u "$TREE/Documentation/devicetree/bindings" \
	@"$DTBS_OUT/schema-paths.txt"
run_logged "$DTBS_OUT/yamllint.log" \
	yamllint -f parsable \
	-c "$TREE/Documentation/devicetree/bindings/.yamllint" \
	$(cat "$DTBS_OUT/schema-paths.txt")
run_logged "$DTBS_OUT/dt-check-style.log" \
	python3 "$TREE/scripts/dtc/dt-check-style" \
	@"$DTBS_OUT/schema-paths.txt"
echo "dt-doc-validate/yamllint/dt-check-style: OK ($NSCHEMA)" \
	| tee -a "$DTBS_OUT/resumo.txt"

MAKE=(make -C "$TREE" O="$OUT" ARCH=arm64 "LLVM=${LLVM_SUFFIX:-1}"
	CROSS_COMPILE="${CROSS_COMPILE:-aarch64-linux-gnu-}" -j"$JOBS")
mkdir -p "$OUT"
run_logged "$DTBS_OUT/defconfig.log" "${MAKE[@]}" rodin_defconfig
test -s "$OUT/.config"

# --- dt_binding_check upstream (schemas + examples) ---
# rc do make nao basta (|| tru[e] interno): stamps obrigatorios abaixo.
run_logged "$DTBS_OUT/dt_binding_check.log" \
	"${MAKE[@]}" dt_binding_check DT_SCHEMA_FILES="$SCHEMA_FILES"
BIND_OUT="$OUT/Documentation/devicetree/bindings"
for stamp in .dt-binding.checked .yamllint.checked .dt-style.checked; do
	test -e "$BIND_OUT/$stamp" || {
		echo "FAIL: stamp $stamp ausente (checker upstream falhou" \
			"e o make mascarou; ver dt_binding_check.log)" >&2
		exit 1; }
done
test -s "$BIND_OUT/processed-schema.json"
python3 scripts/ci/dt-binding-upstream.py warnings \
	"$DTBS_OUT/dt_binding_check.log" \
	scripts/ci/dt-binding-warnings-allowed.txt
# examples: contagem exata + dt-validate direto (sem || tru[e])
find "$BIND_OUT" -name '*.example.dtb' | sort >"$DTBS_OUT/examples.txt"
NEX="$(wc -l <"$DTBS_OUT/examples.txt")"
[ "$NEX" -eq "$NSCHEMA" ] || {
	echo "FAIL: examples $NEX != bindings $NSCHEMA" >&2; exit 1; }
# rc do dt-validate nao e o gate: violacoes vao p/ baseline exata
# abaixo (nova/obsoleta = FAIL). Expor log p/ diagnostico no CI.
vrc=0
dt-validate -l "$SCHEMA_FILES" \
	-u "$TREE/Documentation/devicetree/bindings" \
	-p "$BIND_OUT/processed-schema.json" \
	$(cat "$DTBS_OUT/examples.txt") \
	>"$DTBS_OUT/dt-validate-examples.log" 2>&1 || vrc=$?
echo "dt-validate examples rc=$vrc (baseline exata decide)"
cat "$DTBS_OUT/dt-validate-examples.log"
echo "dt_binding_check: OK (stamps + $NEX examples)" \
	| tee -a "$DTBS_OUT/resumo.txt"

# --- dtbs_check escopo rodin: so o DTB rodin, CHECK_DTBS=y ---
build_dtb() {
	"${MAKE[@]}" CHECK_DTBS=y DT_SCHEMA_FILES="$SCHEMA_FILES" \
		mediatek/mt6899-rodin.dtb >>"$DTBS_OUT/dtbs_check.log" 2>&1
	test -s "$OUT/arch/arm64/boot/dts/mediatek/mt6899-rodin.dtb"
}
validate_dtb() { # $1 = log; rc nao e gate, baseline exata decide
	local vrc=0
	dt-validate -l "$SCHEMA_FILES" \
		-u "$TREE/Documentation/devicetree/bindings" \
		-p "$BIND_OUT/processed-schema.json" \
		"$OUT/arch/arm64/boot/dts/mediatek/mt6899-rodin.dtb" \
		>"$1" 2>&1 || vrc=$?
	echo "dt-validate dtb rc=$vrc (baseline exata decide)"
	cat "$1"
}
: >"$DTBS_OUT/dtbs_check.log"
build_dtb
validate_dtb "$DTBS_OUT/dt-validate-dtb.log"
python3 scripts/ci/dt-binding-upstream.py baseline \
	scripts/ci/dt-binding-baseline.txt \
	"$DTBS_OUT/dt-validate-examples.log" \
	"$DTBS_OUT/dt-validate-dtb.log" | tee -a "$DTBS_OUT/resumo.txt"
cp "$OUT/arch/arm64/boot/dts/mediatek/mt6899-rodin.dtb" "$DTBS_OUT/"
(cd "$DTBS_OUT" && sha256sum mt6899-rodin.dtb >SHA256SUMS \
	&& sha256sum -c SHA256SUMS)

# --- mutantes upstream: obrigados a falhar nomeando prop/schema ---
# Restaura byte a byte (hash conferido); mutante verde ou falha sem
# agulha = gate reprovado (infra nao conta como prova).
mutant_file() {
	case "$1" in
	prop-inventada) echo "$TREE/arch/arm64/boot/dts/mediatek/mt6899-rodin.dts";;
	cells-errado) echo "$TREE/arch/arm64/boot/dts/mediatek/mt6899-clocks.dtsi";;
	example-quebrado) echo "$TREE/Documentation/devicetree/bindings/clock/mediatek,mt6899-clock.yaml";;
	*) echo "FAIL mutante desconhecido: $1" >&2; return 1;;
	esac
}
for m in $(python3 scripts/ci/dt-binding-upstream.py mutant-list); do
	needle="$(python3 scripts/ci/dt-binding-upstream.py mutant-needle "$m")"
	target="$(mutant_file "$m")"
	cp "$target" "$DTBS_OUT/mutant-$m.orig"
	orig_sha="$(sha256sum "$target" | cut -d' ' -f1)"
	python3 scripts/ci/dt-binding-upstream.py mutant "$m" "$TREE"
	mlog="$DTBS_OUT/mutant-$m.log"
	# mutante e obrigado a falhar: rc capturado e conferido abaixo
	# (funcao em contexto || nao mascara: mrc!=0 e exigido).
	mutant_run() {
	if [ "$m" = "example-quebrado" ]; then
		"${MAKE[@]}" dt_binding_check \
			DT_SCHEMA_FILES="Documentation/devicetree/bindings/clock/mediatek,mt6899-clock.yaml" \
			>"$mlog" 2>&1
		# -m sem -l: compatible quebrado nao casa schema nenhum;
		# com -l o generated-compatibles sai do escopo e o
		# unmatched cala (mascara). Sem -m tambem cala.
		dt-validate -m \
			-u "$TREE/Documentation/devicetree/bindings" \
			-p "$BIND_OUT/processed-schema.json" \
			"$BIND_OUT/clock/mediatek,mt6899-clock.example.dtb" \
			>>"$mlog" 2>&1
		python3 scripts/ci/dt-binding-upstream.py baseline \
			scripts/ci/dt-binding-baseline.txt "$mlog" >>"$mlog" 2>&1
	else
		build_dtb
		validate_dtb "$mlog"
		python3 scripts/ci/dt-binding-upstream.py baseline \
			scripts/ci/dt-binding-baseline.txt \
			"$DTBS_OUT/dt-validate-examples.log" "$mlog" >>"$mlog" 2>&1
	fi
	}
	mrc=0
	mutant_run || mrc=$?
	cp "$DTBS_OUT/mutant-$m.orig" "$target"
	[ "$(sha256sum "$target" | cut -d' ' -f1)" = "$orig_sha" ] || {
		echo "FAIL mutante $m: restore divergiu" >&2; exit 1; }
	if [ "$mrc" -eq 0 ]; then
		echo "FAIL mutante $m PASSOU verde (gate nao morde)" >&2; exit 1
	fi
	grep -qF "$needle" "$mlog" || {
		echo "FAIL mutante $m falhou sem nomear '$needle'" >&2; exit 1; }
	echo "mutante $m: vermelho nomeando '$needle' OK" \
		| tee -a "$DTBS_OUT/resumo.txt"
done
# arvore restaurada tem que voltar ao baseline exato
build_dtb
validate_dtb "$DTBS_OUT/dt-validate-dtb-final.log"
python3 scripts/ci/dt-binding-upstream.py baseline \
	scripts/ci/dt-binding-baseline.txt \
	"$DTBS_OUT/dt-validate-examples.log" \
	"$DTBS_OUT/dt-validate-dtb-final.log"
echo "dt-binding fase B OK (upstream, escopo rodin, mutantes vermelhos)" \
	| tee -a "$DTBS_OUT/resumo.txt"
