/* SPDX-License-Identifier: GPL-2.0-only */
/*
 * MediaTek MT6899 (rodin) HW-voter (HWV) power vote sequence over
 * hfrpsys_hwv_domain_data_mt6899[] in mt6899-pm-domains.h.
 *
 * NAO-FLASHABLE, HW=0: the public entry points refuse to run while
 * MT6899_SCPSYS_ENABLE_ALLOWED == 0, before touching any regmap,
 * both controllers stay status = "disabled", the mm-hw-ccf regmap
 * node does not exist yet and no caller exists.  This is the
 * executor after the bus-protection registry/sequence/transaction
 * (mt6899-bp-steps.h, mt6899-bp-seq.h, mt6899-bp-txn.h): those
 * isolate a domain's bus, this one votes its MTCMOS on/off for
 * the 7 HWV domains (isp-vcore, cam-vcore, vde0/1, ven0/1,
 * dis1-shutdown) whose offsets were recorded but never executed.
 *
 * No register is invented here: every offset/shift comes from the
 * recorded table (vendor mm-hw-ccf-regmap set 0x198 / clr 0x19c /
 * done 0x141c / en 0x1410 / set_sta 0x146c / clr_sta 0x1470,
 * shift = setclr_bit; shift 2 unassigned).  The sequence mirrors
 * upstream drivers/pmdomain/mediatek/mtk-pm-domains.c
 * scpsys_hwv_power_on/off, with poll bounds explicit:
 *
 *  - both directions first poll DONE until the domain bit is set
 *    (HWV idle / able to accept a command); a timeout here means
 *    no vote was written at all;
 *  - power-on writes the bit to SET, polls SET until the bit
 *    reads back set (HWV started processing the vote), then
 *    polls enable-done: DONE and EN set, SET_STA clear;
 *  - power-off writes the bit to CLR, polls CLR until the bit
 *    reads back clear (started), calls the caller's settle hook
 *    (upstream udelay(100) for HW stabilisation), then polls
 *    disable-done: DONE set, CLR_STA clear.
 *
 * A hole in the sparse table (mm-infra, every direct-ctl ID)
 * returns -ENODATA, never success: "no HWV entry recorded" must
 * not be mistaken for "voted".  After a vote write lands, a
 * timeout is reported as-is and no opposite vote is cast: the
 * HWV state machine owns the domain from that point and a
 * blind reversal could fight another voter's request.
 * Regulator/clock handling stays with the future probe caller,
 * exactly as upstream keeps it outside the vote sequence core.
 */

#ifndef __PMDOMAIN_MEDIATEK_MT6899_HWV_SEQ_H
#define __PMDOMAIN_MEDIATEK_MT6899_HWV_SEQ_H

#include <linux/errno.h>
#include <linux/types.h>

#include "mt6899-pm-domains.h"

/*
 * Regmap access injected by the caller (the generic driver owns
 * the real mm-hw-ccf regmap; host tests inject a fake).
 * poll_delay runs between poll reads and may be NULL for a tight
 * bounded poll; settle runs once on power-off between the CLR
 * started-ack and the disable-done poll (upstream: 100 us) and
 * may be NULL only where the caller proves no delay is needed.
 */
struct mt6899_hwv_ops {
	void *ctx;
	int (*write)(void *ctx, u32 offs, u32 mask);
	int (*read)(void *ctx, u32 offs, u32 *val);
	void (*poll_delay)(void *ctx);
	void (*settle)(void *ctx);
};

static inline bool mt6899_hwv_offs_sane(u32 offs)
{
	return !(offs & 3);
}

/*
 * Resolve and validate one HWV domain before any regmap access:
 * in-table, named (not a hole), aligned distinct command/status
 * offsets, shift in range, and no other named domain sharing
 * the shift (a shared shift would vote a second domain too).
 */
static inline int mt6899_hwv_lookup(unsigned int domain,
				    const struct scpsys_hwv_domain_data **out)
{
	const struct scpsys_hwv_domain_data *d;
	unsigned int i;

	if (domain >= ARRAY_SIZE(hfrpsys_hwv_domain_data_mt6899))
		return -EINVAL;
	d = &hfrpsys_hwv_domain_data_mt6899[domain];
	if (!d->name)
		return -ENODATA;
	if (d->setclr_bit < 0 || d->setclr_bit >= 32 ||
	    !mt6899_hwv_offs_sane(d->set) ||
	    !mt6899_hwv_offs_sane(d->clr) ||
	    !mt6899_hwv_offs_sane(d->done) ||
	    !mt6899_hwv_offs_sane(d->en) ||
	    !mt6899_hwv_offs_sane(d->set_sta) ||
	    !mt6899_hwv_offs_sane(d->clr_sta) ||
	    d->set == d->clr || d->set_sta == d->clr_sta)
		return -EINVAL;
	for (i = 0; i < ARRAY_SIZE(hfrpsys_hwv_domain_data_mt6899); i++) {
		const struct scpsys_hwv_domain_data *o =
			&hfrpsys_hwv_domain_data_mt6899[i];

		if (i != domain && o->name &&
		    o->setclr_bit == d->setclr_bit)
			return -EINVAL;
	}
	*out = d;
	return 0;
}

/* Poll one register until (val & mask) == want; bounded. */
static inline int mt6899_hwv_poll_bit(const struct mt6899_hwv_ops *ops,
				      u32 offs, u32 mask, u32 want,
				      unsigned int poll_tries)
{
	unsigned int i;

	for (i = 0; i < poll_tries; i++) {
		u32 val;
		int ret = ops->read(ops->ctx, offs, &val);

		if (ret)
			return ret;
		if ((val & mask) == want)
			return 0;
		if (ops->poll_delay && i + 1 < poll_tries)
			ops->poll_delay(ops->ctx);
	}
	return -ETIMEDOUT;
}

/*
 * Poll the terminal ACK.  Enable-done (upstream
 * scpsys_hwv_domain_is_enable_done): DONE and EN set, SET_STA
 * clear.  Disable-done: DONE set, CLR_STA clear.  Every poll
 * iteration re-reads all registers of the predicate; a read
 * error aborts instead of being read as "not done yet".
 */
static inline int mt6899_hwv_poll_done(const struct mt6899_hwv_ops *ops,
				       const struct scpsys_hwv_domain_data *d,
				       bool on, unsigned int poll_tries)
{
	u32 mask = 1U << d->setclr_bit;
	unsigned int i;

	for (i = 0; i < poll_tries; i++) {
		u32 done, sta, en = 0;
		int ret;

		ret = ops->read(ops->ctx, d->done, &done);
		if (ret)
			return ret;
		if (on) {
			ret = ops->read(ops->ctx, d->en, &en);
			if (ret)
				return ret;
		}
		ret = ops->read(ops->ctx, on ? d->set_sta : d->clr_sta,
				&sta);
		if (ret)
			return ret;
		if ((done & mask) && !(sta & mask) &&
		    (!on || (en & mask)))
			return 0;
		if (ops->poll_delay && i + 1 < poll_tries)
			ops->poll_delay(ops->ctx);
	}
	return -ETIMEDOUT;
}

/*
 * Core vote sequence.  Callers must apply the enable gate
 * themselves (the public wrappers below do); host tests call
 * this directly against a fake regmap.
 */
static inline int mt6899_hwv_seq_run(const struct mt6899_hwv_ops *ops,
				     unsigned int domain, bool on,
				     unsigned int poll_tries)
{
	const struct scpsys_hwv_domain_data *d;
	u32 mask;
	int ret;

	if (!ops || !ops->write || !ops->read || !poll_tries)
		return -EINVAL;
	ret = mt6899_hwv_lookup(domain, &d);
	if (ret)
		return ret;
	mask = 1U << d->setclr_bit;

	/* HWV idle: DONE bit set means it can accept a command. */
	ret = mt6899_hwv_poll_bit(ops, d->done, mask, mask, poll_tries);
	if (ret)
		return ret;

	ret = ops->write(ops->ctx, on ? d->set : d->clr, mask);
	if (ret)
		return ret;

	/*
	 * Started-ack: on power-on SET reads back set, on
	 * power-off CLR reads back clear (upstream asymmetry).
	 * No opposite vote on timeout from here on.
	 */
	ret = mt6899_hwv_poll_bit(ops, on ? d->set : d->clr, mask,
				  on ? mask : 0, poll_tries);
	if (ret)
		return ret;

	if (!on && ops->settle)
		ops->settle(ops->ctx);

	return mt6899_hwv_poll_done(ops, d, on, poll_tries);
}

/*
 * Public entry points: fail-closed while the enable gate is 0.
 * Zero regmap access happens on the refused path.
 */
static inline int mt6899_hwv_power_on(const struct mt6899_hwv_ops *ops,
				      unsigned int domain,
				      unsigned int poll_tries)
{
	if (!MT6899_SCPSYS_ENABLE_ALLOWED)
		return -EACCES;
	return mt6899_hwv_seq_run(ops, domain, true, poll_tries);
}

static inline int mt6899_hwv_power_off(const struct mt6899_hwv_ops *ops,
				       unsigned int domain,
				       unsigned int poll_tries)
{
	if (!MT6899_SCPSYS_ENABLE_ALLOWED)
		return -EACCES;
	return mt6899_hwv_seq_run(ops, domain, false, poll_tries);
}

#endif /* __PMDOMAIN_MEDIATEK_MT6899_HWV_SEQ_H */
