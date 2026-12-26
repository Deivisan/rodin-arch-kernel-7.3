// SPDX-License-Identifier: GPL-2.0
/*
 * MediaTek MT6899 (rodin) EINT driver data validation.
 * NAO-FLASHABLE: pure table checks, zero hardware access.
 *
 * This deliberately does not register a platform driver, map
 * the instance windows or call mtk_eint_do_init(): upstream
 * struct mtk_eint_pin cannot express the sparse vendor id
 * space (131-234 absent), and the pinctrl-mt6899 paris port
 * does not consume EINT yet. Wiring either up before sparse
 * support lands would alias gap ids onto instance/index 0.
 * The validator pins every invariant the eventual port may
 * rely on, so a table edit that breaks one fails loudly in
 * tests instead of silently misrouting an interrupt.
 */

#include <linux/array_size.h>
#include <linux/bitops.h>
#include <linux/errno.h>
#include <linux/export.h>
#include <linux/init.h>
#include <linux/printk.h>
#include <linux/types.h>

#include "mtk-eint-mt6899.h"

const struct mt6899_eint_pin *mtk_eint_mt6899_lookup(u16 id)
{
	unsigned int i;

	if (id >= MT6899_EINT_TOTAL_PINS)
		return NULL;
	if (id >= MT6899_EINT_GAP_FIRST && id <= MT6899_EINT_GAP_LAST)
		return NULL;

	for (i = 0; i < ARRAY_SIZE(mt6899_eint_pins); i++)
		if (mt6899_eint_pins[i].id == id)
			return &mt6899_eint_pins[i];

	return NULL;
}
EXPORT_SYMBOL_GPL(mtk_eint_mt6899_lookup);

bool mtk_eint_mt6899_id_present(u16 id)
{
	if (id >= MT6899_EINT_TOTAL_PINS)
		return false;
	return !!(mt6899_eint_id_bitmap[id / 64] & (1ULL << (id % 64)));
}
EXPORT_SYMBOL_GPL(mtk_eint_mt6899_id_present);

int mtk_eint_mt6899_id_to_slot(u16 id)
{
	unsigned int word, slot = 0;

	if (!mtk_eint_mt6899_id_present(id))
		return -ENODEV;
	for (word = 0; word < id / 64; word++)
		slot += hweight64(mt6899_eint_id_bitmap[word]);
	slot += hweight64(mt6899_eint_id_bitmap[id / 64] &
			  ((1ULL << (id % 64)) - 1));
	return slot;
}
EXPORT_SYMBOL_GPL(mtk_eint_mt6899_id_to_slot);

int mtk_eint_mt6899_slot_to_id(u16 slot)
{
	if (slot >= MT6899_EINT_ENABLED_PINS)
		return -ENODEV;
	/* Table is id-sorted (validator-enforced): slot == index. */
	return mt6899_eint_pins[slot].id;
}
EXPORT_SYMBOL_GPL(mtk_eint_mt6899_slot_to_id);

const struct mt6899_eint_pin *mtk_eint_mt6899_lookup_by_slot(u16 slot)
{
	if (slot >= MT6899_EINT_ENABLED_PINS)
		return NULL;
	return &mt6899_eint_pins[slot];
}
EXPORT_SYMBOL_GPL(mtk_eint_mt6899_lookup_by_slot);

int mtk_eint_mt6899_may_unmask(u16 id)
{
	if (!mtk_eint_mt6899_id_present(id))
		return -ENODEV;
	/*
	 * NAO-FLASHABLE gate, touch GPIO9 (id 9, ~135/s storm on
	 * 6.6) included: no present pin may be unmasked until a
	 * real EINT driver, the storm root-cause and explicit
	 * OK land together. Removing this gate is that change,
	 * never a side effect of sparse-table plumbing.
	 */
	return -EPERM;
}
EXPORT_SYMBOL_GPL(mtk_eint_mt6899_may_unmask);

int mtk_eint_mt6899_validate(void)
{
	unsigned int i, j, debounce = 0;
	u16 per_instance[MT6899_EINT_INSTANCES] = { };

	if (ARRAY_SIZE(mt6899_eint_instances) != MT6899_EINT_INSTANCES)
		return -EINVAL;
	if (ARRAY_SIZE(mt6899_eint_pins) != MT6899_EINT_ENABLED_PINS)
		return -EINVAL;

	for (i = 0; i < ARRAY_SIZE(mt6899_eint_pins); i++) {
		const struct mt6899_eint_pin *pin = &mt6899_eint_pins[i];

		if (pin->id >= MT6899_EINT_TOTAL_PINS)
			return -EINVAL;
		if (pin->id >= MT6899_EINT_GAP_FIRST &&
		    pin->id <= MT6899_EINT_GAP_LAST)
			return -EINVAL;
		if (pin->instance >= MT6899_EINT_INSTANCES)
			return -EINVAL;
		if (pin->index >
		    mt6899_eint_instances[pin->instance].max_index)
			return -EINVAL;
		/* Vendor: debounce only on the first 35 ids. */
		if (pin->debounce && pin->id >= MT6899_EINT_DEBOUNCE_PINS)
			return -EINVAL;
		if (pin->debounce)
			debounce++;
		per_instance[pin->instance]++;

		for (j = i + 1; j < ARRAY_SIZE(mt6899_eint_pins); j++) {
			const struct mt6899_eint_pin *other =
				&mt6899_eint_pins[j];

			if (other->id == pin->id)
				return -EINVAL;
			if (other->instance == pin->instance &&
			    other->index == pin->index)
				return -EINVAL;
		}
	}

	if (debounce != MT6899_EINT_DEBOUNCE_PINS)
		return -EINVAL;

	for (i = 0; i < MT6899_EINT_INSTANCES; i++) {
		if (per_instance[i] != mt6899_eint_instances[i].pins)
			return -EINVAL;
		/* Indices are contiguous 0..pins-1 per instance. */
		if (mt6899_eint_instances[i].max_index + 1 !=
		    mt6899_eint_instances[i].pins)
			return -EINVAL;
	}

	/* Sparse contract: id-sorted table, bitmap and slots agree. */
	for (i = 1; i < ARRAY_SIZE(mt6899_eint_pins); i++)
		if (mt6899_eint_pins[i].id <= mt6899_eint_pins[i - 1].id)
			return -EINVAL;
	{
		unsigned int bits = 0, id;

		for (i = 0; i < MT6899_EINT_BITMAP_WORDS; i++)
			bits += hweight64(mt6899_eint_id_bitmap[i]);
		if (bits != MT6899_EINT_ENABLED_PINS)
			return -EINVAL;
		for (id = 0; id < MT6899_EINT_TOTAL_PINS; id++) {
			bool present = mtk_eint_mt6899_id_present(id);
			int slot = mtk_eint_mt6899_id_to_slot(id);

			if (present != !!mtk_eint_mt6899_lookup(id))
				return -EINVAL;
			if (!present && slot != -ENODEV)
				return -EINVAL;
			if (present &&
			    (slot < 0 ||
			     mtk_eint_mt6899_slot_to_id(slot) != (int)id ||
			     mtk_eint_mt6899_lookup_by_slot(slot)->id != id))
				return -EINVAL;
			/* Nothing unmasks in this stage, touch included. */
			if (mtk_eint_mt6899_may_unmask(id) !=
			    (present ? -EPERM : -ENODEV))
				return -EINVAL;
		}
	}

	/* Debounce steps strictly increase and end at the 0 mark. */
	for (i = 1; mt6899_eint_debounce_time[i]; i++)
		if (mt6899_eint_debounce_time[i] <=
		    mt6899_eint_debounce_time[i - 1])
			return -EINVAL;

	return 0;
}
EXPORT_SYMBOL_GPL(mtk_eint_mt6899_validate);

static int __init mt6899_eint_validate_init(void)
{
	int ret = mtk_eint_mt6899_validate();

	if (ret)
		pr_emerg("mt6899-eint: tabela invalida (%d), EINT segue disabled e sem unmask\n",
			 ret);
	return ret;
}
late_initcall(mt6899_eint_validate_init);
