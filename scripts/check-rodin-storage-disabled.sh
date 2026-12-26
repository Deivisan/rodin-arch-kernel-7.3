#!/bin/sh
# Fail closed: every MMC/UFS node in the compiled rodin DTB must be
# status = "disabled".  NAO-FLASHABLE -- UFS is the boot storage and
# 7.3 must not touch it until gates G0-G5 close and Deivison
# explicitly authorises hardware work.
#
# Usage: scripts/check-rodin-storage-disabled.sh <mt6899-rodin.dtb>
set -eu

dtb=${1:?usage: check-rodin-storage-disabled.sh <dtb>}
[ -f "$dtb" ] || { echo "FAIL: no such dtb: $dtb" >&2; exit 1; }
command -v fdtget >/dev/null 2>&1 || {
	echo "FAIL: fdtget not found, cannot prove storage disabled" >&2
	exit 1
}

for path in \
	/soc/syscon@112b8000 \
	/soc/syscon@112bb000 \
	/soc/mmc@11240000 \
	/soc/mmc@11242000 \
	/soc/ufsphy@112a0000 \
	/soc/ufshci@112b0000
do
	st=$(fdtget "$dtb" "$path" status) || {
		echo "FAIL: $path missing or has no status" >&2
		exit 1
	}
	echo "$path status=$st"
	[ "$st" = "disabled" ] || {
		echo "FAIL: $path is $st, want disabled" >&2
		exit 1
	}
done

echo "verify OK: all 6 storage nodes disabled (mmc1, mmc2, ufsphy, ufshci, ufscfg_ao, ufscfg_pdn)"
