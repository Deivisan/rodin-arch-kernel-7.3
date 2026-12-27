#!/bin/sh
# Fail-closed check of the rodin reserved-memory node in a DTB.
# NAO-FLASHABLE: offline validation only.
#
# Usage: scripts/check-rodin-reserved-memory.sh <dtb>
# Passes only if: the four vendor dynamic pools exist and are
# disabled, boolean props match the vendor shape exactly
# (mkp/cache: none, nocache/pmsg: no-map only, ssmr: reusable
# only -- no-map and reusable are mutually exclusive),
# pmsg@6ec00000 has the vendor reg and no-map, and no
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

# Boolean shape per pool, mirroring the .py checker: substring
# checks there covered only nocache/ssmr/pmsg, so mkp/cache
# gaining no-map/reusable (or both) passed both checkers.
has_prop() { fdtget "$dtb" "$1" "$2" >/dev/null 2>&1; }
for path in /reserved-memory/mkp-kernel-code-protection-memory \
	/reserved-memory/ccci-dpmaif-cache-memory; do
	for prop in no-map reusable; do
		if has_prop "$path" "$prop"; then
			echo "FAIL: $path has $prop (vendor shape: no boolean)" >&2; exit 1
		fi
	done
done
has_prop /reserved-memory/ccci-dpmaif-nocache-memory no-map \
	|| { echo "FAIL: nocache pool not no-map" >&2; exit 1; }
if has_prop /reserved-memory/ccci-dpmaif-nocache-memory reusable; then
	echo "FAIL: nocache pool reusable+no-map (mutually exclusive)" >&2; exit 1
fi
has_prop /reserved-memory/ssmr-reserved-cma-memory reusable \
	|| { echo "FAIL: ssmr pool not reusable" >&2; exit 1; }
if has_prop /reserved-memory/ssmr-reserved-cma-memory no-map; then
	echo "FAIL: ssmr pool no-map+reusable (mutually exclusive)" >&2; exit 1
fi
echo "OK reserved-memory boolean shape exact"

reg=$(fdtget -t x "$dtb" /reserved-memory/pmsg@6ec00000 reg) \
	|| { echo "FAIL: missing pmsg reg" >&2; exit 1; }
[ "$reg" = "0 6ec00000 0 410000" ] || { echo "FAIL: pmsg reg=$reg" >&2; exit 1; }
fdtget "$dtb" /reserved-memory/pmsg@6ec00000 no-map >/dev/null \
	|| { echo "FAIL: pmsg not no-map" >&2; exit 1; }
if has_prop /reserved-memory/pmsg@6ec00000 reusable; then
	echo "FAIL: pmsg reusable+no-map (mutually exclusive)" >&2; exit 1
fi
echo "OK /reserved-memory/pmsg@6ec00000 reg=$reg no-map"

# Exact child set: an extra reservation (e.g. a duplicated LK
# SCP/ATF/TEE/framebuffer node under an innocent name) must fail,
# not just the known-bad substrings below.
children_raw=$(fdtget -l "$dtb" /reserved-memory) \
	|| { echo "FAIL: cannot list /reserved-memory children" >&2; exit 1; }
children=$(printf '%s\n' "$children_raw" | sort | tr '\n' ' ')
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
# Scan so nome de no + valores de compatible (igual ao checker
# .py): substring no dump inteiro reprovava a arvore real --
# "access-rcx-in-atf" (propriedade legitima) e "mediatek,platform"
# contem "atf". atf/tee so como componente inteiro do ident.
# Capture first: in POSIX sh (no pipefail) a failing fdtdump in a
# pipe is masked by awk succeeding on empty input -- fail open.
# Same pattern as check-rodin-storage-disabled.sh.
dump=$(fdtdump "$dtb") || { echo "FAIL: fdtdump failed on $dtb" >&2; exit 1; }
[ -n "$dump" ] || { echo "FAIL: empty fdtdump for $dtb" >&2; exit 1; }
idents=$(printf '%s\n' "$dump" | awk '
	/^[ \t]*[A-Za-z0-9_,@-]+[ \t]*\{/ { gsub(/[ \t{]/, ""); print }
	/^[ \t]*compatible[ \t]*=/ {
		line = $0
		while (match(line, /"[^"]*"/)) {
			print substr(line, RSTART + 1, RLENGTH - 2)
			line = substr(line, RSTART + RLENGTH)
		}
	}')
for bad in scp_share scp-share videolfb atag framebuffer ramoops \
		pstore mtdoops bootmonitor trusty optee mitee; do
	case "$idents" in
	*"$bad"*) echo "FAIL: LK-owned region described: $bad" >&2; exit 1 ;;
	esac
done
if printf '%s\n' "$idents" | tr -c 'a-zA-Z0-9\n' '\n' \
		| grep -qixE 'atf|tee'; then
	echo "FAIL: LK-owned region described: atf/tee" >&2; exit 1
fi
echo "OK no LK-owned reserved region described"
echo "reserved-memory check PASS: $dtb"
