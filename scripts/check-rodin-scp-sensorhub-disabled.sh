#!/bin/sh
# Fail closed: SCP and sensorhub in the compiled rodin DTB must be
# status = "disabled".  NAO-FLASHABLE -- no SCP firmware load, IPI,
# sensor enable or SCP reset is authorised by this check passing.
#
# Usage: scripts/check-rodin-scp-sensorhub-disabled.sh <mt6899-rodin.dtb>
set -eu

dtb=${1:?usage: check-rodin-scp-sensorhub-disabled.sh <dtb>}
[ -f "$dtb" ] || { echo "FAIL: no such dtb: $dtb" >&2; exit 1; }
command -v fdtget >/dev/null 2>&1 || {
	echo "FAIL: fdtget not found, cannot prove scp/sensorhub disabled" >&2
	exit 1
}

for path in /soc/scp@1c400000 /sensorhub; do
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

echo "verify OK: scp and sensorhub disabled (no firmware/IPI/sensor path)"
