#!/bin/bash
# mini-build real 7.3 rodin - NAO-FLASHABLE, HW=0.
# Fail-closed: qualquer etapa que falhar derruba o job (set -euo pipefail,
# nenhum mascaramento de rc). Prova tres coisas na arvore pinada:
#   1. rodin_defconfig resolve no Kconfig real (simbolo descartado = FAIL)
#   2. objetos reais compilam (8250_mtk, mtk_wdt, ufs-mediatek, xsphy,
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
[ "$JOBS" -le 12 ] || JOBS=12 # teto deivihome/CI: nunca -j16+
for tool in git python3 perl dtc readelf "${CROSS_COMPILE:-aarch64-linux-gnu-}gcc"; do
	command -v "$tool" >/dev/null || { echo "FAIL preflight: $tool ausente" >&2; exit 1; }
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
# DTS consolidado inclui fragmentos mt6899*.dtsi (recursivo) e
# dt-bindings/pinctrl/mt6899-pinfunc.h: sem copiar, dtb nao compila
# na arvore pinada (includes nao existem upstream).
for f in "$ROOT"/arch/arm64/boot/dts/mediatek/mt6899*.dtsi; do
	cp "$f" "$TREE/arch/arm64/boot/dts/mediatek/$(basename "$f")"
done
mkdir -p "$TREE/include/dt-bindings/pinctrl"
cp "$ROOT/include/dt-bindings/pinctrl/mt6899-pinfunc.h" \
	"$TREE/include/dt-bindings/pinctrl/mt6899-pinfunc.h"
# Drivers clk/pinctrl MT6899 deste repo + header de clock ids.
for f in drivers/clk/mediatek/clk-mt6899.c \
	drivers/clk/mediatek/clk-mt6899-apmixedsys.c \
	drivers/pinctrl/mediatek/pinctrl-mt6899.c \
	drivers/pinctrl/mediatek/pinctrl-mt6899.h \
	drivers/pinctrl/mediatek/mtk-eint-mt6899.c \
	drivers/pinctrl/mediatek/mtk-eint-mt6899.h \
	include/dt-bindings/clock/mt6899-clk.h; do
	test -s "$ROOT/$f"
	cp "$ROOT/$f" "$TREE/$f"
done
# Kconfig/Makefile: injeta os fragmentos MT6899 na arvore pinada.
# Idempotente e fail-closed: marcador ausente ou simbolo duplicado
# derruba o build em vez de linkar pela metade.
python3 - "$ROOT" "$TREE" <<'PYEOF'
import pathlib, sys
root, tree = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
def inject_kconfig(frag_rel, target_rel, symbol):
    frag = (root / frag_rel).read_text()
    # Fragmento tem cabecalho explicativo; o config comeca no simbolo.
    body = frag[frag.index("config " + symbol):]
    target = tree / target_rel
    text = target.read_text()
    if ("config " + symbol) in text:
        if body.strip() not in text:
            sys.exit(f"FAIL Kconfig: {symbol} ja existe diferente em {target_rel}")
        return
    if not text.rstrip().endswith("endmenu"):
        sys.exit(f"FAIL Kconfig: {target_rel} nao termina em endmenu")
    head = text.rstrip()[: -len("endmenu")].rstrip() + "\n\n"
    target.write_text(head + body.rstrip() + "\n\nendmenu\n")
def inject_makefile(frag_rel, target_rel):
    lines = [ln for ln in (root / frag_rel).read_text().splitlines()
             if ln.startswith("obj-")]
    # pinctrl fragment has 2 obj- lines (pinctrl + eint data);
    # zero lines is the fail-closed case, not "not exactly one".
    if not lines:
        sys.exit(f"FAIL Makefile: {frag_rel} sem linha obj-")
    if len(set(lines)) != len(lines):
        sys.exit(f"FAIL Makefile: {frag_rel} com linha obj- duplicada")
    target = tree / target_rel
    text = target.read_text()
    missing = [ln for ln in lines if ln not in text.splitlines()]
    if missing:
        target.write_text(text.rstrip() + "\n" + "\n".join(missing) + "\n")
inject_kconfig("drivers/clk/mediatek/Kconfig.mt6899",
               "drivers/clk/mediatek/Kconfig", "COMMON_CLK_MT6899")
inject_kconfig("drivers/pinctrl/mediatek/Kconfig.mt6899",
               "drivers/pinctrl/mediatek/Kconfig", "PINCTRL_MT6899")
inject_makefile("drivers/clk/mediatek/Makefile.mt6899",
                "drivers/clk/mediatek/Makefile")
inject_makefile("drivers/pinctrl/mediatek/Makefile.mt6899",
                "drivers/pinctrl/mediatek/Makefile")
print("overlay clk/pinctrl MT6899 OK")
PYEOF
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
# COMMON_CLK_MEDIATEK=y tem que vir do select do COMMON_CLK_MT6899.
for sym in CONFIG_MTK_TIMER=y CONFIG_ARM_GIC=y CONFIG_PINCTRL=y CONFIG_COMMON_CLK_MEDIATEK=y CONFIG_COMMON_CLK_MEDIATEK_PLL=y CONFIG_COMMON_CLK_MEDIATEK_PLLFHCTL=y; do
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
	drivers/clk/mediatek/clk-mt6899.o
	drivers/clk/mediatek/clk-mt6899-apmixedsys.o
	drivers/pinctrl/mediatek/pinctrl-mt6899.o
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

# Image: clk/pinctrl =y tem que linkar no vmlinux, nao virar .ko.
"${MAKE[@]}" -j"$JOBS" Image
IMAGE="$OUT/arch/arm64/boot/Image"
test -s "$IMAGE"
test "$(od -An -tx1 -j56 -N4 "$IMAGE" | tr -d ' \n')" = "41524d64"
for sym in clk_mt6899_top_probe clk_mt6899_apmixed_probe mt6899_pinctrl_probe; do
	if ! grep -q " $sym\$" "$OUT/System.map"; then
		echo "FAIL Image: simbolo $sym ausente do System.map" >&2
		exit 1
	fi
	echo "simbolo no Image OK: $sym"
done
for ko in clk-mt6899.ko clk-mt6899-apmixedsys.ko pinctrl-mt6899.ko; do
	if find "$OUT" -name "$ko" -print -quit | grep -q .; then
		echo "FAIL Image: $ko existe, driver tinha que ser built-in" >&2
		exit 1
	fi
done
echo "Image OK: $(stat -c%s "$IMAGE") bytes, clk/pinctrl built-in"

perl "$TREE/scripts/checkpatch.pl" --no-tree --strict -f "$DTS"
perl "$TREE/scripts/checkpatch.pl" --no-tree --strict -f \
	"$ROOT/drivers/clk/mediatek/clk-mt6899.c" \
	"$ROOT/drivers/clk/mediatek/clk-mt6899-apmixedsys.c" \
	"$ROOT/drivers/pinctrl/mediatek/pinctrl-mt6899.c"
echo "checkpatch OK: mt6899-rodin.dts + clk/pinctrl MT6899"
echo "MINI_BUILD_OK NAO-FLASHABLE HW=0"
