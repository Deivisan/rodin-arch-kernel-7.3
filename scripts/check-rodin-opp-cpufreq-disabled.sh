#!/bin/sh
# Fail-closed checker: rodin 7.3 OPP/cpufreq nodes must stay disabled
# and no CPU operating-points table may appear. NAO-FLASHABLE.
# Usage: check-rodin-opp-cpufreq-disabled.sh <dtb> [dtsi-fragment]
set -eu
dtb=${1:?usage: $0 <dtb> [dtsi-fragment]}
frag=${2:-}
command -v fdtget >/dev/null 2>&1 || { echo "FAIL: fdtget missing" >&2; exit 1; }
[ -f "$dtb" ] || { echo "FAIL: dtb not found: $dtb" >&2; exit 1; }
for node in \
	/soc/performance-controller@c0dd360 \
	/soc/cpuhvfs@c0de750 \
	/soc/mcusys-ao-cfg@c000000 \
	/soc/mcusys-pll1u-top@c030000 \
	/soc/csram-sysram@11bc00 \
	/soc/curve-adjust@c0dfd80 \
	/soc/fdvfs@c068200
do
	st=$(fdtget -t s "$dtb" "$node" status) || {
		echo "FAIL: $node missing or no status" >&2; exit 1; }
	[ "$st" = "disabled" ] || {
		echo "FAIL: $node status=$st (want disabled)" >&2; exit 1; }
done
if [ -n "$frag" ]; then
	[ -f "$frag" ] || { echo "FAIL: fragment not found: $frag" >&2; exit 1; }
	# Strip block+line comments, then forbid any real OPP property.
	if perl -0777 -pe 's:/\*.*?\*/::gs; s://[^\n]*::g' "$frag" \
		| grep -qE 'operating-points(-v2)?[[:space:]]*=|opp-hz[[:space:]]*='; then
		echo "FAIL: operating-points present (invented OPP table?)" >&2
		exit 1
	fi
fi
echo "PASS: opp/cpufreq nodes disabled, no OPP table"
