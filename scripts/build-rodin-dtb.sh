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
# IOMMU/SMMU estrangeiro + core residual fora:
# pins off x3 espelhos, censo fechado, wiring anti-orfao.
# IOMMU/SMI fail-closed at source level too: 42-node census,
# board overrides, zero consumer phandles, MTK_IOMMU off.
python3 "$root/scripts/check-rodin-iommu-smi-disabled.py" --root "$root"

# Storage guard orfao ate aqui: existia mas nenhum build chamava, entao
# flip ufshci->okay, no storage extra ou CONFIG_SCSI_UFS_BSG=y passava
# so com a contagem de okays. Fail-closed antes de compilar + no DTB.
python3 "$root/scripts/check-rodin-storage-guard.py" \
	--dts "$dtsdir/mt6899-storage.dtsi" "$dtsdir/mt6899-rodin.dts" \
	--defconfig "$root/arch/arm64/configs/rodin_defconfig"
# APU/APU-IOMMU/power fail-closed at source level: 10 nodes disabled
# (fragment + rodin override), no iommus/apusys-power/supply/
# power-domains/firmware-name phandle, apusys/remoteproc config off.
# Was orphan: cited in mt6899-rodin.dts but no CI step ran it, so a
# forbidden phandle on a disabled node passed status coverage.
python3 "$root/scripts/check-rodin-apu-iommu-power.py" "$root"
# IOMMU estrangeiro (ARM SMMU & cia) fora: pins off
# nos 2 configs + zero compatible estrangeiro no DTS.
python3 "$root/scripts/check-rodin-iommu-estrangeiro.py" --root "$root"
# Hwmon estrangeiro residual fora: pins off x3 espelhos,
# censo fechado HWMON_*/SENSORS_*/fan, wiring anti-orfao.
python3 "$root/scripts/check-rodin-hwmon-estrangeiro.py" --root "$root"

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
"$root/scripts/check-rodin-storage-disabled.sh" "$dtb"
"$root/scripts/check-rodin-pinmux-disabled.sh" "$dtb"
"$root/scripts/check-rodin-audio-afe-disabled.sh" "$dtb"
"$root/scripts/check-rodin-apu-iommu-power-disabled.sh" "$dtb"
# Reserved-memory no DTB (orfaos noite-0650 lane05): pools
# disabled sem reg, pmsg reg/no-map sem compatible/status,
# conjunto exato de filhos, sem regiao do LK descrita.
"$root/scripts/check-rodin-reserved-memory.sh" "$dtb"
