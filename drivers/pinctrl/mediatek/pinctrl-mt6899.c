// SPDX-License-Identifier: GPL-2.0
/*
 * MediaTek MT6899 pinctrl driver -- fail-closed skeleton for Linux 7.3.
 *
 * NAO-FLASHABLE.  The DTS node ships status = "disabled", so this
 * probe normally never runs.  If somebody flips the node to "okay"
 * before the paris pin descriptor table is ported, probe validates the
 * DT description against the measured vendor values and then refuses
 * with -ENODEV.  It performs no ioremap and no hardware writes: a
 * half-described pinctrl that muxes pins with invented data is worse
 * than no pinctrl at all (touch GPIO9 INT, panel reset and friends
 * hang off these pins).
 *
 * What is real here:
 *  - compatible "mediatek,mt6899-pinctrl" (vendor pio node);
 *  - 16 register windows (gpio + 15 iocfg) with vendor reg-names and
 *    base addresses, validated in order;
 *  - 235 GPIOs from vendor gpio-ranges;
 *  - pin -> IOCFG window map for all 235 pins, vendor verbatim
 *    (pinctrl-mt6899-iocfg.h), validated in probe;
 *  - EINT coverage facts (152 pins, gap 131..234) recorded in the
 *    header, with no interrupt controller registered;
 *  - exactly one compatible string (a fallback compatible could
 *    bind a real paris driver with another SoC's table and bypass
 *    this refusal), 2/2 address/size cells, and at most one
 *    compatible child: the disabled mediatek,gpio vendor record
 *    at the gpio base, nothing else claiming a window;
 *  - exact DT shape, not just first values: each #-cells
 *    property is the single cell <2> (a trailing cell would
 *    otherwise be ignored by of_property_read_u32()),
 *    gpio-/interrupt-controller are empty booleans,
 *    reg-names carries exactly the 16 vendor names, and the
 *    disabled gpio record carries exactly one status string;
 *  - every pinmux child group validated against the vendor
 *    pin/function table (pinctrl-mt6899-pinfunc.h existence mask):
 *    pin in range, mux 0..7 with no reserved bits, (pin, mux)
 *    actually offered by the vendor header, no pin claimed twice,
 *    and no bias/drive/slew property -- those vendor values are
 *    unmeasured, so describing one is refused, not applied.
 *
 * What is deliberately missing (blockers G2/G3, in order):
 *  1. paris pin descriptor table: pin names and function groups
 *     (mtk_pin_desc); the IOCFG window per pin is now ported
 *     (pinctrl-mt6899-iocfg.h) but alone enables nothing.  The
 *     vendor pin/function header itself is already in tree
 *     (include/dt-bindings/pinctrl/mt6899-pinfunc.h, 1035 defines,
 *     pins 0..234); it does not carry the IOCFG-per-pin mapping;
 *  2. register field calculations: mode/dir/di/do ranges are
 *     now ported verbatim (pinctrl-mt6899-fields.h, oracle
 *     patches/rodin/0013) and validated in probe, as are the
 *     sparse IOCFG bias fields pupd/r0/r1 (34 pins each,
 *     pinctrl-mt6899-iocfg-sparse.h) and their exact complement
 *     pu/pd (201 pins each, pinctrl-mt6899-iocfg-pull.h), so
 *     the bias families partition pins 0..234, but the
 *     remaining IOCFG fields (ies/smt/drv/rsel) are still
 *     missing -- not copied
 *     from mt6878/mt6893;
 *  3. EINT driver binding (apirq@11ce0000) before any consumer may
 *     request a pin interrupt;
 *  4. only then: switch probe to mtk_paris_pinctrl_probe(), flip the
 *     DTS node, and prove mux/gpio on hardware with Deivison's OK.
 */

#include <linux/array_size.h>
#include <linux/bitmap.h>
#include <linux/bitops.h>
#include <linux/err.h>
#include <linux/ioport.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/platform_device.h>
#include <linux/sizes.h>
#include <linux/string.h>

#include "pinctrl-mt6899.h"
#include "pinctrl-mt6899-iocfg.h"
#include "pinctrl-mt6899-pinfunc.h"
#include "pinctrl-mt6899-fields.h"
#include "pinctrl-mt6899-iocfg-sparse.h"
#include "pinctrl-mt6899-iocfg-pull.h"

/*
 * Validate one DT register window against the vendor table.  A
 * mismatch means the DTS and the driver disagree about the hardware;
 * refuse rather than guess which one is right.
 */
static int mt6899_pinctrl_check_base(struct platform_device *pdev,
				     unsigned int index)
{
	const struct mt6899_pinctrl_base *base = &mt6899_pinctrl_bases[index];
	struct resource *res;
	const char *name;

	res = platform_get_resource(pdev, IORESOURCE_MEM, index);
	if (!res) {
		dev_err(&pdev->dev, "missing reg window %u (%s)\n",
			index, base->name);
		return -EINVAL;
	}

	if (res->start != base->addr) {
		dev_err(&pdev->dev,
			"reg window %u (%s) at %pa, vendor says %#x\n",
			index, base->name, &res->start, base->addr);
		return -EINVAL;
	}

	if (resource_size(res) != SZ_4K) {
		dev_err(&pdev->dev, "reg window %u (%s) size %llu, want 4K\n",
			index, base->name,
			(unsigned long long)resource_size(res));
		return -EINVAL;
	}

	name = res->name;
	if (!name || strcmp(name, base->name)) {
		dev_err(&pdev->dev,
			"reg-names[%u] is \"%s\", vendor says \"%s\"\n",
			index, name ? name : "(null)", base->name);
		return -EINVAL;
	}

	return 0;
}

/*
 * gpio-ranges must describe exactly the vendor pin count.  A shorter
 * range would silently drop pins; a longer one would expose pins
 * that do not exist.
 */
static int mt6899_pinctrl_check_gpio_ranges(struct platform_device *pdev)
{
	struct device_node *np = pdev->dev.of_node;
	struct device_node *target;
	u32 ranges[4];
	int count;
	int ret;

	/*
	 * Exactly one range: of_property_read_u32_array() would happily
	 * read the first four cells of a longer property and ignore any
	 * extra range appended after them, silently exposing pins past
	 * the vendor count this check exists to pin down.
	 */
	count = of_property_count_u32_elems(np, "gpio-ranges");
	if (count != (int)ARRAY_SIZE(ranges)) {
		dev_err(&pdev->dev,
			"gpio-ranges has %d cells, vendor says exactly %u\n",
			count, (unsigned int)ARRAY_SIZE(ranges));
		return -EINVAL;
	}

	ret = of_property_read_u32_array(np, "gpio-ranges", ranges,
					 ARRAY_SIZE(ranges));
	if (ret) {
		dev_err(&pdev->dev, "gpio-ranges missing or malformed: %d\n",
			ret);
		return ret;
	}

	/* The range must map this controller, not some other node. */
	target = of_parse_phandle(np, "gpio-ranges", 0);
	if (target != np) {
		dev_err(&pdev->dev,
			"gpio-ranges phandle does not point at this pinctrl node\n");
		of_node_put(target);
		return -EINVAL;
	}
	of_node_put(target);

	/* ranges = <&pio pinctrl-base gpio-base npins> */
	if (ranges[1] != 0 || ranges[2] != 0 || ranges[3] != MT6899_NPINS) {
		dev_err(&pdev->dev,
			"gpio-ranges <%u %u %u>, vendor says <0 0 %u>\n",
			ranges[1], ranges[2], ranges[3], MT6899_NPINS);
		return -EINVAL;
	}

	return 0;
}

/*
 * Validate every pinmux child group against the vendor pin/function
 * table.  Groups carry no compatible, so the double-claim guard in
 * probe never looked at them: a group naming pin 999, mux 8, a
 * (pin, mux) pair the vendor header does not offer, a pin already
 * claimed by another group, or an unmeasured bias/drive property
 * would have passed as "DT validated".  Refuse all of those here.
 * Pinmux described anywhere else -- on the pio node itself, on a
 * compatible child (the disabled gpio record included), or in a
 * subnode nested inside a group -- escapes that walk entirely,
 * so refuse those shapes too instead of validating around them.
 * The same escape applied to every other unmeasured property:
 * bias/drive/interrupt properties on the pio node or on a
 * compatible child, and any subnode nested under a compatible
 * child, were never walked either.  Whitelist the exact vendor
 * property shape of both nodes and refuse nested children of a
 * compatible child, so no electrical or interrupt description
 * can hide outside a flat pinmux group.
 * This still muxes nothing; probe returns -ENODEV afterwards.
 */
static bool mt6899_pinctrl_prop_allowed(const char *name,
					const char * const *allowed,
					unsigned int nallowed)
{
	unsigned int i;

	for (i = 0; i < nallowed; i++)
		if (!strcmp(name, allowed[i]))
			return true;
	return false;
}

static int mt6899_pinctrl_check_pinmux_groups(struct platform_device *pdev)
{
	static const char * const pio_props[] = {
		"compatible", "reg", "reg-names", "#address-cells",
		"#size-cells", "gpio-controller", "#gpio-cells",
		"gpio-ranges", "interrupt-controller",
		"#interrupt-cells", "status", "phandle",
		"linux,phandle", "name",
	};
	static const char * const child_props[] = {
		"compatible", "reg", "status", "phandle",
		"linux,phandle", "name",
	};
	DECLARE_BITMAP(claimed, MT6899_NPINS);
	struct device_node *child;
	struct property *prop;
	unsigned int ncompat = 0;

	bitmap_zero(claimed, MT6899_NPINS);

	/* A pinmux property on the pio node itself is not a group. */
	if (of_property_present(pdev->dev.of_node, "pinmux")) {
		dev_err(&pdev->dev,
			"pinmux on pio node itself, refusing\n");
		return -EINVAL;
	}

	/*
	 * Whitelist the pio node itself: bias-*, drive-strength,
	 * interrupts/interrupt-parent (an EINT route with no EINT
	 * driver), clocks or any other property outside the vendor
	 * shape describes something no lane has measured.
	 */
	for_each_property_of_node(pdev->dev.of_node, prop) {
		if (mt6899_pinctrl_prop_allowed(prop->name, pio_props,
						ARRAY_SIZE(pio_props)))
			continue;
		dev_err(&pdev->dev,
			"pio node: unmeasured property \"%s\", refusing\n",
			prop->name);
		return -EINVAL;
	}

	for_each_child_of_node(pdev->dev.of_node, child) {
		struct device_node *sub;
		int count, i;

		/*
		 * Compatible children are not pinmux groups; the
		 * enabled-child double-claim guard in probe owns them.
		 * One carrying pinmux is a group in disguise: the
		 * disabled gpio record must not smuggle an invalid or
		 * double-claimed (pin, mux) past this walk.  Neither
		 * may it carry bias/drive/interrupt properties, nor
		 * hide a pinmux group in a nested subnode: whitelist
		 * its exact vendor shape and refuse any subnode.
		 */
		if (of_property_present(child, "compatible")) {
			const char *status;
			u32 reg[4];

			/*
			 * Exactly the one vendor record may sit here:
			 * a second compatible child, a fallback
			 * compatible on it, a status other than the
			 * vendor "disabled" ("reserved" is not
			 * available, so the enabled-child guard in
			 * probe never saw it), or a reg window other
			 * than the gpio base is a second claim on a
			 * window this driver already owns.
			 */
			if (++ncompat > 1 ||
			    of_property_count_strings(child,
						      "compatible") != 1 ||
			    !of_device_is_compatible(child,
						     "mediatek,gpio") ||
			    of_property_count_strings(child,
						      "status") != 1 ||
			    of_property_read_string(child, "status",
						    &status) ||
			    strcmp(status, "disabled") ||
			    of_property_count_u32_elems(child,
							"reg") != 4 ||
			    of_property_read_u32_array(child, "reg", reg,
						       ARRAY_SIZE(reg)) ||
			    reg[0] || reg[1] != mt6899_pinctrl_bases[0].addr ||
			    reg[2] || reg[3] != SZ_4K) {
				dev_err(&pdev->dev,
					"compatible child %pOF is not the single disabled mediatek,gpio record, refusing\n",
					child);
				of_node_put(child);
				return -EINVAL;
			}
			if (of_property_present(child, "pinmux")) {
				dev_err(&pdev->dev,
					"compatible child %pOF carries pinmux, refusing\n",
					child);
				of_node_put(child);
				return -EINVAL;
			}
			sub = of_get_next_child(child, NULL);
			if (sub) {
				dev_err(&pdev->dev,
					"pinmux group %pOF: nested subnode %pOF unvalidated, refusing\n",
					child, sub);
				of_node_put(sub);
				of_node_put(child);
				return -EINVAL;
			}
			for_each_property_of_node(child, prop) {
				if (mt6899_pinctrl_prop_allowed(prop->name,
								child_props,
								ARRAY_SIZE(child_props)))
					continue;
				dev_err(&pdev->dev,
					"compatible child %pOF: unmeasured property \"%s\", refusing\n",
					child, prop->name);
				of_node_put(child);
				return -EINVAL;
			}
			continue;
		}

		/*
		 * A subnode nested in a group is not walked here: its
		 * pinmux/bias properties would pass unvalidated (pin
		 * 999, mux 8, a second claim).  Groups are flat in the
		 * vendor description; refuse the nested shape until
		 * the paris port defines what it means.
		 */
		{
			sub = of_get_next_child(child, NULL);

			if (sub) {
				dev_err(&pdev->dev,
					"pinmux group %pOF: nested subnode %pOF unvalidated, refusing\n",
					child, sub);
				of_node_put(sub);
				of_node_put(child);
				return -EINVAL;
			}
		}

		/*
		 * Whitelist, not blacklist: pinmux plus the phandle
		 * plumbing dtc adds for a referenced label.  Anything
		 * else (bias-*, drive-strength, slew-rate,
		 * input-enable, output-*, mediatek,*) describes an
		 * electrical setting no lane has measured on rodin.
		 */
		for_each_property_of_node(child, prop) {
			if (!strcmp(prop->name, "pinmux") ||
			    !strcmp(prop->name, "phandle") ||
			    !strcmp(prop->name, "linux,phandle") ||
			    !strcmp(prop->name, "name"))
				continue;
			dev_err(&pdev->dev,
				"pinmux group %pOF: unmeasured property \"%s\", refusing\n",
				child, prop->name);
			of_node_put(child);
			return -EINVAL;
		}

		count = of_property_count_u32_elems(child, "pinmux");
		if (count <= 0) {
			dev_err(&pdev->dev,
				"pinmux group %pOF: pinmux missing/empty/malformed (%d)\n",
				child, count);
			of_node_put(child);
			return -EINVAL;
		}

		for (i = 0; i < count; i++) {
			u32 val, pin, mux;
			int ret;

			ret = of_property_read_u32_index(child, "pinmux",
							 i, &val);
			if (ret) {
				dev_err(&pdev->dev,
					"pinmux group %pOF: cell %d unreadable: %d\n",
					child, i, ret);
				of_node_put(child);
				return ret;
			}

			/*
			 * Encoding is MTK_PIN_NO(pin) | mux =
			 * (pin << 8) | mux with mux in 0..7; bits
			 * 3..7 are reserved and must be zero, or
			 * MTK_GET_PIN_FUNC()'s 0xf mask would alias
			 * e.g. mux 8 onto a real function.
			 */
			pin = val >> 8;
			mux = val & 0xff;
			if (mux > 7 || pin >= MT6899_NPINS) {
				dev_err(&pdev->dev,
					"pinmux group %pOF: cell %#x pin %u mux %u out of range\n",
					child, val, pin, mux);
				of_node_put(child);
				return -EINVAL;
			}
			if (!(mt6899_pin_func_mask[pin] & BIT(mux))) {
				dev_err(&pdev->dev,
					"pinmux group %pOF: GPIO%u mux %u not in vendor pinfunc table\n",
					child, pin, mux);
				of_node_put(child);
				return -EINVAL;
			}
			if (test_and_set_bit(pin, claimed)) {
				dev_err(&pdev->dev,
					"pinmux group %pOF: GPIO%u claimed twice\n",
					child, pin);
				of_node_put(child);
				return -EINVAL;
			}
		}
	}
	return 0;
}

/*
 * One bias entry must own a distinct physical bit
 * (i_base, s_addr, s_bit) among every entry validated before it
 * across pupd/r0/r1/pu/pd; aliasing one register bit would
 * silently merge two bias fields once a consumer lands.
 */
static int mt6899_sparse_bit_alias(struct platform_device *pdev,
				   const struct mt6899_pin_field_range *const *tables,
				   const char *const *names,
				   const unsigned int *counts,
				   unsigned int f, unsigned int r,
				   const struct mt6899_pin_field_range *rg)
{
	unsigned int f2, r2;

	for (f2 = 0; f2 <= f; f2++) {
		unsigned int rmax = f2 == f ? r : counts[f2];

		for (r2 = 0; r2 < rmax; r2++) {
			const struct mt6899_pin_field_range *prev =
				&tables[f2][r2];

			if (prev->i_base == rg->i_base &&
			    prev->s_addr == rg->s_addr &&
			    prev->s_bit == rg->s_bit) {
				dev_err(&pdev->dev,
					"%s range %u pin %u aliases %s range %u pin %u bit\n",
					names[f], r, rg->s_pin,
					names[f2], r2, prev->s_pin);
				return -EINVAL;
			}
		}
	}
	return 0;
}

static int mt6899_pinctrl_probe(struct platform_device *pdev)
{
	unsigned int i;
	int ret;

	if (!pdev->dev.of_node)
		return -ENODEV;

	for (i = 0; i < MT6899_NBASES; i++) {
		ret = mt6899_pinctrl_check_base(pdev, i);
		if (ret)
			return ret;
	}

	/*
	 * Exactly the vendor windows: a 17th reg entry would otherwise
	 * be silently ignored, and the DT would no longer be the
	 * description this probe claims to have validated.
	 */
	if (platform_get_resource(pdev, IORESOURCE_MEM, MT6899_NBASES)) {
		dev_err(&pdev->dev,
			"extra reg window past vendor %u, refusing\n",
			MT6899_NBASES);
		return -EINVAL;
	}

	ret = mt6899_pinctrl_check_gpio_ranges(pdev);
	if (ret)
		return ret;

	/*
	 * The node advertises itself as gpio + interrupt controller
	 * with 2-cell specifiers (vendor/upstream paris shape).  If
	 * the DTS drifts from that, the description this probe claims
	 * to have validated is no longer the vendor one: refuse.
	 * Exact shape, not just first values: of_property_read_u32()
	 * reads only cell 0, so "#gpio-cells = <2 999>" used to pass
	 * as validated, a gpio-controller carrying a payload passed
	 * of_property_present(), and a 17th reg-names string was
	 * never looked at.  Each #-cells property must be exactly
	 * the single cell <2>, both controller booleans must be
	 * empty, and reg-names must carry exactly the vendor names.
	 */
	{
		static const char * const cell_props[] = {
			"#address-cells", "#size-cells",
			"#gpio-cells", "#interrupt-cells",
		};
		struct device_node *np = pdev->dev.of_node;
		unsigned int c;
		int len;
		u32 cells;

		if (of_property_count_strings(np, "compatible") != 1 ||
		    !of_device_is_compatible(np,
					     "mediatek,mt6899-pinctrl") ||
		    of_property_count_strings(np, "reg-names") !=
			    MT6899_NBASES ||
		    !of_find_property(np, "gpio-controller", &len) ||
		    len ||
		    !of_find_property(np, "interrupt-controller",
				      &len) ||
		    len) {
			dev_err(&pdev->dev,
				"compatible/reg-names/controller booleans drifted from vendor shape\n");
			return -EINVAL;
		}
		for (c = 0; c < ARRAY_SIZE(cell_props); c++) {
			if (of_property_count_u32_elems(np,
							cell_props[c]) != 1 ||
			    of_property_read_u32(np, cell_props[c],
						 &cells) ||
			    cells != 2) {
				dev_err(&pdev->dev,
					"%s is not the single vendor cell <2>, refusing\n",
					cell_props[c]);
				return -EINVAL;
			}
		}
	}

	/*
	 * Triple-claim guard for 0x10005000: the vendor gpio record
	 * (mediatek,gpio, nested under this node) and the connsys
	 * window describe the same base as reg[0] "gpio".  This
	 * driver does not parse mediatek,eint and must never run
	 * beside an enabled compatible child (pinmux groups carry
	 * no compatible); either drift is a double-claim, refuse
	 * before the terminal -ENODEV below.
	 */
	if (of_property_present(pdev->dev.of_node, "mediatek,eint")) {
		dev_err(&pdev->dev,
			"mediatek,eint present but EINT not ported, refusing\n");
		return -EINVAL;
	}
	{
		struct device_node *child;

		for_each_child_of_node(pdev->dev.of_node, child) {
			if (of_property_present(child, "compatible") &&
			    of_device_is_available(child)) {
				dev_err(&pdev->dev,
					"enabled compatible child %pOF double-claims 0x10005000, refusing\n",
					child);
				of_node_put(child);
				return -EINVAL;
			}
		}
	}

	/*
	 * The IOCFG map must cover every pin exactly once with a
	 * real IOCFG window: 0 is the gpio block (mode/dir/di/do
	 * live there, IOCFG fields never do in vendor) and >=
	 * MT6899_NBASES is past the last window.  Counts must also
	 * match the vendor per-window totals recorded in the
	 * header, so a transposed entry cannot pass silently.
	 */
	{
		unsigned int counts[MT6899_NBASES] = { };

		for (i = 0; i < MT6899_NPINS; i++) {
			unsigned int base = mt6899_pin_iocfg_base[i];

			if (base < 1 || base >= MT6899_NBASES) {
				dev_err(&pdev->dev,
					"pin %u IOCFG window %u invalid\n",
					i, base);
				return -EINVAL;
			}
			counts[base]++;
		}
		for (i = 0; i < MT6899_NBASES; i++) {
			if (counts[i] != mt6899_iocfg_pin_count[i]) {
				dev_err(&pdev->dev,
					"IOCFG window %u has %u pins, vendor %u\n",
					i, counts[i],
					mt6899_iocfg_pin_count[i]);
				return -EINVAL;
			}
		}
	}

	/*
	 * GPIO-window field ranges (mode/dir/di/do) must tile
	 * pins 0..234 exactly, in window 0, with the vendor
	 * field widths (mode 4, dir/di/do 1) and a register
	 * offset inside the 4K gpio window (stride 0x10, as in
	 * the sparse/pull tables below).  A gap, overlap or
	 * transposed range would mux/configure the wrong pin
	 * once the paris table lands; refuse here, still -ENODEV
	 * below, no register is touched.
	 */
	{
		static const struct {
			const struct mt6899_pin_field_range *ranges;
			unsigned int nranges;
			unsigned char x_bits;
			const char *name;
		} fields[] = {
			{ mt6899_pin_mode_range,
			  ARRAY_SIZE(mt6899_pin_mode_range), 4, "mode" },
			{ mt6899_pin_dir_range,
			  ARRAY_SIZE(mt6899_pin_dir_range), 1, "dir" },
			{ mt6899_pin_di_range,
			  ARRAY_SIZE(mt6899_pin_di_range), 1, "di" },
			{ mt6899_pin_do_range,
			  ARRAY_SIZE(mt6899_pin_do_range), 1, "do" },
		};
		unsigned int f, r, next;

		for (f = 0; f < ARRAY_SIZE(fields); f++) {
			next = 0;
			for (r = 0; r < fields[f].nranges; r++) {
				const struct mt6899_pin_field_range *rg =
					&fields[f].ranges[r];

				if (rg->s_pin != next ||
				    rg->e_pin < rg->s_pin ||
				    rg->e_pin >= MT6899_NPINS ||
				    rg->i_base != 0 ||
				    rg->x_bits != fields[f].x_bits ||
				    rg->x_addrs != 0x10 ||
				    rg->s_addr >= 0x1000 ||
				    (rg->s_addr & 0x3) ||
				    rg->s_bit + rg->x_bits > 32) {
					dev_err(&pdev->dev,
						"%s range %u pins %u..%u base %u bits %u invalid\n",
						fields[f].name, r, rg->s_pin,
						rg->e_pin, rg->i_base,
						rg->x_bits);
					return -EINVAL;
				}
				next = rg->e_pin + 1;
			}
			if (next != MT6899_NPINS) {
				dev_err(&pdev->dev,
					"%s ranges cover %u pins, vendor %u\n",
					fields[f].name, next, MT6899_NPINS);
				return -EINVAL;
			}
		}
	}

	/*
	 * Sparse IOCFG bias fields (pupd/r0/r1) must each cover
	 * exactly the same 34 single pins, strictly increasing,
	 * in the pin's own IOCFG window (never window 0), width
	 * 1.  These pins are the exact complement of vendor
	 * pu/pd, so a densified table -- an invented entry for a
	 * pu/pd pin, or a dropped sparse pin -- refuses here,
	 * still -ENODEV below, no register is touched.  Each of
	 * the 102 entries must also own a distinct physical bit
	 * (i_base, s_addr, s_bit) inside its 0x1000 IOCFG window:
	 * pupd/r0/r1 aliasing one register bit would silently
	 * merge two bias fields once a consumer lands.
	 */
	{
		static const struct {
			const struct mt6899_pin_field_range *ranges;
			unsigned int nranges;
			const char *name;
		} sparse[] = {
			{ mt6899_pin_pupd_range,
			  ARRAY_SIZE(mt6899_pin_pupd_range), "pupd" },
			{ mt6899_pin_r0_range,
			  ARRAY_SIZE(mt6899_pin_r0_range), "r0" },
			{ mt6899_pin_r1_range,
			  ARRAY_SIZE(mt6899_pin_r1_range), "r1" },
		};
		const struct mt6899_pin_field_range *const tables[] = {
			mt6899_pin_pupd_range, mt6899_pin_r0_range,
			mt6899_pin_r1_range,
		};
		const char *const names[] = { "pupd", "r0", "r1" };
		static const unsigned int counts[] = {
			MT6899_SPARSE_BIAS_NPINS, MT6899_SPARSE_BIAS_NPINS,
			MT6899_SPARSE_BIAS_NPINS,
		};
		unsigned int f, r;

		for (f = 0; f < ARRAY_SIZE(sparse); f++) {
			if (sparse[f].nranges != MT6899_SPARSE_BIAS_NPINS) {
				dev_err(&pdev->dev,
					"%s has %u ranges, vendor %u\n",
					sparse[f].name, sparse[f].nranges,
					MT6899_SPARSE_BIAS_NPINS);
				return -EINVAL;
			}
			for (r = 0; r < sparse[f].nranges; r++) {
				const struct mt6899_pin_field_range *rg =
					&sparse[f].ranges[r];

				if (rg->s_pin != rg->e_pin ||
				    rg->e_pin >= MT6899_NPINS ||
				    rg->s_pin !=
					mt6899_pin_pupd_range[r].s_pin ||
				    (r && rg->s_pin <=
					sparse[f].ranges[r - 1].s_pin) ||
				    rg->i_base !=
					mt6899_pin_iocfg_base[rg->s_pin] ||
				    rg->x_bits != 1 ||
				    rg->x_addrs != 0x10 ||
				    rg->s_addr >= 0x1000 ||
				    (rg->s_addr & 0x3) ||
				    rg->s_bit + rg->x_bits > 32) {
					dev_err(&pdev->dev,
						"%s range %u pin %u..%u base %u bits %u invalid\n",
						sparse[f].name, r, rg->s_pin,
						rg->e_pin, rg->i_base,
						rg->x_bits);
					return -EINVAL;
				}
				ret = mt6899_sparse_bit_alias(pdev, tables,
							      names, counts, f, r, rg);
				if (ret)
					return ret;
			}
		}
	}

	/*
	 * IOCFG pull fields (pu/pd) must each cover exactly the
	 * same 201 single pins, strictly increasing, in the pin's
	 * own IOCFG window (never window 0), width 1.  Together
	 * with the sparse pupd/r0/r1 set validated above they
	 * partition pins 0..234: a pu/pd entry for a sparse pin,
	 * a dropped pull pin, or a pin in neither family refuses
	 * here, still -ENODEV below, no register is touched.
	 * Each pu/pd entry must also own a distinct physical bit
	 * (i_base, s_addr, s_bit) against every pupd/r0/r1/pu/pd
	 * entry before it, so the five bias families can never
	 * silently merge two fields into one register bit.
	 */
	{
		static const struct {
			const struct mt6899_pin_field_range *ranges;
			unsigned int nranges;
			const char *name;
		} pull[] = {
			{ mt6899_pin_pu_range,
			  ARRAY_SIZE(mt6899_pin_pu_range), "pu" },
			{ mt6899_pin_pd_range,
			  ARRAY_SIZE(mt6899_pin_pd_range), "pd" },
		};
		const struct mt6899_pin_field_range *const tables[] = {
			mt6899_pin_pupd_range, mt6899_pin_r0_range,
			mt6899_pin_r1_range, mt6899_pin_pu_range,
			mt6899_pin_pd_range,
		};
		const char *const names[] = {
			"pupd", "r0", "r1", "pu", "pd",
		};
		static const unsigned int counts[] = {
			MT6899_SPARSE_BIAS_NPINS, MT6899_SPARSE_BIAS_NPINS,
			MT6899_SPARSE_BIAS_NPINS, MT6899_PULL_NPINS,
			MT6899_PULL_NPINS,
		};
		unsigned char seen[MT6899_NPINS] = { };
		unsigned int f, r;

		for (r = 0; r < ARRAY_SIZE(mt6899_pin_pupd_range); r++)
			seen[mt6899_pin_pupd_range[r].s_pin] = 1;
		for (f = 0; f < ARRAY_SIZE(pull); f++) {
			if (pull[f].nranges != MT6899_PULL_NPINS) {
				dev_err(&pdev->dev,
					"%s has %u ranges, vendor %u\n",
					pull[f].name, pull[f].nranges,
					MT6899_PULL_NPINS);
				return -EINVAL;
			}
			for (r = 0; r < pull[f].nranges; r++) {
				const struct mt6899_pin_field_range *rg =
					&pull[f].ranges[r];

				if (rg->s_pin != rg->e_pin ||
				    rg->e_pin >= MT6899_NPINS ||
				    rg->s_pin !=
					mt6899_pin_pu_range[r].s_pin ||
				    (r && rg->s_pin <=
					pull[f].ranges[r - 1].s_pin) ||
				    rg->i_base !=
					mt6899_pin_iocfg_base[rg->s_pin] ||
				    rg->x_bits != 1 ||
				    rg->x_addrs != 0x10 ||
				    rg->s_addr >= 0x1000 ||
				    (rg->s_addr & 0x3) ||
				    rg->s_bit + rg->x_bits > 32) {
					dev_err(&pdev->dev,
						"%s range %u pin %u..%u base %u bits %u invalid\n",
						pull[f].name, r, rg->s_pin,
						rg->e_pin, rg->i_base,
						rg->x_bits);
					return -EINVAL;
				}
				if (!f && seen[rg->s_pin]) {
					dev_err(&pdev->dev,
						"pu pin %u also in sparse pupd set, bias partition broken\n",
						rg->s_pin);
					return -EINVAL;
				}
				if (!f)
					seen[rg->s_pin] = 1;
				ret = mt6899_sparse_bit_alias(pdev, tables,
							      names, counts,
							      f + 3, r, rg);
				if (ret)
					return ret;
			}
		}
		for (i = 0; i < MT6899_NPINS; i++) {
			if (!seen[i]) {
				dev_err(&pdev->dev,
					"pin %u in neither pu/pd nor pupd bias family\n",
					i);
				return -EINVAL;
			}
		}
	}

	ret = mt6899_pinctrl_check_pinmux_groups(pdev);
	if (ret)
		return ret;

	/*
	 * DT matches the vendor description, but the paris pin
	 * descriptor table and the EINT binding are not ported yet.
	 * Fail closed: no ioremap, no pinmux, no gpiochip, no
	 * irqchip.  -ENODEV is terminal for this device (no deferred
	 * retry); consumers referencing the enabled node defer on the
	 * missing pinctrl registration, which is the correct behaviour
	 * until the table lands.  Registering 235 invented pins is not.
	 */
	dev_err(&pdev->dev,
		"DT validated (%u windows, %u pins) but pin table/EINT not ported; refusing probe\n",
		MT6899_NBASES, MT6899_NPINS);
	return -ENODEV;
}

static const struct of_device_id mt6899_pinctrl_of_match[] = {
	{ .compatible = "mediatek,mt6899-pinctrl" },
	{ }
};
MODULE_DEVICE_TABLE(of, mt6899_pinctrl_of_match);

static struct platform_driver mt6899_pinctrl_driver = {
	.probe = mt6899_pinctrl_probe,
	.driver = {
		.name = "pinctrl-mt6899",
		.of_match_table = mt6899_pinctrl_of_match,
	},
};

/*
 * arch_initcall like the other MediaTek pinctrl drivers: pin control
 * must be available before most device drivers probe.  Registration
 * alone touches no hardware; the disabled DTS node keeps probe from
 * running at all.
 */
static int __init mt6899_pinctrl_init(void)
{
	return platform_driver_register(&mt6899_pinctrl_driver);
}
arch_initcall(mt6899_pinctrl_init);

/*
 * Kconfig is tristate for COMPILE_TEST, but rodin requires =y
 * (rodin_defconfig / rodin-73-pinctrl.config): arch_initcall
 * ordering only holds built-in.  module_exit keeps the =m
 * compile-test build unloadable; it is not the rodin config.
 */
static void __exit mt6899_pinctrl_exit(void)
{
	platform_driver_unregister(&mt6899_pinctrl_driver);
}
module_exit(mt6899_pinctrl_exit);

MODULE_AUTHOR("Deivinho (Muse) <deivinho@muse.ai>");
MODULE_DESCRIPTION("MediaTek MT6899 pinctrl driver (fail-closed skeleton)");
MODULE_LICENSE("GPL");
