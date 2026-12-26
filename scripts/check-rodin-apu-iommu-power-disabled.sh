#!/bin/sh
# Fail-closed checker: APU IOMMU + power nodes must stay disabled
# in the compiled DTB (NAO-FLASHABLE, HW=0).  Usage: $0 <dtb>
set -eu

dtb=${1:?usage: check-rodin-apu-iommu-power-disabled.sh <dtb>}
[ -f "$dtb" ] || { echo "FAIL: no such dtb: $dtb" >&2; exit 1; }
command -v fdtget >/dev/null 2>&1 || {
	echo "FAIL: fdtget not found, cannot verify (fail closed)" >&2
	exit 1
}

for path in /soc/iommu@19010000 /soc/iommu@19015000 \
	    /soc/apu-top-3@1c000000 /soc/apusys-rv@190e1000 \
	    /soc/apusys-hw-logger@19024000 \
	    /apusys-apummu /mtk-apu-mem-data /mtk-apu-mem-code \
	    /mdla /mvpu; do
	st=$(fdtget "$dtb" "$path" status) || {
		echo "FAIL: $path missing or has no status" >&2
		exit 1
	}
	echo "$path status=$st"
	[ "$st" = "disabled" ] || {
		echo "FAIL: $path status=$st, want disabled" >&2
		exit 1
	}
done

echo "PASS: 10 APU/IOMMU/power nodes disabled"
