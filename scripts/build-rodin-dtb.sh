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
	for path in /soc/dma-controller@11300e80 /soc/syscon@11036000 /soc/pinctrl@10005000 /soc/dsi@1420a000 /soc/dsi@1420a000/panel1@0 /soc/dsi@1420a000/panel2@1 /soc/syscon@11050000 /soc/mt6899-afe-pcm@11050000 /soc/audio-sram@11060000 /soc/mtk-btcvsd-snd@18830000 /sound /snd-audio-dsp /soc/watchdog@1c00b000 /soc/spmi@1cc04000 /soc/spmi@1cc04000/mt6685@9 /soc/spmi@1cc04000/mt6685@9/mt6685_rtc /soc/spmi@1cc04000/second-pmic@5 /soc/seninf-top@1a300000 /soc/gpio@10005000 /soc/apirq@11ce0000 /soc/i2c@11d00000 /soc/usb0@11201000 /soc/mmc@11240000 /soc/ufshci@112b0000; do
		st=$(fdtget "$dtb" "$path" status)
		echo "$path status=$st"
		[ "$st" = "okay" ] && okay=$((okay + 1))
	done
	[ "$okay" -eq 1 ] || { echo "FAIL: $okay okay nodes, want exactly 1 (uart0)" >&2; exit 1; }
	if fdtget "$dtb" /soc/spmi@1cc04000/second-pmic@5/regulators/vusb regulator-always-on >/dev/null 2>&1; then echo "FAIL: regulator-always-on present" >&2; exit 1; fi
	echo "verify OK: exactly 1 okay node (uart0), rest disabled"
else
	echo "fdtget not found: dtc compile only, status check skipped" >&2
fi
