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
#include <linux/errno.h>
#include <linux/export.h>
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

	/* Debounce steps strictly increase and end at the 0 mark. */
	for (i = 1; mt6899_eint_debounce_time[i]; i++)
		if (mt6899_eint_debounce_time[i] <=
		    mt6899_eint_debounce_time[i - 1])
			return -EINVAL;

	return 0;
}
EXPORT_SYMBOL_GPL(mtk_eint_mt6899_validate);
