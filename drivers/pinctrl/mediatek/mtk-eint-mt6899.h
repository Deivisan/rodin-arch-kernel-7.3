/* SPDX-License-Identifier: GPL-2.0 */
#ifndef __MTK_EINT_MT6899_H
#define __MTK_EINT_MT6899_H

/*
 * MediaTek MT6899 (rodin) EINT driver data -- Linux 7.3 bring-up.
 * NAO-FLASHABLE: data + validation only. Nothing here maps a
 * register, requests the sysirq or routes an interrupt.
 *
 * Sources, read 2026-12-26 on the local build machine:
 *  - vendor DTS node apirq@11ce0000, compatible
 *    "mediatek,mt6983-eint", 5 reg windows eint-e/s/w/n/c,
 *    GIC_SPI 910, mediatek,instance-num = <5>,
 *    mediatek,total-pin-number = <256> and the 152-entry
 *    mediatek,pins matrix (arch/arm64/boot/dts/mediatek/
 *    mt6899-gpio-eint.dtsi on swarm/73-real-gpio-eint, itself
 *    vendor-verbatim from kernel_device_modules-6.6 mt6899.dts);
 *  - vendor drivers/pinctrl/mediatek/mtk-eint.c: tuple form is
 *    <id instance index support-debounce>, register offsets are
 *    mtk_generic_eint_regs plus raw_stat = 0xa00, and the
 *    debounce table is 156..640000 us (the table upstream
 *    exports as debounce_time_mt6878, with a 0 terminator).
 *
 * Fail-closed facts a porter must not paper over:
 *  - ids are sparse: 0-130 and 235-255 enabled, 131-234 have
 *    no EINT in vendor. Upstream struct mtk_eint_pin has no
 *    enabled flag and mtk_eint_do_init() walks ap_num dense
 *    entries, so this table must NOT be fed to it as-is:
 *    gap entries would alias instance/index 0. Sparse support
 *    (or an enabled flag) has to land upstream-side first.
 *  - per-instance indices are contiguous 0..count-1
 *    (12/46/40/33/21), debounce is supported only on ids
 *    0-34; both are checked by mtk_eint_mt6899_validate().
 *  - the DTS fragment already spells the standard
 *    "reg-names" (vendor singular renamed, values/order
 *    unchanged); that rename alone enables nothing.
 *  - sparse translation (lane 04): the 152-entry table is
 *    sorted by id, so a pin's slot is its table index and
 *    also the popcount rank of its id in
 *    mt6899_eint_id_bitmap. Gap ids 131-234 have no bit, no
 *    slot and no (instance,index): id_to_slot() returns
 *    -ENODEV for them instead of aliasing slot/instance/
 *    index 0. A future irq domain is sized 152 (slots), or
 *    upstream gains an enabled flag and stays 256-wide with
 *    gap entries disabled -- never a dense 256 walk over
 *    zero-filled gap entries. See STAGING lane 04.
 *  - nothing here may unmask: may_unmask() is -EPERM for
 *    every present id (touch GPIO9 storm included) until a
 *    real driver, storm root-cause and explicit OK land.
 *  - touch GPIO9 is id 9, instance 3, index 6, debounce 1:
 *    the ~135/s IRQ storm measured on 6.6 hardware must be
 *    root-caused before this pin is ever unmasked on 7.3.
 */

#include <linux/types.h>

#define MT6899_EINT_TOTAL_PINS		256
#define MT6899_EINT_INSTANCES		5
#define MT6899_EINT_ENABLED_PINS	152
#define MT6899_EINT_GAP_FIRST		131
#define MT6899_EINT_GAP_LAST		234
#define MT6899_EINT_DEBOUNCE_PINS	35
#define MT6899_EINT_MAX_INDEX		45
#define MT6899_EINT_SYSIRQ_SPI		910
#define MT6899_EINT_TOUCH_ID		9
#define MT6899_EINT_BITMAP_WORDS	4

/* Register offsets within each instance window (vendor). */
#define MT6899_EINT_REG_STAT		0x000
#define MT6899_EINT_REG_ACK		0x040
#define MT6899_EINT_REG_MASK		0x080
#define MT6899_EINT_REG_MASK_SET	0x0c0
#define MT6899_EINT_REG_MASK_CLR	0x100
#define MT6899_EINT_REG_SENS		0x140
#define MT6899_EINT_REG_SENS_SET	0x180
#define MT6899_EINT_REG_SENS_CLR	0x1c0
#define MT6899_EINT_REG_SOFT		0x200
#define MT6899_EINT_REG_SOFT_SET	0x240
#define MT6899_EINT_REG_SOFT_CLR	0x280
#define MT6899_EINT_REG_POL		0x300
#define MT6899_EINT_REG_POL_SET		0x340
#define MT6899_EINT_REG_POL_CLR		0x380
#define MT6899_EINT_REG_DOM_EN		0x400
#define MT6899_EINT_REG_DBNC_CTRL	0x500
#define MT6899_EINT_REG_DBNC_SET	0x600
#define MT6899_EINT_REG_DBNC_CLR	0x700
/* Vendor-only; upstream mtk_eint_regs has no raw_stat yet. */
#define MT6899_EINT_REG_RAW_STAT	0xa00

struct mt6899_eint_instance {
	const char *name;
	u32 base;
	u16 pins;
	u8 max_index;
};

static const struct mt6899_eint_instance mt6899_eint_instances[] = {
	{ "eint-e", 0x11ce0000, 12, 11 },
	{ "eint-s", 0x11de0000, 46, 45 },
	{ "eint-w", 0x11ee0000, 40, 39 },
	{ "eint-n", 0x11fe0000, 33, 32 },
	{ "eint-c", 0x1c01e000, 21, 20 },
};

struct mt6899_eint_pin {
	u16 id;
	u8 instance;
	u8 index;
	bool debounce;
};

#define MT6899_EINT_PIN(_id, _inst, _idx, _deb) \
	{ .id = (_id), .instance = (_inst), .index = (_idx), \
	  .debounce = (_deb) }

/* Vendor mediatek,pins matrix, verbatim and in vendor order. */
static const struct mt6899_eint_pin mt6899_eint_pins[] = {
	MT6899_EINT_PIN(0, 3, 0, 1), MT6899_EINT_PIN(1, 3, 1, 1),
	MT6899_EINT_PIN(2, 3, 2, 1), MT6899_EINT_PIN(3, 3, 3, 1),
	MT6899_EINT_PIN(4, 1, 0, 1), MT6899_EINT_PIN(5, 1, 1, 1),
	MT6899_EINT_PIN(6, 1, 2, 1), MT6899_EINT_PIN(7, 3, 4, 1),
	MT6899_EINT_PIN(8, 3, 5, 1), MT6899_EINT_PIN(9, 3, 6, 1),
	MT6899_EINT_PIN(10, 3, 7, 1), MT6899_EINT_PIN(11, 3, 8, 1),
	MT6899_EINT_PIN(12, 3, 9, 1), MT6899_EINT_PIN(13, 3, 10, 1),
	MT6899_EINT_PIN(14, 3, 11, 1), MT6899_EINT_PIN(15, 2, 0, 1),
	MT6899_EINT_PIN(16, 2, 1, 1), MT6899_EINT_PIN(17, 2, 2, 1),
	MT6899_EINT_PIN(18, 2, 3, 1), MT6899_EINT_PIN(19, 2, 4, 1),
	MT6899_EINT_PIN(20, 2, 5, 1), MT6899_EINT_PIN(21, 2, 6, 1),
	MT6899_EINT_PIN(22, 2, 7, 1), MT6899_EINT_PIN(23, 2, 8, 1),
	MT6899_EINT_PIN(24, 2, 9, 1), MT6899_EINT_PIN(25, 2, 10, 1),
	MT6899_EINT_PIN(26, 2, 11, 1), MT6899_EINT_PIN(27, 3, 12, 1),
	MT6899_EINT_PIN(28, 3, 13, 1), MT6899_EINT_PIN(29, 3, 14, 1),
	MT6899_EINT_PIN(30, 3, 15, 1), MT6899_EINT_PIN(31, 1, 3, 1),
	MT6899_EINT_PIN(32, 1, 4, 1), MT6899_EINT_PIN(33, 1, 5, 1),
	MT6899_EINT_PIN(34, 1, 6, 1), MT6899_EINT_PIN(35, 1, 7, 0),
	MT6899_EINT_PIN(36, 3, 16, 0), MT6899_EINT_PIN(37, 3, 17, 0),
	MT6899_EINT_PIN(38, 3, 18, 0), MT6899_EINT_PIN(39, 3, 19, 0),
	MT6899_EINT_PIN(40, 3, 20, 0), MT6899_EINT_PIN(41, 3, 21, 0),
	MT6899_EINT_PIN(42, 3, 22, 0), MT6899_EINT_PIN(43, 3, 23, 0),
	MT6899_EINT_PIN(44, 2, 12, 0), MT6899_EINT_PIN(45, 2, 13, 0),
	MT6899_EINT_PIN(46, 2, 14, 0), MT6899_EINT_PIN(47, 2, 15, 0),
	MT6899_EINT_PIN(48, 2, 16, 0), MT6899_EINT_PIN(49, 2, 17, 0),
	MT6899_EINT_PIN(50, 3, 24, 0), MT6899_EINT_PIN(51, 3, 25, 0),
	MT6899_EINT_PIN(52, 3, 26, 0), MT6899_EINT_PIN(53, 3, 27, 0),
	MT6899_EINT_PIN(54, 2, 18, 0), MT6899_EINT_PIN(55, 2, 19, 0),
	MT6899_EINT_PIN(56, 2, 20, 0), MT6899_EINT_PIN(57, 2, 21, 0),
	MT6899_EINT_PIN(58, 3, 28, 0), MT6899_EINT_PIN(59, 3, 29, 0),
	MT6899_EINT_PIN(60, 3, 30, 0), MT6899_EINT_PIN(61, 3, 31, 0),
	MT6899_EINT_PIN(62, 1, 8, 0), MT6899_EINT_PIN(63, 1, 9, 0),
	MT6899_EINT_PIN(64, 1, 10, 0), MT6899_EINT_PIN(65, 1, 11, 0),
	MT6899_EINT_PIN(66, 2, 22, 0), MT6899_EINT_PIN(67, 2, 23, 0),
	MT6899_EINT_PIN(68, 2, 24, 0), MT6899_EINT_PIN(69, 2, 25, 0),
	MT6899_EINT_PIN(70, 2, 26, 0), MT6899_EINT_PIN(71, 2, 27, 0),
	MT6899_EINT_PIN(72, 2, 28, 0), MT6899_EINT_PIN(73, 2, 29, 0),
	MT6899_EINT_PIN(74, 2, 30, 0), MT6899_EINT_PIN(75, 2, 31, 0),
	MT6899_EINT_PIN(76, 2, 32, 0), MT6899_EINT_PIN(77, 2, 33, 0),
	MT6899_EINT_PIN(78, 2, 34, 0), MT6899_EINT_PIN(79, 2, 35, 0),
	MT6899_EINT_PIN(80, 2, 36, 0), MT6899_EINT_PIN(81, 2, 37, 0),
	MT6899_EINT_PIN(82, 2, 38, 0), MT6899_EINT_PIN(83, 2, 39, 0),
	MT6899_EINT_PIN(84, 3, 32, 0), MT6899_EINT_PIN(85, 1, 12, 0),
	MT6899_EINT_PIN(86, 1, 13, 0), MT6899_EINT_PIN(87, 1, 14, 0),
	MT6899_EINT_PIN(88, 1, 15, 0), MT6899_EINT_PIN(89, 1, 16, 0),
	MT6899_EINT_PIN(90, 1, 17, 0), MT6899_EINT_PIN(91, 1, 18, 0),
	MT6899_EINT_PIN(92, 1, 19, 0), MT6899_EINT_PIN(93, 1, 20, 0),
	MT6899_EINT_PIN(94, 1, 21, 0), MT6899_EINT_PIN(95, 1, 22, 0),
	MT6899_EINT_PIN(96, 1, 23, 0), MT6899_EINT_PIN(97, 1, 24, 0),
	MT6899_EINT_PIN(98, 1, 25, 0), MT6899_EINT_PIN(99, 1, 26, 0),
	MT6899_EINT_PIN(100, 1, 27, 0), MT6899_EINT_PIN(101, 1, 28, 0),
	MT6899_EINT_PIN(102, 1, 29, 0), MT6899_EINT_PIN(103, 1, 30, 0),
	MT6899_EINT_PIN(104, 1, 31, 0), MT6899_EINT_PIN(105, 1, 32, 0),
	MT6899_EINT_PIN(106, 1, 33, 0), MT6899_EINT_PIN(107, 1, 34, 0),
	MT6899_EINT_PIN(108, 1, 35, 0), MT6899_EINT_PIN(109, 1, 36, 0),
	MT6899_EINT_PIN(110, 1, 37, 0), MT6899_EINT_PIN(111, 1, 38, 0),
	MT6899_EINT_PIN(112, 1, 39, 0), MT6899_EINT_PIN(113, 1, 40, 0),
	MT6899_EINT_PIN(114, 1, 41, 0), MT6899_EINT_PIN(115, 0, 0, 0),
	MT6899_EINT_PIN(116, 0, 1, 0), MT6899_EINT_PIN(117, 0, 2, 0),
	MT6899_EINT_PIN(118, 1, 42, 0), MT6899_EINT_PIN(119, 0, 3, 0),
	MT6899_EINT_PIN(120, 0, 4, 0), MT6899_EINT_PIN(121, 0, 5, 0),
	MT6899_EINT_PIN(122, 1, 43, 0), MT6899_EINT_PIN(123, 0, 6, 0),
	MT6899_EINT_PIN(124, 0, 7, 0), MT6899_EINT_PIN(125, 0, 8, 0),
	MT6899_EINT_PIN(126, 1, 44, 0), MT6899_EINT_PIN(127, 0, 9, 0),
	MT6899_EINT_PIN(128, 0, 10, 0), MT6899_EINT_PIN(129, 0, 11, 0),
	MT6899_EINT_PIN(130, 1, 45, 0), MT6899_EINT_PIN(235, 4, 0, 0),
	MT6899_EINT_PIN(236, 4, 1, 0), MT6899_EINT_PIN(237, 4, 2, 0),
	MT6899_EINT_PIN(238, 4, 3, 0), MT6899_EINT_PIN(239, 4, 4, 0),
	MT6899_EINT_PIN(240, 4, 5, 0), MT6899_EINT_PIN(241, 4, 6, 0),
	MT6899_EINT_PIN(242, 4, 7, 0), MT6899_EINT_PIN(243, 4, 8, 0),
	MT6899_EINT_PIN(244, 4, 9, 0), MT6899_EINT_PIN(245, 4, 10, 0),
	MT6899_EINT_PIN(246, 4, 11, 0), MT6899_EINT_PIN(247, 4, 12, 0),
	MT6899_EINT_PIN(248, 4, 13, 0), MT6899_EINT_PIN(249, 4, 14, 0),
	MT6899_EINT_PIN(250, 4, 15, 0), MT6899_EINT_PIN(251, 4, 16, 0),
	MT6899_EINT_PIN(252, 4, 17, 0), MT6899_EINT_PIN(253, 4, 18, 0),
	MT6899_EINT_PIN(254, 4, 19, 0), MT6899_EINT_PIN(255, 4, 20, 0),
};

/* Vendor debounce steps in us, 0-terminated as upstream expects. */
static const unsigned int mt6899_eint_debounce_time[] = {
	156, 313, 625, 1250, 20000, 40000, 80000, 160000, 320000,
	640000, 0
};

/*
 * Presence bitmap over the 256-wide id space: ids 0-130 and
 * 235-255 set (152 bits), gap 131-234 clear. Cross-checked
 * against the pin table by mtk_eint_mt6899_validate().
 */
static const u64 mt6899_eint_id_bitmap[MT6899_EINT_BITMAP_WORDS] = {
	0xffffffffffffffffULL, 0xffffffffffffffffULL,
	0x0000000000000007ULL, 0xfffff80000000000ULL,
};

int mtk_eint_mt6899_validate(void);
const struct mt6899_eint_pin *mtk_eint_mt6899_lookup(u16 id);
bool mtk_eint_mt6899_id_present(u16 id);
/* Slot = rank of id among present ids, 0..151; -ENODEV if absent. */
int mtk_eint_mt6899_id_to_slot(u16 id);
/* Inverse of id_to_slot(); -ENODEV if slot >= 152. */
int mtk_eint_mt6899_slot_to_id(u16 slot);
const struct mt6899_eint_pin *mtk_eint_mt6899_lookup_by_slot(u16 slot);
/* Fail-closed gate: -ENODEV absent, -EPERM present (NAO-FLASHABLE). */
int mtk_eint_mt6899_may_unmask(u16 id);

#endif /* __MTK_EINT_MT6899_H */
