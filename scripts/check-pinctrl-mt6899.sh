#!/bin/sh
# Fail-closed checker for the MT6899 pinctrl skeleton.
# Usage: check-pinctrl-mt6899.sh [repo-root]
# Exits non-zero if the driver gains hardware access, loses the
# compatible, or the measured vendor constants drift.
set -eu

root=${1:-.}
c="$root/drivers/pinctrl/mediatek/pinctrl-mt6899.c"
h="$root/drivers/pinctrl/mediatek/pinctrl-mt6899.h"

fail() { echo "FAIL: $1" >&2; exit 1; }

[ -f "$c" ] || fail "missing $c"
[ -f "$h" ] || fail "missing $h"

grep -q '"mediatek,mt6899-pinctrl"' "$c" || fail "compatible missing"
grep -q 'MT6899_NPINS.*235' "$h" || fail "npins drifted from vendor 235"
grep -q 'MT6899_NBASES.*16' "$h" || fail "nbases drifted from vendor 16"
grep -q 'return -ENODEV' "$c" || fail "fail-closed probe refusal gone"

# No hardware access until the pin table is ported and reviewed.
for sym in ioremap writel writew writeb readl regmap_write gpiochip_add irq_domain_add; do
	if grep -q "$sym(" "$c"; then
		fail "hardware access symbol present: $sym"
	fi
done

# Every vendor base must still be listed exactly once.
for addr in 0x10005000 0x11b30000 0x11b40000 0x11b50000 0x11c30000 \
	    0x11d40000 0x11d50000 0x11d60000 0x11d70000 0x11e10000 \
	    0x11e20000 0x11e50000 0x11eb0000 0x11f20000 0x11f50000 \
	    0x11f60000; do
	n=$(grep -c "$addr" "$h")
	[ "$n" = "1" ] || fail "base $addr listed $n times, want 1"
done

echo "PASS: pinctrl-mt6899 skeleton fail-closed, vendor constants intact"
