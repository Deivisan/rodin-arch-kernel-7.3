#!/bin/sh
# Fail-closed checker for the MT6899 pinctrl skeleton.
# Usage: check-pinctrl-mt6899.sh [repo-root]
# Exits non-zero if the driver gains hardware access, loses the
# compatible, or the measured vendor constants drift.
set -eu

root=${1:-.}
c="$root/drivers/pinctrl/mediatek/pinctrl-mt6899.c"
h="$root/drivers/pinctrl/mediatek/pinctrl-mt6899.h"
mask="$root/drivers/pinctrl/mediatek/pinctrl-mt6899-pinfunc.h"

fail() { echo "FAIL: $1" >&2; exit 1; }

[ -f "$c" ] || fail "missing $c"
[ -f "$h" ] || fail "missing $h"
[ -f "$mask" ] || fail "missing $mask"

grep -q '"mediatek,mt6899-pinctrl"' "$c" || fail "compatible missing"
grep -Eq '^#define MT6899_NPINS[[:space:]]+235$' "$h" || fail "npins drifted from vendor 235"
grep -Eq '^#define MT6899_NBASES[[:space:]]+16$' "$h" || fail "nbases drifted from vendor 16"
grep -q 'return -ENODEV' "$c" || fail "fail-closed probe refusal gone"
grep -q 'MT6899_EINT_NPINS.*152' "$h" || fail "eint npins drifted from 152"
grep -q 'MT6899_EINT_GAP_FIRST.*131' "$h" || fail "eint gap first drifted from 131"
grep -q 'MT6899_EINT_GAP_LAST.*234' "$h" || fail "eint gap last drifted from 234"

# Exactness guards: extra gpio-ranges cells, a gpio-ranges phandle
# pointing elsewhere, or a 17th reg window must not slip through.
grep -q 'of_property_count_u32_elems' "$c" || fail "gpio-ranges length guard gone"
grep -q 'of_parse_phandle' "$c" || fail "gpio-ranges phandle guard gone"
grep -q 'IORESOURCE_MEM, MT6899_NBASES' "$c" || fail "extra reg window guard gone"

# Pinmux-group validation: groups carry no compatible, so without
# these guards a bogus (pin, mux), a double claim or an unmeasured
# bias/drive property passes probe as "DT validated".
for guard in mt6899_pinctrl_check_pinmux_groups mt6899_pin_func_mask \
	    for_each_property_of_node test_and_set_bit 'mux > 7'; do
	grep -q "$guard" "$c" || fail "pinmux group guard gone: $guard"
done
grep -q 'mt6899_pin_func_mask\[MT6899_NPINS\]' "$mask" \
	|| fail "pinfunc mask array shape drifted"

# Pinmux outside a flat group (pio node itself, compatible child,
# nested subnode) escapes the group walk and must stay refused.
for guard in 'pinmux on pio node itself' \
	    'compatible child %pOF carries pinmux' \
	    'nested subnode %pOF unvalidated' of_get_next_child; do
	grep -qF "$guard" "$c" || fail "pinmux escape guard gone: $guard"
done

# No hardware access until the pin table is ported and reviewed.
for sym in ioremap ioremap_wc ioremap_uc devm_ioremap \
	    devm_ioremap_resource devm_platform_ioremap_resource \
	    platform_ioremap_resource of_iomap memremap \
	    regmap_init_mmio devm_regmap_init_mmio writel writel_relaxed writew \
	    writew_relaxed writeb writeb_relaxed readl readl_relaxed \
	    readw readw_relaxed readb readb_relaxed __raw_writel \
	    __raw_readl regmap_write regmap_update_bits gpiochip_add \
	    gpiochip_add_data devm_gpiochip_add_data irq_domain_add \
	    irq_domain_create_linear irq_domain_create_tree \
	    pinctrl_register devm_pinctrl_register gpiochip_add_pin_range; do
	if grep -q "$sym(" "$c"; then
		fail "hardware access symbol present: $sym"
	fi
done

# Every vendor base must still be listed exactly once.
for addr in 0x10005000 0x11b30000 0x11b40000 0x11b50000 0x11c30000 \
	    0x11d40000 0x11d50000 0x11d60000 0x11d70000 0x11e10000 \
	    0x11e20000 0x11e50000 0x11eb0000 0x11f20000 0x11f50000 \
	    0x11f60000; do
	# Count occurrences, not lines: a duplicate squeezed onto the
	# same line, or a longer hex literal containing this address
	# as a prefix, must not pass.
	n=$(grep -oE "$addr([^0-9a-fA-F]|$)" "$h" | wc -l)
	n=$(echo "$n" | tr -d ' ')
	[ "$n" = "1" ] || fail "base $addr listed $n times, want 1"
done

# Every vendor reg-name must still be listed exactly once, so a name
# drift in the header cannot pass while the address list stays intact.
for name in gpio iocfg_rt1 iocfg_rt2 iocfg_rt3 iocfg_rb iocfg_bl \
	    iocfg_bm1 iocfg_br iocfg_bm2 iocfg_lm1 iocfg_lm2 iocfg_lm3 \
	    iocfg_lb iocfg_tl iocfg_tm1 iocfg_tm2; do
	n=$(grep -c "\"$name\"" "$h")
	[ "$n" = "1" ] || fail "reg-name $name listed $n times, want 1"
done

echo "PASS: pinctrl-mt6899 skeleton fail-closed, vendor constants intact"
