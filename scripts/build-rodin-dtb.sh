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
	for path in /soc/dma-controller@11300e80 /soc/syscon@11036000; do
		st=$(fdtget "$dtb" "$path" status)
		echo "$path status=$st"
		[ "$st" = "okay" ] && okay=$((okay + 1))
	done
	# Reserved memory: the four vendor dynamic pools must stay
	# disabled (they allocate nothing while disabled) and no
	# LK-owned region (scp_share/ATF/TEE/framebuffer) may be
	# described here -- duplicating the LK is a failure.
	for path in /reserved-memory/mkp-kernel-code-protection-memory \
		/reserved-memory/ccci-dpmaif-cache-memory \
		/reserved-memory/ccci-dpmaif-nocache-memory \
		/reserved-memory/ssmr-reserved-cma-memory; do
		st=$(fdtget "$dtb" "$path" status)
		echo "$path status=$st"
		[ "$st" = "disabled" ] || { echo "FAIL: $path not disabled" >&2; exit 1; }
	done
	reg=$(fdtget -t x "$dtb" /reserved-memory/pmsg@6ec00000 reg)
	echo "/reserved-memory/pmsg@6ec00000 reg=$reg"
	[ "$reg" = "0 6ec00000 0 410000" ] || { echo "FAIL: pmsg reg changed" >&2; exit 1; }
	[ "$okay" -eq 1 ] || { echo "FAIL: $okay okay nodes, want exactly 1 (uart0)" >&2; exit 1; }
	echo "verify OK: exactly 1 okay node (uart0), rest disabled"
else
	echo "fdtget not found: dtc compile only, status check skipped" >&2
fi
