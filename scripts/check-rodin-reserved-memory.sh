#!/bin/sh
# Fail-closed check of the rodin reserved-memory node in a DTB.
# NAO-FLASHABLE: offline validation only.
#
# Usage: scripts/check-rodin-reserved-memory.sh <dtb>
# Passes only if: the four vendor dynamic pools exist and are
# disabled, pmsg@6ec00000 has the vendor reg and no-map, and no
# LK-owned region (scp_share/ATF/TEE/framebuffer/videolfb) is
# described -- duplicating the LK-injected live-DT node fails.
set -eu

dtb=${1:?usage: check-rodin-reserved-memory.sh <dtb>}
[ -f "$dtb" ] || { echo "FAIL: no such DTB: $dtb" >&2; exit 1; }
command -v fdtget >/dev/null 2>&1 || { echo "FAIL: fdtget required" >&2; exit 1; }
command -v fdtdump >/dev/null 2>&1 || { echo "FAIL: fdtdump required" >&2; exit 1; }

for path in /reserved-memory/mkp-kernel-code-protection-memory \
	/reserved-memory/ccci-dpmaif-cache-memory \
	/reserved-memory/ccci-dpmaif-nocache-memory \
	/reserved-memory/ssmr-reserved-cma-memory; do
	st=$(fdtget "$dtb" "$path" status) || { echo "FAIL: missing $path" >&2; exit 1; }
	[ "$st" = "disabled" ] || { echo "FAIL: $path status=$st, want disabled" >&2; exit 1; }
	echo "OK $path disabled"
	# A reg would turn the disabled dynamic pool into a fixed
	# carve-out the early scan reserves regardless of status.
	if fdtget "$dtb" "$path" reg >/dev/null 2>&1; then
		echo "FAIL: $path has reg (fixed carve-out)" >&2; exit 1
	fi
done

reg=$(fdtget -t x "$dtb" /reserved-memory/pmsg@6ec00000 reg) \
	|| { echo "FAIL: missing pmsg reg" >&2; exit 1; }
[ "$reg" = "0 6ec00000 0 410000" ] || { echo "FAIL: pmsg reg=$reg" >&2; exit 1; }
fdtget "$dtb" /reserved-memory/pmsg@6ec00000 no-map >/dev/null \
	|| { echo "FAIL: pmsg not no-map" >&2; exit 1; }
echo "OK /reserved-memory/pmsg@6ec00000 reg=$reg no-map"

# Exact child set: an extra reservation (e.g. a duplicated LK
# SCP/ATF/TEE/framebuffer node under an innocent name) must fail,
# not just the known-bad substrings below.
children=$(fdtget -l "$dtb" /reserved-memory | sort | tr '\n' ' ')
want="ccci-dpmaif-cache-memory ccci-dpmaif-nocache-memory mkp-kernel-code-protection-memory pmsg@6ec00000 ssmr-reserved-cma-memory "
[ "$children" = "$want" ] || { echo "FAIL: children=$children" >&2; exit 1; }
echo "OK reserved-memory children exact"

# pmsg must not claim a ramoops layout: no compatible at all.
if fdtget "$dtb" /reserved-memory/pmsg@6ec00000 compatible >/dev/null 2>&1; then
	echo "FAIL: pmsg has compatible (ramoops claim unmeasured)" >&2; exit 1
fi
echo "OK pmsg has no compatible"
if fdtget "$dtb" /reserved-memory/pmsg@6ec00000 status >/dev/null 2>&1; then
	echo "FAIL: pmsg has status (bare reservation, neither flip nor disable)" >&2; exit 1
fi
echo "OK pmsg has no status"
for prop in record-size console-size pmsg-size ftrace-size ecc-info max-reason; do
	if fdtget "$dtb" /reserved-memory/pmsg@6ec00000 "$prop" >/dev/null 2>&1; then
		echo "FAIL: pmsg has $prop (ramoops layout claim)" >&2; exit 1
	fi
done
echo "OK pmsg has no ramoops properties"

# No duplicating the LK: none of its live-DT-only regions may
# appear in this static DT.
dump=$(fdtdump "$dtb")
for bad in scp_share scp-share videolfb atag atf tee framebuffer ramoops; do
	case "$dump" in
	*"$bad"*) echo "FAIL: LK-owned region described: $bad" >&2; exit 1 ;;
	esac
done
echo "OK no LK-owned reserved region described"
echo "reserved-memory check PASS: $dtb"
