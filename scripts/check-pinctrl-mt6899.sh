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
drvdir="$root/drivers/pinctrl/mediatek"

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

# Single-compatible / cell-shape / gpio-record guards: a fallback
# compatible could bind a real paris driver, drifted address/size
# cells reinterpret the child reg, and a second compatible child
# (or one with status reserved / a foreign reg) double-claims a
# window without tripping the enabled-child guard.
for guard in 'of_property_count_strings' '"#address-cells"' \
	    '"#size-cells"' '"mediatek,gpio"' \
	    'single disabled mediatek,gpio record' 'ncompat > 1'; do
	grep -qF "$guard" "$c" || fail "shape guard gone: $guard"
done

# Exact-shape guards (drivers-offline-2129 lane3): reading only
# cell 0 let "#gpio-cells = <2 999>" pass as validated, a payload
# on the controller booleans passed of_property_present(), a 17th
# reg-names string was never looked at, and a second status
# string on the gpio record hid behind the first.  Pin the
# count/emptiness conjuncts so dropping one fails here.
for guard in 'of_property_count_u32_elems(np,' \
	    'cell_props[c]) != 1' \
	    'of_property_count_strings(np, "reg-names") !=' \
	    'of_find_property(np, "gpio-controller", &len)' \
	    'of_find_property(np, "interrupt-controller",' \
	    'of_property_count_strings(child,' \
	    '"status") != 1'; do
	grep -qF "$guard" "$c" || fail "exact-shape guard gone: $guard"
done

# mediatek,gpio exactness: the string being present somewhere is
# not the guard.  Dropping the '!' refuses only the vendor record
# and accepts any foreign compatible, weakening the trailing '||'
# to '&&' lets a foreign child through whenever the rest of the
# shape matches, and parking the string in a comment or dead code
# keeps the presence grep above green with the check itself gone.
# Strip comments, then pin the single negated conjunct exactly.
command -v perl >/dev/null 2>&1 || fail "perl missing for gpio guard scan"
gpio_guard=$(perl -0777 -ne '
	s{/\*.*?\*/}{}gs; s{//[^\n]*}{}g;
	$n = () = /"mediatek,gpio"/g;
	$g = () = /!of_device_is_compatible\s*\(\s*child\s*,\s*"mediatek,gpio"\s*\)\s*\|\|/g;
	print "$n $g";
' "$c")
[ "$gpio_guard" = "1 1" ] \
	|| fail "mediatek,gpio guard not single negated conjunct: $gpio_guard"

# Probe/registration pinning (noite-1109-c3 lane01): the old checker
# only required "return -ENODEV" and the compatible *somewhere* in
# the file, so probe could return 0 (or ret==0, or a second .probe
# target) while a dead helper kept the -ENODEV string.  Pin the
# definition, every return inside it, the terminal refusal after
# pinmux validation, and the single registration wiring.
probe_body=$(awk '
	/^static int mt6899_pinctrl_probe\(struct platform_device \*pdev\)$/ { inprobe=1 }
	inprobe { print }
	inprobe && /^\}/ { exit }
' "$c")
[ -n "$probe_body" ] || fail "probe definition not pinned/found"
n=$(grep -c '^static int mt6899_pinctrl_probe(struct platform_device \*pdev)$' "$c")
[ "$n" = "1" ] || fail "probe defined $n times, want 1"
# Every return in probe is a refusal or a checked-helper result.
bad=$(printf '%s\n' "$probe_body" | grep -E '^[[:space:]]*return[[:space:]]' \
	| grep -Ev 'return -(ENODEV|EINVAL);$|return ret;$' || test $? -eq 1)
[ -z "$bad" ] || fail "probe return not fail-closed: $bad"
printf '%s\n' "$probe_body" | grep -q 'goto' \
	&& fail "probe goto escapes return pinning"
# ret may only come from the DT-validation helpers (the sparse
# bit-alias helper included: pure table validation, no hardware).
grep -q 'mt6899_sparse_bit_alias' "$c" \
	|| fail "sparse bit alias guard gone"
bad=$(printf '%s\n' "$probe_body" | grep -E '^[[:space:]]*ret[[:space:]]*=' \
	| grep -Ev 'ret = mt6899_(pinctrl_check_(base|gpio_ranges|pinmux_groups)|sparse_bit_alias)\(' || test $? -eq 1)
[ -z "$bad" ] || fail "probe ret assigned outside DT helpers: $bad"
# Terminal statement of probe is the -ENODEV refusal, after the
# pinmux-group validation (order matters: validate, then refuse).
last_return=$(printf '%s\n' "$probe_body" \
	| grep -E '^[[:space:]]*return[[:space:]]' | tail -n 1)
case "$last_return" in
	*"return -ENODEV;"*) ;;
	*) fail "probe terminal return is not -ENODEV: $last_return" ;;
esac
pinmux_line=$(printf '%s\n' "$probe_body" \
	| grep -n 'mt6899_pinctrl_check_pinmux_groups(pdev)' \
	| head -n 1 | cut -d: -f1)
refuse_line=$(printf '%s\n' "$probe_body" | grep -n 'refusing probe' \
	| head -n 1 | cut -d: -f1)
[ -n "$pinmux_line" ] && [ -n "$refuse_line" ] \
	&& [ "$pinmux_line" -lt "$refuse_line" ] \
	|| fail "probe refuses before pinmux validation"
# Single registration wiring: no second probe target, no probe_new,
# of_match/compatible/initcall exactly as the skeleton ships.
for pin in '.probe = mt6899_pinctrl_probe,' \
	    '.of_match_table = mt6899_pinctrl_of_match,' \
	    'MODULE_DEVICE_TABLE(of, mt6899_pinctrl_of_match);' \
	    '{ .compatible = "mediatek,mt6899-pinctrl" },' \
	    'platform_driver_register(&mt6899_pinctrl_driver)' \
	    'arch_initcall(mt6899_pinctrl_init);'; do
	n=$(grep -cF "$pin" "$c")
	[ "$n" = "1" ] || fail "registration pin '$pin' x$n, want 1"
done
grep -q '\.probe_new' "$c" && fail "probe_new bypasses probe pinning"

# No hardware access until the pin table is ported and reviewed.
# Scan every MT6899 pinctrl/EINT translation unit and header present
# (not just pinctrl-mt6899.c: an inline in a header or a call in
# mtk-eint-mt6899.c used to escape), with comments/strings stripped
# and word-boundary matching, so "writel (", "#define W writel" and
# function-pointer aliases are caught, not only the literal "sym(".
command -v perl >/dev/null 2>&1 || fail "perl missing for symbol scan"
scan_files=""
for f in "$drvdir"/pinctrl-mt6899*.c "$drvdir"/pinctrl-mt6899*.h \
	    "$drvdir"/mtk-eint-mt6899*.c "$drvdir"/mtk-eint-mt6899*.h; do
	[ -f "$f" ] && scan_files="$scan_files $f"
done
[ -n "$scan_files" ] || fail "no driver files to scan"
for f in $scan_files; do
	stripped=$(perl -0777 -pe \
		's{/\*.*?\*/}{}gs; s{//[^\n]*}{}g; s{"(?:\\.|[^"\\])*"}{""}gs' \
		"$f")
	# Token pasting can synthesise a banned symbol (write##l);
	# no legitimate use exists in this skeleton.
	case "$stripped" in
		*'##'*) fail "token pasting in $f can synthesise HW symbol" ;;
	esac
	for sym in ioremap ioremap_wc ioremap_uc ioremap_cache \
		    devm_ioremap devm_ioremap_wc devm_ioremap_resource \
		    devm_platform_ioremap_resource \
		    devm_platform_ioremap_resource_byname \
		    platform_ioremap_resource \
		    platform_ioremap_resource_byname of_iomap pci_iomap \
		    memremap regmap_init_mmio devm_regmap_init_mmio \
		    writel writel_relaxed writew writew_relaxed \
		    writeb writeb_relaxed writeq writeq_relaxed \
		    readl readl_relaxed readw readw_relaxed \
		    readb readb_relaxed readq readq_relaxed \
		    __raw_writel __raw_readl __raw_writeq __raw_readq \
		    ioread8 ioread16 ioread32 ioread64 \
		    iowrite8 iowrite16 iowrite32 iowrite64 \
		    regmap_read regmap_write regmap_update_bits \
		    regmap_bulk_read regmap_bulk_write \
		    regmap_set_bits regmap_clear_bits \
		    gpiochip_add gpiochip_add_data devm_gpiochip_add_data \
		    gpiochip_irqchip_add gpiochip_irqchip_add_nested \
		    irq_domain_add irq_domain_add_simple \
		    irq_domain_add_hierarchy irq_domain_create_linear \
		    irq_domain_create_tree irq_create_mapping \
		    pinctrl_register devm_pinctrl_register \
		    pinctrl_register_and_init \
		    devm_pinctrl_register_and_init \
		    gpiochip_add_pin_range mtk_eint_do_init \
		    mtk_paris_pinctrl_probe mtk_moore_pinctrl_probe \
		    __iomem __asm__; do
		if printf '%s\n' "$stripped" \
			| grep -Eq "(^|[^A-Za-z0-9_])$sym([^A-Za-z0-9_]|\$)"; then
			fail "hardware access symbol present: $sym in $f"
		fi
	done
	# Headers that would bring in the HW-access APIs at all.
	for inc in 'linux/io.h' 'asm/io.h' 'linux/gpio/driver.h' \
		    'linux/pinctrl/pinctrl.h' 'linux/regmap.h' \
		    'linux/pinctrl/pinmux.h'; do
		case "$stripped" in
			*"#include <$inc>"*)
				fail "HW-access header included: $inc in $f" ;;
		esac
	done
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
