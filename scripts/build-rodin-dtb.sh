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

# Fingerprint guard first: xiaomi/goodix/spi2 disabled, no duplicate,
# no enroll/TEE wiring (fail closed before compiling anything).
python3 "$root/scripts/check_fingerprint_disabled.py" \
	"$dtsdir/mt6899-rodin.dts"
# Audio AFE fail-closed at source level too: zero dai-link/DL0/
# FS19xx/IPIC/playback and all 6 nodes disabled (SoC + board).
python3 "$root/scripts/check-rodin-audio-afe-disabled.py" --root "$root"

mkdir -p "$outdir"
pre="$outdir/mt6899-rodin.pre.dts"
dtb="$outdir/mt6899-rodin.dtb"

"$cpp" -nostdinc -undef -x assembler-with-cpp -I "$dtsdir" \
	-I "$root/include" \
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
	for path in /soc/dma-controller@11300e80 /soc/clock-controller@11036000 /soc/pinctrl@10005000 /soc/dsi@1420a000 /soc/dsi@1420a000/panel1@0 /soc/dsi@1420a000/panel2@1 /soc/syscon@11050000 /soc/mt6899-afe-pcm@11050000 /soc/audio-sram@11060000 /soc/mtk-btcvsd-snd@18830000 /sound /snd-audio-dsp /soc/watchdog@1c00b000 /soc/spmi@1cc04000 /soc/spmi@1cc04000/mt6685@9 /soc/spmi@1cc04000/mt6685@9/mt6685_rtc /soc/spmi@1cc04000/second-pmic@5 /soc/seninf-top@1a300000 /soc/gpio@10005000 /soc/apirq@11ce0000 /soc/i2c@11d00000 /soc/usb0@11201000 /soc/mmc@11240000 /soc/ufshci@112b0000 /soc/i2c@11f00000 /soc/i2c@11f00000/nxp@28 /soc/spi@11013800 /soc/spi@11013800/p61@0 /odm/xiaomi-fingerprint@0 /fingerprint /soc/spi2@11012800 /soc/spi@11011800 /soc/spi@11011800/touch@0 /soc/gpu@13000000 /soc/mddriver@d180000 /soc/ccifdriver@10209000 /soc/dpmaif@10014000 /soc/i2c@11281000 /soc/i2c@11281000/led@30 /irtx-pwm /soc/consys@18000000 /soc/wifi@18000000 /soc/bt@18800000 /soc/connfem /soc/i2c@11f01000/pmic@34 /soc/i2c@11f01000/pmic@34/charger /soc/i2c@11f01000/pmic@34/gauge /soc/i2c@11280000/fuel-gauge@55 /soc/i2c@11280000/charge-pump@6e /soc/i2c@11280000/charge-pump@6f; do
		st=$(fdtget "$dtb" "$path" status)
		echo "$path status=$st"
		[ "$st" = "okay" ] && okay=$((okay + 1))
	done
	# Fingerprint: exactly "disabled", not merely "not okay"
	# (status = "ok" would enable it without bumping the count).
	for path in /odm/xiaomi-fingerprint@0 /fingerprint \
		/soc/spi2@11012800; do
		st=$(fdtget "$dtb" "$path" status)
		echo "$path status=$st"
		[ "$st" = "disabled" ] || { echo "FAIL: $path not disabled" >&2; exit 1; }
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
	if fdtget "$dtb" /soc/spmi@1cc04000/second-pmic@5/regulators/vusb regulator-always-on >/dev/null 2>&1; then echo "FAIL: regulator-always-on present" >&2; exit 1; fi
	echo "verify OK: exactly 1 okay node (uart0), rest disabled"
	"$root/scripts/check-rodin-pinmux-disabled.sh" "$dtb"
	"$root/scripts/check-rodin-audio-afe-disabled.sh" "$dtb"
else
	echo "FAIL: fdtget not found; status check is mandatory (fail-closed)" >&2; exit 1
fi
