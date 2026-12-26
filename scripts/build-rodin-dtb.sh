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

# Fail closed, TOTAL status coverage: every node in the DTB is
# enumerated via dtc decompile + fdtget walk (both mandatory,
# missing either fails).  Exactly one "okay" (uart0), every other
# status node "disabled", no implicitly enabled peripheral.
# This replaces the old hardcoded path list, which was partial:
# a node flipped outside that list passed unnoticed.
command -v fdtget >/dev/null 2>&1 || {
	echo "FAIL: fdtget not found; status check is mandatory (fail-closed)" >&2
	exit 1
}
DTC="$dtc" FDTGET=fdtget python3 \
	"$root/scripts/check-rodin-status-coverage.py" "$dtb"
# Whole-tree second opinion, no dtc/fdtget dependency (raw FDT parse):
# chosen/aliases/uart0 identity, reserved-memory, every regulator
# (not just vusb below), implicit compatible nodes, census floors.
python3 "$root/scripts/check-rodin-dtb-status.py" "$dtb"

# Non-status invariants the coverage checker does not model:
# pmsg reg must stay verbatim, no regulator may be always-on.
# (Reserved-memory pools staying disabled is covered above.)
reg=$(fdtget -t x "$dtb" /reserved-memory/pmsg@6ec00000 reg)
echo "/reserved-memory/pmsg@6ec00000 reg=$reg"
[ "$reg" = "0 6ec00000 0 410000" ] || { echo "FAIL: pmsg reg changed" >&2; exit 1; }
if fdtget "$dtb" /soc/spmi@1cc04000/second-pmic@5/regulators/vusb regulator-always-on >/dev/null 2>&1; then echo "FAIL: regulator-always-on present" >&2; exit 1; fi
echo "verify OK: exactly 1 okay node (uart0), rest disabled (total coverage)"
"$root/scripts/check-rodin-pinmux-disabled.sh" "$dtb"
"$root/scripts/check-rodin-audio-afe-disabled.sh" "$dtb"
