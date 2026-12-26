#!/bin/sh
# Fail-closed: hw_ccf/mm_hw_ccf must exist in DTB and be disabled.
set -eu
dtb=${1:?usage: check-rodin-hw-ccf-voter.sh <dtb>}
command -v fdtget >/dev/null || { echo "FAIL: no fdtget"; exit 1; }
for p in /soc/syscon@10320000 /soc/syscon@1163a000; do
	s=$(fdtget "$dtb" "$p" status) || { echo "FAIL: missing $p"; exit 1; }
	[ "$s" = disabled ] || { echo "FAIL: $p status=$s"; exit 1; }
done
echo "PASS hw_ccf voter disabled"
