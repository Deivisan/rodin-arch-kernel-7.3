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
# Exact-path checks below are not enough: an extra mmc@/ufshci@ node at
# another path, an overlay fragment, or status="ok" would slip past.
# Require fdtdump + the guard's whole-tree scan, fail-closed.
command -v fdtdump >/dev/null 2>&1 || {
	echo "FAIL: fdtdump not found, cannot prove no extra storage node" >&2
	exit 1
}
command -v python3 >/dev/null 2>&1 || {
	echo "FAIL: python3 not found, cannot run storage guard" >&2
	exit 1
}
guard="$(dirname "$0")/check-rodin-storage-guard.py"
[ -f "$guard" ] || { echo "FAIL: guard missing: $guard" >&2; exit 1; }
dump=$(mktemp)
trap 'rm -f "$dump"' EXIT INT TERM
fdtdump "$dtb" > "$dump" || { echo "FAIL: fdtdump failed on $dtb" >&2; exit 1; }
[ -s "$dump" ] || { echo "FAIL: empty fdtdump for $dtb" >&2; exit 1; }
python3 "$guard" --dtb-dump "$dump" || exit 1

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
