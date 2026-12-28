/* SPDX-License-Identifier: GPL-2.0 */
/*
 * MediaTek MT6899 pinctrl -- shared SoC data for the Linux 7.3 port.
 *
 * NAO-FLASHABLE: the DTS node (mediatek,mt6899-pinctrl) ships
 * status = "disabled".  Nothing in this header authorises flipping it
 * to "okay"; that needs the vendor pin/function table ported, the EINT
 * block described, and explicit OK from Deivison.
 *
 * Every value below was read from the vendor source on the local build machine
 * (kleaf-166-v2, kernel_device_modules-6.6/.../mediatek/mt6899.dts,
 * pio node) and cross-checked against the rodin 7.3 DTS lane
 * (swarm/73-real-pinctrl).  No value is copied from another SoC.
 */
#ifndef __PINCTRL_MT6899_H
#define __PINCTRL_MT6899_H

/* Vendor gpio-ranges = <&pio 0 0 235>: 235 GPIOs, pins 0..234. */
#define MT6899_NPINS		235

/*
 * Register windows, in DT reg order.  Index 0 is the GPIO block;
 * indices 1..15 are the IOCFG windows.  Which pin belongs to which
 * IOCFG window is ported verbatim from the vendor field ranges in
 * pinctrl-mt6899-iocfg.h (mt6899_pin_iocfg_base[235], values
 * 1..15); the paris pin/function descriptor table is still not
 * ported, so probe stays fail-closed.
 */
#define MT6899_NBASES		16

struct mt6899_pinctrl_base {
	const char *name;	/* DT reg-names entry, verbatim */
	unsigned int addr;	/* DT reg base, verbatim */
};

static const struct mt6899_pinctrl_base mt6899_pinctrl_bases[MT6899_NBASES] = {
	{ "gpio",	0x10005000 },
	{ "iocfg_rt1",	0x11b30000 },
	{ "iocfg_rt2",	0x11b40000 },
	{ "iocfg_rt3",	0x11b50000 },
	{ "iocfg_rb",	0x11c30000 },
	{ "iocfg_bl",	0x11d40000 },
	{ "iocfg_bm1",	0x11d50000 },
	{ "iocfg_br",	0x11d60000 },
	{ "iocfg_bm2",	0x11d70000 },
	{ "iocfg_lm1",	0x11e10000 },
	{ "iocfg_lm2",	0x11e20000 },
	{ "iocfg_lm3",	0x11e50000 },
	{ "iocfg_lb",	0x11eb0000 },
	{ "iocfg_tl",	0x11f20000 },
	{ "iocfg_tm1",	0x11f50000 },
	{ "iocfg_tm2",	0x11f60000 },
};

/*
 * EINT facts measured by the gpio/eint lane (swarm/73-real-gpio-eint)
 * from the vendor mediatek,pins table: 152 pins carry an EINT
 * (0..130 and 235..255 in vendor numbering, which extends past the
 * 235-GPIO range), pins 131..234 have none.  The EINT block itself
 * (apirq@11ce0000, mediatek,mt6983-eint) is described disabled and
 * has no 7.3 driver, so no interrupt controller is registered here.
 */
#define MT6899_EINT_NPINS	152
#define MT6899_EINT_GAP_FIRST	131
#define MT6899_EINT_GAP_LAST	234

#endif /* __PINCTRL_MT6899_H */
