/* SPDX-License-Identifier: GPL-2.0-only */
/*
 * MediaTek MT6899 (rodin) multi-domain bus-protection transaction
 * over the per-domain executor in mt6899-bp-seq.h.
 *
 * NAO-FLASHABLE, HW=0: the public entry points refuse to run while
 * MT6899_SCPSYS_ENABLE_ALLOWED == 0, before touching any regmap,
 * both controllers stay status = "disabled", nothing probes and
 * no caller exists yet.  No register is named here: every offset
 * and mask still comes from the vendor step registry tuples in
 * mt6899-bp-steps.h (mtk-scpsys-mt6899.c bp_table, sha256 pinned
 * in scripts/mt6899-bp-vendor-manifest.json).
 *
 * Why a transaction layer: subdomain chains (vendor
 * scp_subdomain_*, see mt6899-pm-domains.h) power several domains
 * as one operation, and the per-domain executor alone would leave
 * the earlier domains bus-isolated when a later domain fails to
 * protect -- the exact half-protected state its own rollback
 * exists to avoid inside one domain.  The caller supplies the
 * order (hierarchy order is a probe-path decision, not invented
 * here); this layer only guarantees atomicity of the list:
 *
 *  - Every target is validated before the first write: ctrl and
 *    domain in range for that controller, no duplicate target,
 *    and at least one registry step per target.  A target with
 *    no vendor steps (11 of the 32 domains, e.g. mm-infra) fails
 *    the whole transaction with -ENODATA up front, instead of
 *    being discovered after earlier domains were protected.
 *  - Protect runs in array order.  On failure at index k the
 *    per-domain executor has already released domain k itself;
 *    this layer then unprotects domains k-1..0 in reverse order
 *    and returns the original error, even if a rollback
 *    unprotect also fails (rollback continues past such a
 *    failure so one stuck domain cannot strand the rest).
 *  - Unprotect runs in array order and stops at the first
 *    failure without re-protecting anything: a domain that is
 *    powering on must never be bus-isolated again by an error
 *    path (same rule as mt6899-bp-seq.h).
 *
 * @failed, when non-NULL, receives the index that failed, or the
 * target count on success.
 */

#ifndef __PMDOMAIN_MEDIATEK_MT6899_BP_TXN_H
#define __PMDOMAIN_MEDIATEK_MT6899_BP_TXN_H

#include <linux/errno.h>
#include <linux/types.h>

#include "mt6899-bp-seq.h"

/* 7 SPM + 25 HFRP domains; a longer list must contain a duplicate. */
#define MT6899_BP_TXN_MAX_TARGETS \
	(MT6899_SPM_POWER_DOMAIN_NR + MT6899_HFRP_POWER_DOMAIN_NR)

struct mt6899_bp_target {
	u8 ctrl;	/* enum mt6899_bp_ctrl */
	u8 domain;	/* MT6899_POWER_DOMAIN_* of that ctrl */
};

static inline bool mt6899_bp_target_has_steps(unsigned int ctrl,
					      unsigned int domain)
{
	unsigned int i;

	for (i = 0; i < ARRAY_SIZE(mt6899_bp_steps); i++)
		if (mt6899_bp_steps[i].ctrl == ctrl &&
		    mt6899_bp_steps[i].domain == domain)
			return true;
	return false;
}

/* Validate the whole list; zero regmap access happens here. */
static inline int mt6899_bp_txn_validate(const struct mt6899_bp_ops *ops,
					 const struct mt6899_bp_target *t,
					 unsigned int n,
					 unsigned int poll_tries,
					 unsigned int *failed)
{
	unsigned int i, j;

	if (!ops || !ops->write || !ops->read || !t || !n ||
	    n > MT6899_BP_TXN_MAX_TARGETS || !poll_tries)
		return -EINVAL;

	for (i = 0; i < n; i++) {
		unsigned int nr = t[i].ctrl == MT6899_BP_CTRL_SPM ?
			MT6899_SPM_POWER_DOMAIN_NR :
			MT6899_HFRP_POWER_DOMAIN_NR;

		if (t[i].ctrl > MT6899_BP_CTRL_HFRP || t[i].domain >= nr) {
			if (failed)
				*failed = i;
			return -EINVAL;
		}
		for (j = 0; j < i; j++)
			if (t[j].ctrl == t[i].ctrl &&
			    t[j].domain == t[i].domain) {
				if (failed)
					*failed = i;
				return -EINVAL;
			}
		if (!mt6899_bp_target_has_steps(t[i].ctrl, t[i].domain)) {
			if (failed)
				*failed = i;
			return -ENODATA;
		}
	}
	return 0;
}

/*
 * Core transaction.  Callers must apply the enable gate
 * themselves (the public wrappers below do); host tests call
 * this directly against a fake regmap.
 */
static inline int mt6899_bp_txn_run(const struct mt6899_bp_ops *ops,
				    const struct mt6899_bp_target *t,
				    unsigned int n, bool protect,
				    unsigned int poll_tries,
				    unsigned int *failed)
{
	unsigned int i;
	int ret;

	ret = mt6899_bp_txn_validate(ops, t, n, poll_tries, failed);
	if (ret)
		return ret;

	for (i = 0; i < n; i++) {
		ret = mt6899_bp_seq_run(ops, t[i].ctrl, t[i].domain,
					protect, poll_tries);
		if (!ret)
			continue;
		if (failed)
			*failed = i;
		if (protect) {
			/*
			 * Domain i released itself inside the
			 * per-domain executor; release the ones
			 * protected before it, reverse order.
			 * Keep the original error.
			 */
			while (i-- > 0)
				mt6899_bp_seq_run(ops, t[i].ctrl,
						  t[i].domain, false,
						  poll_tries);
		}
		return ret;
	}
	if (failed)
		*failed = n;
	return 0;
}

/*
 * Public entry points: fail-closed while the enable gate is 0.
 * Zero regmap access happens on the refused path.
 */
static inline int mt6899_bp_txn_protect(const struct mt6899_bp_ops *ops,
					const struct mt6899_bp_target *t,
					unsigned int n,
					unsigned int poll_tries,
					unsigned int *failed)
{
	if (!MT6899_SCPSYS_ENABLE_ALLOWED)
		return -EACCES;
	return mt6899_bp_txn_run(ops, t, n, true, poll_tries, failed);
}

static inline int mt6899_bp_txn_unprotect(const struct mt6899_bp_ops *ops,
					  const struct mt6899_bp_target *t,
					  unsigned int n,
					  unsigned int poll_tries,
					  unsigned int *failed)
{
	if (!MT6899_SCPSYS_ENABLE_ALLOWED)
		return -EACCES;
	return mt6899_bp_txn_run(ops, t, n, false, poll_tries, failed);
}

#endif /* __PMDOMAIN_MEDIATEK_MT6899_BP_TXN_H */
