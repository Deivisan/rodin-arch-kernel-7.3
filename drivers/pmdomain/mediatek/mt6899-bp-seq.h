/* SPDX-License-Identifier: GPL-2.0-only */
/*
 * MediaTek MT6899 (rodin) bus-protection sequence over the vendor
 * step registry in mt6899-bp-steps.h.
 *
 * NAO-FLASHABLE, HW=0: the public entry points refuse to run while
 * MT6899_SCPSYS_ENABLE_ALLOWED == 0, before touching any regmap,
 * and both controllers stay status = "disabled".  Nothing here
 * probes and no caller exists yet; this is the executor the
 * registry was missing, kept inert until lowering + HW proof.
 *
 * Semantics (no register invented here -- every offset/mask comes
 * from the registry tuple, vendor mtk-scpsys-mt6899.c bp_table,
 * sha256 pinned in scripts/mt6899-bp-vendor-manifest.json):
 * protect (power-off) writes mask to set_offs and polls sta_offs
 * until (sta & mask) == mask; unprotect (power-on) writes mask to
 * clr_offs and polls until (sta & mask) == 0, except steps with
 * ignore_clr_ack (vendor BUS_PROT_IGN, 59 of 62; only the 3 md
 * steps, EMI nemi/semi included, wait for the clear ack).  This
 * mirrors upstream drivers/pmdomain/mediatek/mtk-pm-domains.c
 * scpsys_bus_protect_set/clear (regmap_read_poll_timeout on the
 * sta mask, BUS_PROT_IGNORE_CLR_ACK skips the clear poll), with
 * the poll bound made explicit instead of a hidden constant.
 *
 * Failure handling: a protect step that times out (or whose poll
 * read fails) releases itself and every step set before it, in
 * reverse order, clear-write only with no ack wait -- a domain
 * whose power-off failed stays on for genpd and must not stay
 * bus-isolated.  A failed unprotect stops and reports; it never
 * re-protects a domain that is powering on.
 *
 * A domain with no registry steps returns -ENODATA, not success:
 * 11 vendor domains have no bp_table entry, and "no protection
 * recorded" must never be mistaken for "protected".
 */

#ifndef __PMDOMAIN_MEDIATEK_MT6899_BP_SEQ_H
#define __PMDOMAIN_MEDIATEK_MT6899_BP_SEQ_H

#include <linux/errno.h>
#include <linux/types.h>

#include "mt6899-pm-domains.h"

/* Vendor regmaps are /0x1000 windows (see mt6899-bp-steps.h). */
#define MT6899_BP_REGMAP_WINDOW		0x1000
/* Upstream SPM_MAX_BUS_PROT_DATA bound, per domain. */
#define MT6899_BP_MAX_STEPS_PER_DOMAIN	7

/*
 * Regmap access injected by the caller (the generic driver owns
 * the real regmaps; host tests inject a fake).  regmap is an
 * enum mt6899_bp_regmap index.  poll_delay is called between
 * sta polls and may be NULL for a tight bounded poll.
 */
struct mt6899_bp_ops {
	void *ctx;
	int (*write)(void *ctx, unsigned int regmap, u32 offs, u32 mask);
	int (*read)(void *ctx, unsigned int regmap, u32 offs, u32 *val);
	void (*poll_delay)(void *ctx);
};

static inline bool mt6899_bp_step_sane(const struct mt6899_bp_step *s)
{
	return s->regmap < MT6899_BP_REGMAP_COUNT && s->mask &&
		!(s->set_offs & 3) && !(s->clr_offs & 3) &&
		!(s->sta_offs & 3) &&
		s->set_offs < MT6899_BP_REGMAP_WINDOW &&
		s->clr_offs < MT6899_BP_REGMAP_WINDOW &&
		s->sta_offs < MT6899_BP_REGMAP_WINDOW;
}

/* Poll sta until (sta & mask) == want; bounded, never infinite. */
static inline int mt6899_bp_poll_ack(const struct mt6899_bp_ops *ops,
				     const struct mt6899_bp_step *s,
				     u32 want, unsigned int poll_tries)
{
	unsigned int i;

	for (i = 0; i < poll_tries; i++) {
		u32 val;
		int ret = ops->read(ops->ctx, s->regmap, s->sta_offs,
				    &val);

		if (ret)
			return ret;
		if ((val & s->mask) == want)
			return 0;
		if (ops->poll_delay && i + 1 < poll_tries)
			ops->poll_delay(ops->ctx);
	}
	return -ETIMEDOUT;
}

/*
 * Core sequence.  Callers must apply the enable gate themselves
 * (the public wrappers below do); host tests call this directly
 * against a fake regmap.  All steps of the domain are validated
 * before the first write, so a malformed registry entry can
 * never half-protect a domain.
 */
static inline int mt6899_bp_seq_run(const struct mt6899_bp_ops *ops,
				    unsigned int ctrl, unsigned int domain,
				    bool protect, unsigned int poll_tries)
{
	const struct mt6899_bp_step *steps[MT6899_BP_MAX_STEPS_PER_DOMAIN];
	unsigned int i, n = 0;

	if (!ops || !ops->write || !ops->read || !poll_tries ||
	    ctrl > MT6899_BP_CTRL_HFRP)
		return -EINVAL;

	for (i = 0; i < ARRAY_SIZE(mt6899_bp_steps); i++) {
		const struct mt6899_bp_step *s = &mt6899_bp_steps[i];

		if (s->ctrl != ctrl || s->domain != domain)
			continue;
		if (!mt6899_bp_step_sane(s))
			return -EINVAL;
		if (n == MT6899_BP_MAX_STEPS_PER_DOMAIN)
			return -EINVAL;
		steps[n++] = s;
	}
	if (!n)
		return -ENODATA;

	for (i = 0; i < n; i++) {
		const struct mt6899_bp_step *s = steps[i];
		bool write_landed;
		int ret;

		ret = ops->write(ops->ctx, s->regmap,
				 protect ? s->set_offs : s->clr_offs,
				 s->mask);
		write_landed = !ret;
		if (!ret && (protect || !s->ignore_clr_ack))
			ret = mt6899_bp_poll_ack(ops, s,
						 protect ? s->mask : 0,
						 poll_tries);
		if (!ret)
			continue;
		if (protect) {
			/*
			 * Release this step (its set write landed;
			 * only the ack is missing) and the ones
			 * before it, reverse order, no ack wait.
			 * A failed set write itself is not
			 * released: nothing was proven set.
			 */
			unsigned int j = write_landed ? i + 1 : i;

			{
				while (j-- > 0)
					ops->write(ops->ctx,
						   steps[j]->regmap,
						   steps[j]->clr_offs,
						   steps[j]->mask);
			}
		}
		return ret;
	}
	return 0;
}

/*
 * Public entry points: fail-closed while the enable gate is 0.
 * Zero regmap access happens on the refused path.
 */
static inline int mt6899_bp_protect(const struct mt6899_bp_ops *ops,
				    unsigned int ctrl, unsigned int domain,
				    unsigned int poll_tries)
{
	if (!MT6899_SCPSYS_ENABLE_ALLOWED)
		return -EACCES;
	return mt6899_bp_seq_run(ops, ctrl, domain, true, poll_tries);
}

static inline int mt6899_bp_unprotect(const struct mt6899_bp_ops *ops,
				      unsigned int ctrl, unsigned int domain,
				      unsigned int poll_tries)
{
	if (!MT6899_SCPSYS_ENABLE_ALLOWED)
		return -EACCES;
	return mt6899_bp_seq_run(ops, ctrl, domain, false, poll_tries);
}

#endif /* __PMDOMAIN_MEDIATEK_MT6899_BP_SEQ_H */
