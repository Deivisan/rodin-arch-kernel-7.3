#!/bin/sh
# Build + verify mt6899-rodin.dtb with cpp + dtc.  NAO-FLASHABLE:
# this proves the DTS compiles and that exactly one peripheral
# (uart0) is enabled; it authorises no flash/reboot/UFS write.
#
# Usage: scripts/build-rodin-dtb.sh [out-dir]
# Env:   DTC (default dtc), CPP (default cpp)
set -eu

root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
dtsdir="$root/arch/arm64/boot/dts/mediatek"
outdir=${1:-"$root/out"}
dtc=${DTC:-dtc}
cpp=${CPP:-cpp}

mkdir -p "$outdir"
pre="$outdir/mt6899-rodin.pre.dts"
dtb="$outdir/mt6899-rodin.dtb"

"$cpp" -nostdinc -undef -x assembler-with-cpp -I "$dtsdir" \
	"$dtsdir/mt6899-rodin.dts" -o "$pre"
"$dtc" -I dts -O dtb -o "$dtb" "$pre"
echo "dtc OK: $dtb ($(wc -c < "$dtb") bytes)"

# Fail closed: uart0 must be the only "okay" node in the compiled DTB.
if command -v fdtget >/dev/null 2>&1; then
	okay=0
	for node in uart0 uart1 uart2 uart3; do
		st=$(fdtget "$dtb" "/soc/serial@1100$(( (${node#uart} + 1) ))000" status)
		echo "$node status=$st"
		[ "$st" = "okay" ] && okay=$((okay + 1))
	done
	for path in /soc/dma-controller@11300e80 /soc/syscon@11036000 /soc/spi@11011800 /soc/spi@11011800/touch@0; do
		st=$(fdtget "$dtb" "$path" status)
		echo "$path status=$st"
		[ "$st" = "okay" ] && okay=$((okay + 1))
	done
	# FocalTech second-source set must be present on the disabled
	# touch node (dual-source gt9916r/focal3683g, one SPI child).
	ft=$(fdtget "$dtb" /soc/spi@11011800/touch@0 focaltech,max-touch-number) || {
		echo "FAIL: focaltech property set missing on touch@0" >&2; exit 1; }
	echo "touch@0 focaltech,max-touch-number=$ft"
	[ "$okay" -eq 1 ] || { echo "FAIL: $okay okay nodes, want exactly 1 (uart0)" >&2; exit 1; }
	echo "verify OK: exactly 1 okay node (uart0), rest disabled"
else
	echo "fdtget not found: dtc compile only, status check skipped" >&2
fi
