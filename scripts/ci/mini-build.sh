#!/bin/bash
# mini-build real 7.3 rodin - NAO-FLASHABLE, HW=0.
# Fail-closed: qualquer etapa que falhar derruba o job (set -euo pipefail,
# nenhum mascaramento de rc). Prova tres coisas na arvore pinada:
#   1. rodin_defconfig resolve no Kconfig real (simbolo descartado = FAIL)
#   2. objetos reais compilam (8250_mtk, mtk_wdt, ufs-mediatek, xsphy)
#   3. mt6899-rodin.dtb compila via dtc do kernel e so uart0 esta okay
#   4. checkpatch.pl --strict no DTS
# Nao compila Image, nao gera boot.img, nao flasha nada.
set -euo pipefail

PIN="5e357b17c0c27529e0b1b9f1cf9abac3050b4d6f" # v7.3.11
KERNEL_URL="${KERNEL_URL:-https://github.com/gregkh/linux.git}"
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
TREE="${KERNEL_TREE:-$ROOT/.kernel-tree}"
OUT="${KERNEL_OUT:-$ROOT/.kernel-out}"
DEFCONFIG="$ROOT/arch/arm64/configs/rodin_defconfig"
DTS="$ROOT/arch/arm64/boot/dts/mediatek/mt6899-rodin.dts"
JOBS="${JOBS:-$(nproc)}"

test -s "$DEFCONFIG"
test -s "$DTS"
grep -q "NAO-FLASHABLE" "$DEFCONFIG"
grep -q "NAO-FLASHABLE" "$DTS"

if [ ! -d "$TREE/.git" ]; then
	mkdir -p "$TREE"
	git -C "$TREE" init -q
	git -C "$TREE" remote add origin "$KERNEL_URL"
fi
if [ "$(git -C "$TREE" rev-parse HEAD 2>/dev/null || echo none)" != "$PIN" ]; then
	git -C "$TREE" fetch -q --depth 1 origin "$PIN"
	git -C "$TREE" checkout -q -f FETCH_HEAD
fi
test "$(git -C "$TREE" rev-parse HEAD)" = "$PIN"
echo "arvore pinada OK: $PIN"

# Overlay dos arquivos reais deste repo sobre a arvore pinada.
# Quando a arvore for importada/submodule, este passo some.
cp "$DEFCONFIG" "$TREE/arch/arm64/configs/rodin_defconfig"
cp "$DTS" "$TREE/arch/arm64/boot/dts/mediatek/mt6899-rodin.dts"
MK="$TREE/arch/arm64/boot/dts/mediatek/Makefile"
grep -qxF 'dtb-$(CONFIG_ARCH_MEDIATEK) += mt6899-rodin.dtb' "$MK" ||
	echo 'dtb-$(CONFIG_ARCH_MEDIATEK) += mt6899-rodin.dtb' >>"$MK"

MAKE=(make -C "$TREE" O="$OUT" ARCH=arm64
	CROSS_COMPILE="${CROSS_COMPILE:-aarch64-linux-gnu-}")

"${MAKE[@]}" rodin_defconfig

# Fail-closed: todo simbolo pedido tem que sobreviver ao Kconfig.
fail=0
while IFS= read -r line; do
	case "$line" in
	CONFIG_*=*)
		if ! grep -qxF "$line" "$OUT/.config"; then
			echo "FAIL defconfig: $line descartado/alterado pelo Kconfig" >&2
			fail=1
		fi
		;;
	"# CONFIG_"*" is not set")
		if ! grep -qxF "$line" "$OUT/.config"; then
			echo "FAIL defconfig: $line nao confirmado no .config" >&2
			fail=1
		fi
		;;
	esac
done <"$DEFCONFIG"
# Selecionados por ARCH_MEDIATEK, nao pedidos no defconfig:
for sym in CONFIG_MTK_TIMER=y CONFIG_ARM_GIC=y CONFIG_PINCTRL=y; do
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
	drivers/ufs/host/ufs-mediatek.o
	drivers/phy/mediatek/phy-mtk-xsphy.o
)
"${MAKE[@]}" -j"$JOBS" "${OBJECTS[@]}"
for obj in "${OBJECTS[@]}"; do
	test -s "$OUT/$obj"
	readelf -h "$OUT/$obj" | grep -q "Machine:.*AArch64"
	echo "objeto OK: $obj"
done

"${MAKE[@]}" -j"$JOBS" mediatek/mt6899-rodin.dtb
DTB="$OUT/arch/arm64/boot/dts/mediatek/mt6899-rodin.dtb"
test -s "$DTB"
DECOMP="$(dtc -I dtb -O dts "$DTB")"
grep -q 'compatible = "mediatek,mt6577-uart"' <<<"$DECOMP"
okays="$(grep -c 'status = "okay"' <<<"$DECOMP")"
if [ "$okays" -ne 1 ]; then
	echo "FAIL dtc: esperado exatamente 1 status okay (uart0), veio $okays" >&2
	exit 1
fi
echo "dtc OK: mt6899-rodin.dtb, 1 okay (uart0)"

perl "$TREE/scripts/checkpatch.pl" --no-tree --strict -f "$DTS"
echo "checkpatch OK: mt6899-rodin.dts"
echo "MINI_BUILD_OK NAO-FLASHABLE HW=0"
