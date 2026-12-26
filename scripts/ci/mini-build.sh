#!/bin/bash
# mini-build real 7.3 rodin - NAO-FLASHABLE, HW=0.
# Fail-closed: qualquer etapa que falhar derruba o job (set -euo pipefail,
# nenhum mascaramento de rc). Prova tres coisas na arvore pinada:
#   1. rodin_defconfig resolve no Kconfig real (simbolo descartado = FAIL)
#   2. objetos reais compilam (8250_mtk, mtk_wdt, xsphy,
#      clk-mt6899, pinctrl-mt6899)
#   3. clk/pinctrl MT6899 =y linkam no Image (simbolos no System.map,
#      nenhum .ko): registro apenas, nos DTS disabled, sem probe
#   4. mt6899-rodin.dtb compila via dtc do kernel e so uart0 esta okay
#   5. checkpatch.pl --strict no DTS e nos drivers MT6899
# Compila Image offline; nao gera boot.img, nao flasha nada.
set -euo pipefail

PIN="5e357b17c0c27529e0b1b9f1cf9abac3050b4d6f" # v7.3.11
KERNEL_URL="${KERNEL_URL:-https://github.com/gregkh/linux.git}"
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
TREE="${KERNEL_TREE:-$ROOT/.kernel-tree}"
OUT="${KERNEL_OUT:-$ROOT/.kernel-out}"
DEFCONFIG="$ROOT/arch/arm64/configs/rodin_defconfig"
DTS="$ROOT/arch/arm64/boot/dts/mediatek/mt6899-rodin.dts"
JOBS="${JOBS:-$(nproc)}"
# fail-closed: JOBS invalido e FAIL, nao clamp silencioso (abc/0/-1 passavam)
case "$JOBS" in ''|*[!0-9]*) echo "FAIL JOBS nao-inteiro: '$JOBS'" >&2; exit 1;; esac
if [ "$JOBS" -lt 1 ] || [ "$JOBS" -gt 12 ]; then
	echo "FAIL JOBS fora de 1..12: $JOBS (teto deivihome/CI, nunca -j16+)" >&2; exit 1
fi
# TREE/OUT sao scratch destrutivo (checkout -f/clean abaixo): nunca ROOT/HOME//.
for d in "$TREE" "$OUT"; do
	case "$d" in /|"$ROOT"|"$HOME"|"$ROOT/"|"$HOME/")
		echo "FAIL: TREE/OUT perigoso: $d" >&2; exit 1;; esac
done
# LLVM: defconfig pede CFI/SHADOW_CALL_STACK/UNWIND_PATCH_PAC_INTO_SCS
# (clang-only); com GCC os simbolos sao descartados e a guarda reprova
# (build4). CI pina LLVM_SUFFIX=-18 + EXPECTED_LLVM_MAJOR=18; local sem
# suffix usa clang/ld.lld do PATH (LLVM=1). Suffix/major invalidos ou
# divergentes = FAIL antes de qualquer fetch/build (nada de fallback GCC).
LLVM_SUFFIX="${LLVM_SUFFIX:-}"
case "$LLVM_SUFFIX" in
''|-[0-9]|-[0-9][0-9]) ;;
*) echo "FAIL LLVM_SUFFIX invalido: '$LLVM_SUFFIX' (esperado '' ou -NN)" >&2; exit 1;;
esac
EXPECTED_LLVM_MAJOR="${EXPECTED_LLVM_MAJOR:-}"
case "$EXPECTED_LLVM_MAJOR" in
''|*[!0-9]*) [ -z "$EXPECTED_LLVM_MAJOR" ] || { echo "FAIL EXPECTED_LLVM_MAJOR nao-inteiro: '$EXPECTED_LLVM_MAJOR'" >&2; exit 1; };;
esac
if [ -n "$LLVM_SUFFIX" ]; then
	suffix_major="${LLVM_SUFFIX#-}"
	if [ -n "$EXPECTED_LLVM_MAJOR" ] && [ "$EXPECTED_LLVM_MAJOR" != "$suffix_major" ]; then
		echo "FAIL LLVM_SUFFIX=$LLVM_SUFFIX != EXPECTED_LLVM_MAJOR=$EXPECTED_LLVM_MAJOR" >&2; exit 1
	fi
	EXPECTED_LLVM_MAJOR="$suffix_major"
fi
for tool in git python3 perl dtc readelf "clang$LLVM_SUFFIX" "ld.lld$LLVM_SUFFIX" "llvm-objcopy$LLVM_SUFFIX" "llvm-ar$LLVM_SUFFIX"; do
	command -v "$tool" >/dev/null || { echo "FAIL preflight: $tool ausente" >&2; exit 1; }
done
if [ -n "$EXPECTED_LLVM_MAJOR" ]; then
	for tool in "clang$LLVM_SUFFIX" "ld.lld$LLVM_SUFFIX"; do
		ver="$("$tool" --version | head -n 1)"
		major="$(printf '%s\n' "$ver" | sed -nE 's/.*(version |LLD )([0-9]+)[.].*/\2/p')"
		if [ -z "$major" ] || [ "$major" != "$EXPECTED_LLVM_MAJOR" ]; then
			echo "FAIL toolchain: $tool major '$major' != pinado $EXPECTED_LLVM_MAJOR ($ver)" >&2; exit 1
		fi
		echo "toolchain pinado OK: $ver"
	done
fi
# Remover CFI/SCS do defconfig p/ "passar no GCC" e regressao, nao fix.
for sym in CONFIG_CFI=y CONFIG_SHADOW_CALL_STACK=y CONFIG_UNWIND_PATCH_PAC_INTO_SCS=y; do
	grep -qxF "$sym" "$DEFCONFIG" || { echo "FAIL defconfig: $sym ausente (clang-only, nao remover)" >&2; exit 1; }
done
grep -qxF "CONFIG_COMMON_CLK_MT6899=y" "$DEFCONFIG" || { echo "FAIL defconfig: COMMON_CLK_MT6899=y ausente (nao =m)" >&2; exit 1; }
grep -qxF "CONFIG_PINCTRL_MT6899=y" "$DEFCONFIG" || { echo "FAIL defconfig: PINCTRL_MT6899=y ausente (nao =m)" >&2; exit 1; }

test -s "$DEFCONFIG"
test -s "$DTS"
grep -q "NAO-FLASHABLE" "$DEFCONFIG"
grep -q "NAO-FLASHABLE" "$DTS"
# Audio AFE: 6 nos disabled, zero dai-link/DL0/FS19xx/IPIC/playback.
python3 "$ROOT/scripts/check-rodin-audio-afe-disabled.py" --root "$ROOT"

if [ ! -e "$TREE/.git" ]; then # dir ou arquivo (worktree)
	mkdir -p "$TREE"
	git -C "$TREE" init -q
	git -C "$TREE" remote add origin "$KERNEL_URL"
fi
head_pin="$(git -C "$TREE" rev-parse HEAD 2>/dev/null)" || head_pin=none
if [ "$head_pin" != "$PIN" ]; then
	git -C "$TREE" fetch -q --depth 1 origin "$PIN"
fi
# Arvore suja de run anterior (overlay/injecoes/tamper) NAO pode ser
# reusada so porque HEAD==PIN: reset tracked + remove untracked do
# scratch, depois o overlay e reaplicado do zero.
git -C "$TREE" checkout -q -f "$PIN"
git -C "$TREE" clean -q -fdx
test "$(git -C "$TREE" rev-parse HEAD)" = "$PIN"
test -z "$(git -C "$TREE" status --porcelain)"
echo "arvore pinada OK: $PIN"

# Overlay dos arquivos reais deste repo sobre a arvore pinada.
# Quando a arvore for importada/submodule, este passo some.
cp "$DEFCONFIG" "$TREE/arch/arm64/configs/rodin_defconfig"
cp "$DTS" "$TREE/arch/arm64/boot/dts/mediatek/mt6899-rodin.dts"
# DTS consolidado inclui fragmentos mt6899*.dtsi (recursivo) e
# dt-bindings/pinctrl/mt6899-pinfunc.h: sem copiar, dtb nao compila
# na arvore pinada (includes nao existem upstream).
ndtsi=0
for f in "$ROOT"/arch/arm64/boot/dts/mediatek/mt6899*.dtsi; do
	test -s "$f" || { echo "FAIL dtsi ausente/vazio: $f" >&2; exit 1; }
	cp "$f" "$TREE/arch/arm64/boot/dts/mediatek/$(basename "$f")"
	ndtsi=$((ndtsi + 1))
done
[ "$ndtsi" -ge 1 ] || { echo "FAIL: nenhum mt6899*.dtsi" >&2; exit 1; }
mkdir -p "$TREE/include/dt-bindings/pinctrl"
test -s "$ROOT/include/dt-bindings/pinctrl/mt6899-pinfunc.h"
cp "$ROOT/include/dt-bindings/pinctrl/mt6899-pinfunc.h" \
	"$TREE/include/dt-bindings/pinctrl/mt6899-pinfunc.h"
# Drivers clk/pinctrl MT6899 deste repo + header de clock ids.
for f in drivers/clk/mediatek/clk-mt6899.c \
	drivers/clk/mediatek/clk-mt6899-apmixedsys.c \
	drivers/clk/mediatek/clk-mt6899-mmsys.c \
	drivers/pinctrl/mediatek/pinctrl-mt6899.c \
	drivers/pinctrl/mediatek/pinctrl-mt6899.h \
	drivers/pinctrl/mediatek/pinctrl-mt6899-iocfg.h \
	drivers/pinctrl/mediatek/mtk-eint-mt6899.c \
	drivers/pinctrl/mediatek/mtk-eint-mt6899.h \
	include/dt-bindings/clock/mt6899-clk.h \
	include/dt-bindings/clock/mt6899-mmsys-clk.h; do
	test -s "$ROOT/$f"
	cp "$ROOT/$f" "$TREE/$f"
done
# Kconfig/Makefile: injeta os fragmentos MT6899 na arvore pinada.
# Idempotente e fail-closed: marcador ausente ou simbolo duplicado
# derruba o build em vez de linkar pela metade.
python3 "$ROOT/scripts/ci/inject_mt6899_overlay.py" "$ROOT" "$TREE"

# Fail-closed anti-regressao (CI 0d7e6b9): todo obj- do fragmento clk
# tem que ter o .c copiado no overlay, senao make morre "No rule to
# make target" so depois de ~15 min de build.
for obj in $(sed -n 's/^obj-[^ ]* += //p' "$ROOT/drivers/clk/mediatek/Makefile.mt6899"); do
	test -s "$TREE/drivers/clk/mediatek/${obj%.o}.c" || { echo "FAIL overlay: $obj sem fonte copiada" >&2; exit 1; }
done
MK="$TREE/arch/arm64/boot/dts/mediatek/Makefile"
grep -qxF 'dtb-$(CONFIG_ARCH_MEDIATEK) += mt6899-rodin.dtb' "$MK" ||
	echo 'dtb-$(CONFIG_ARCH_MEDIATEK) += mt6899-rodin.dtb' >>"$MK"

mkdir -p "$OUT"
rm -f "$OUT/.config" "$OUT/System.map" \
	"$OUT/arch/arm64/boot/Image" \
	"$OUT/arch/arm64/boot/dts/mediatek/mt6899-rodin.dtb"
MAKE=(make -C "$TREE" O="$OUT" ARCH=arm64 "LLVM=${LLVM_SUFFIX:-1}"
	CROSS_COMPILE="${CROSS_COMPILE:-aarch64-linux-gnu-}")

"${MAKE[@]}" rodin_defconfig

# Fail-closed: todo simbolo pedido tem que sobreviver ao Kconfig.
fail=0
while IFS= read -r line; do
	case "$line" in
	CONFIG_*=m)
		# =m pedido pode resolver =y (select/deps): mais forte, ok.
		# Ausente/not-set = simbolo morto ou dep desligada: FAIL.
		sym=${line%%=*}
		if ! grep -qxE "$sym=[ym]" "$OUT/.config"; then
			echo "FAIL defconfig: $line descartado pelo Kconfig" >&2
			fail=1
		fi
		;;
	CONFIG_*=*)
		if ! grep -qxF "$line" "$OUT/.config"; then
			echo "FAIL defconfig: $line descartado/alterado pelo Kconfig" >&2
			fail=1
		fi
		;;
	"# CONFIG_"*" is not set")
		# Pin fail-closed: ausente do .config tambem e off (dep
		# desligada omite a linha); FAIL so se ligou =y/=m.
		sym=${line#\# }; sym=${sym%% *}
		if grep -qxE "$sym=[ym]" "$OUT/.config"; then
			echo "FAIL defconfig: $line violado no .config" >&2
			fail=1
		fi
		;;
	''|'#'*) ;; # vazio/comentario comum
	*)
		echo "FAIL defconfig: linha malformada ignorada seria fail-open: $line" >&2
		fail=1
		;;
	esac
done <"$DEFCONFIG"
# Selecionados por ARCH_MEDIATEK, nao pedidos no defconfig:
# COMMON_CLK_MEDIATEK=y tem que vir do select do COMMON_CLK_MT6899.
for sym in CONFIG_MTK_TIMER=y CONFIG_ARM_GIC=y CONFIG_PINCTRL=y CONFIG_COMMON_CLK_MEDIATEK=y CONFIG_COMMON_CLK_MEDIATEK_FHCTL=y; do
	if ! grep -qxF "$sym" "$OUT/.config"; then
		echo "FAIL defconfig: select esperado ausente: $sym" >&2
		fail=1
	fi
done
test "$fail" -eq 0
echo "defconfig OK: todos os simbolos resolveram"

OBJECTS=(
	drivers/tty/serial/8250/8250_mtk.o
	drivers/watchdog/mtk_wdt.o
	# ufs-mediatek.o fora: SCSI_UFS_MEDIATEK off (PM off, fail-closed);
	# objeto upstream nem compila sem PM (dev_pm_info). Volta com PM.
	drivers/phy/mediatek/phy-mtk-xsphy.o
	drivers/clk/mediatek/clk-mt6899.o
	drivers/clk/mediatek/clk-mt6899-apmixedsys.o
	drivers/clk/mediatek/clk-mt6899-mmsys.o
	drivers/pinctrl/mediatek/pinctrl-mt6899.o
)
"${MAKE[@]}" -j"$JOBS" "${OBJECTS[@]}"
for obj in "${OBJECTS[@]}"; do
	test -s "$OUT/$obj"
	LC_ALL=C readelf -h "$OUT/$obj" | grep -q "Machine:.*AArch64"
	echo "objeto OK: $obj"
done

"${MAKE[@]}" -j"$JOBS" mediatek/mt6899-rodin.dtb
DTB="$OUT/arch/arm64/boot/dts/mediatek/mt6899-rodin.dtb"
test -s "$DTB"
DECOMP="$(dtc -I dtb -O dts "$DTB")"
grep -q 'compatible = "mediatek,mt6577-uart"' <<<"$DECOMP"
okays="$(awk '/status = "okay"/{c++} END{print c+0}' <<<"$DECOMP")"
if [ "$okays" -ne 1 ]; then
	echo "FAIL dtc: esperado exatamente 1 status okay (uart0), veio $okays" >&2
	exit 1
fi
echo "dtc OK: mt6899-rodin.dtb, 1 okay (uart0)"

# Image: clk/pinctrl =y tem que linkar no vmlinux, nao virar .ko.
"${MAKE[@]}" -j"$JOBS" Image
IMAGE="$OUT/arch/arm64/boot/Image"
test -s "$IMAGE"
test "$(od -An -tx1 -j56 -N4 "$IMAGE" | tr -d ' \n')" = "41524d64"
for sym in clk_mt6899_top_probe clk_mt6899_apmixed_probe clk_mt6899_mmsys_probe mt6899_pinctrl_probe; do
	if ! grep -q " $sym\$" "$OUT/System.map"; then
		echo "FAIL Image: simbolo $sym ausente do System.map" >&2
		exit 1
	fi
	echo "simbolo no Image OK: $sym"
done
for ko in clk-mt6899.ko clk-mt6899-apmixedsys.ko clk-mt6899-mmsys.ko pinctrl-mt6899.ko; do
	if find "$OUT" -name "$ko" -print -quit | grep -q .; then
		echo "FAIL Image: $ko existe, driver tinha que ser built-in" >&2
		exit 1
	fi
done
echo "Image OK: $(stat -c%s "$IMAGE") bytes, clk/pinctrl built-in"

# checkpatch em TODOS os mt6899*.dts/.dtsi, nao so no .dts: fragmento
# novo com warning nao pode passar despercebido (ran=0 = FAIL).
ran=0
for f in "$ROOT"/arch/arm64/boot/dts/mediatek/mt6899*.dts*; do
	test -s "$f" || { echo "FAIL checkpatch: $f ausente/vazio" >&2; exit 1; }
	perl "$TREE/scripts/checkpatch.pl" --no-tree --strict -f "$f"
	ran=$((ran + 1))
done
if [ "$ran" -eq 0 ]; then echo "FAIL checkpatch: nenhum DTS conferido" >&2; exit 1; fi
echo "checkpatch DTS OK: $ran arquivos"
perl "$TREE/scripts/checkpatch.pl" --no-tree --strict -f \
	"$ROOT/drivers/clk/mediatek/clk-mt6899.c" \
	"$ROOT/drivers/clk/mediatek/clk-mt6899-apmixedsys.c" \
	"$ROOT/drivers/clk/mediatek/clk-mt6899-mmsys.c" \
	"$ROOT/drivers/pinctrl/mediatek/pinctrl-mt6899.c" \
	"$ROOT/drivers/pinctrl/mediatek/mtk-eint-mt6899.c"
echo "checkpatch OK: mt6899*.dts* + clk/pinctrl MT6899"
echo "MINI_BUILD_OK NAO-FLASHABLE HW=0"
