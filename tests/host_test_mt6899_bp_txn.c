/* SPDX-License-Identifier: GPL-2.0-only */
/*
 * Host test for mt6899-bp-txn.h against a fake regmap.
 *
 * Build (repo root):
 *   cc -Wall -Wextra -Werror \
 *     -I tests/pmdomain-stub-include -I drivers/pmdomain/mediatek \
 *     tests/host_test_mt6899_bp_txn.c -o /tmp/host_test_mt6899_bp_txn
 *
 * The fake models the vendor set/clr/sta contract from the step
 * registry (write mask to set_offs raises it in sta_offs, write
 * to clr_offs drops it) and logs every write so transaction
 * order and rollback order are asserted exactly.
 * NAO-FLASHABLE, HW=0: no hardware is touched.
 */
#include <errno.h>
#include <stdio.h>
#include <string.h>

#include "mt6899-bp-txn.h"

static int fails, checks;
#define CHECK(c) do { checks++; if (!(c)) { \
	printf("FAIL %s:%d %s\n", __FILE__, __LINE__, #c); fails++; } } while (0)

#define MAX_LOG 256
struct logent { unsigned int regmap, offs, mask; };
struct fake {
	unsigned int sta[MT6899_BP_REGMAP_COUNT][0x1000 / 4];
	struct logent log[MAX_LOG];
	int nlog, nread, nwrite;
	int never_ack_regmap;	/* -1 = ack everything */
	int fail_write_at;	/* 1-based write index to fail, 0 = never */
	int fail_write_at2;
};

static void fake_init(struct fake *f)
{
	memset(f, 0, sizeof(*f));
	f->never_ack_regmap = -1;
}

static int fake_write(void *ctx, unsigned int regmap, unsigned int offs,
		      unsigned int mask)
{
	struct fake *f = ctx;
	size_t i;

	f->nwrite++;
	if (f->nlog < MAX_LOG)
		f->log[f->nlog++] = (struct logent){ regmap, offs, mask };
	if (f->fail_write_at == f->nwrite || f->fail_write_at2 == f->nwrite)
		return -EIO;
	if ((int)regmap == f->never_ack_regmap)
		return 0;
	for (i = 0; i < ARRAY_SIZE(mt6899_bp_steps); i++) {
		const struct mt6899_bp_step *s = &mt6899_bp_steps[i];

		if (s->regmap != regmap || s->mask != mask)
			continue;
		if (offs == s->set_offs)
			f->sta[regmap][s->sta_offs / 4] |= mask;
		else if (offs == s->clr_offs)
			f->sta[regmap][s->sta_offs / 4] &= ~mask;
	}
	return 0;
}

static int fake_read(void *ctx, unsigned int regmap, unsigned int offs,
		     unsigned int *val)
{
	struct fake *f = ctx;

	f->nread++;
	*val = f->sta[regmap][offs / 4];
	return 0;
}

static struct mt6899_bp_ops ops_of(struct fake *f)
{
	struct mt6899_bp_ops ops = { f, fake_write, fake_read, NULL };

	return ops;
}

/* Writes [from, to) all target clr_offs of some registry step. */
static int writes_are_clr(struct fake *f, int from, int to)
{
	int i;

	for (i = from; i < to; i++) {
		size_t k;
		int is_clr = 0;

		for (k = 0; k < ARRAY_SIZE(mt6899_bp_steps); k++) {
			const struct mt6899_bp_step *s = &mt6899_bp_steps[k];

			if (s->regmap == f->log[i].regmap &&
			    s->clr_offs == f->log[i].offs &&
			    s->mask == f->log[i].mask)
				is_clr = 1;
		}
		if (!is_clr)
			return 0;
	}
	return 1;
}

int main(void)
{
	struct fake f;
	struct mt6899_bp_ops ops;
	unsigned int failed;
	int ret;

	/* md 3 steps, conn 4, peri-usb0 1 (vendor bp_table) */
	const struct mt6899_bp_target chain[3] = {
		{ MT6899_BP_CTRL_SPM, MT6899_POWER_DOMAIN_MD },
		{ MT6899_BP_CTRL_SPM, MT6899_POWER_DOMAIN_CONN },
		{ MT6899_BP_CTRL_SPM, MT6899_POWER_DOMAIN_PERI_USB0 },
	};

	/* 1. protect chain: 3+4+1 set writes, ack poll each */
	fake_init(&f); ops = ops_of(&f); failed = 99;
	ret = mt6899_bp_txn_run(&ops, chain, 3, true, 10, &failed);
	CHECK(ret == 0);
	CHECK(failed == 3);
	CHECK(f.nwrite == 8 && f.nread == 8);
	/* md EMI steps are writes 1,2 (nemi then semi) */
	CHECK(f.log[1].regmap == MT6899_BP_REGMAP_EMI_NEMICFG_AO);
	CHECK(f.log[2].regmap == MT6899_BP_REGMAP_EMI_SEMICFG_AO);

	/* 2. unprotect chain: clr writes; only md polls its ack */
	ret = mt6899_bp_txn_run(&ops, chain, 3, false, 10, &failed);
	CHECK(ret == 0);
	CHECK(failed == 3);
	CHECK(f.nwrite == 16 && f.nread == 11);
	CHECK(writes_are_clr(&f, 8, 16));

	/*
	 * 3. EMI-semi never acks: md (index 0) fails, its own
	 * rollback runs, conn/peri-usb0 are never attempted.
	 */
	fake_init(&f); ops = ops_of(&f);
	f.never_ack_regmap = MT6899_BP_REGMAP_EMI_SEMICFG_AO;
	ret = mt6899_bp_txn_run(&ops, chain, 3, true, 5, &failed);
	CHECK(ret == -ETIMEDOUT);
	CHECK(failed == 0);
	CHECK(f.nwrite == 6);	/* 3 md set + 3 md rollback clr */
	CHECK(writes_are_clr(&f, 3, 6));

	/*
	 * 4. failure at index 2 (peri-usb0 set write fails):
	 * conn then md are unprotected, in that reverse order.
	 * Writes: md 3 set, conn 4 set, peri set (fails),
	 * conn 4 clr, md 3 clr = 15.
	 */
	fake_init(&f); ops = ops_of(&f);
	f.fail_write_at = 8;
	ret = mt6899_bp_txn_run(&ops, chain, 3, true, 10, &failed);
	CHECK(ret == -EIO);
	CHECK(failed == 2);
	CHECK(f.nwrite == 15);
	CHECK(writes_are_clr(&f, 8, 15));
	/* rollback starts with conn clr, ends with md IFR clr */
	CHECK(f.log[8].regmap == MT6899_BP_REGMAP_INFRA_IFRBUS_AO);
	CHECK(f.log[12].regmap == MT6899_BP_REGMAP_INFRA_IFRBUS_AO);
	CHECK(f.log[13].regmap == MT6899_BP_REGMAP_EMI_NEMICFG_AO);
	CHECK(f.log[14].regmap == MT6899_BP_REGMAP_EMI_SEMICFG_AO);

	/*
	 * 5. rollback unprotect itself fails midway: the rest of
	 * the rollback still runs and the original error wins.
	 * Peri set (write 8) and 2nd conn rollback clr (write 10)
	 * fail; md rollback clr writes must still be attempted.
	 */
	fake_init(&f); ops = ops_of(&f);
	f.fail_write_at = 8;
	f.fail_write_at2 = 10;
	ret = mt6899_bp_txn_run(&ops, chain, 3, true, 10, &failed);
	CHECK(ret == -EIO);
	CHECK(failed == 2);
	CHECK(f.nwrite == 13);
	CHECK(writes_are_clr(&f, 10, 13));

	/*
	 * 6. target with no vendor steps anywhere in the list:
	 * whole transaction refused up front, zero writes, even
	 * though md/conn before it are valid.
	 */
	{
		const struct mt6899_bp_target bad[3] = {
			{ MT6899_BP_CTRL_SPM, MT6899_POWER_DOMAIN_MD },
			{ MT6899_BP_CTRL_SPM, MT6899_POWER_DOMAIN_CONN },
			{ MT6899_BP_CTRL_HFRP,
			  MT6899_POWER_DOMAIN_MM_INFRA },
		};

		fake_init(&f); ops = ops_of(&f);
		ret = mt6899_bp_txn_run(&ops, bad, 3, true, 10, &failed);
		CHECK(ret == -ENODATA);
		CHECK(failed == 2);
		CHECK(f.nwrite == 0 && f.nread == 0);
	}

	/* 7. duplicate / out-of-range / empty rejected pre-write */
	{
		const struct mt6899_bp_target dup[2] = {
			{ MT6899_BP_CTRL_SPM, MT6899_POWER_DOMAIN_MD },
			{ MT6899_BP_CTRL_SPM, MT6899_POWER_DOMAIN_MD },
		};
		const struct mt6899_bp_target oor[1] = {
			{ MT6899_BP_CTRL_SPM, MT6899_SPM_POWER_DOMAIN_NR },
		};
		/* same numeric ID on the other ctrl is NOT a dup */
		const struct mt6899_bp_target cross[2] = {
			{ MT6899_BP_CTRL_SPM, MT6899_POWER_DOMAIN_MD },
			{ MT6899_BP_CTRL_HFRP, MT6899_POWER_DOMAIN_ISP_MAIN },
		};

		fake_init(&f); ops = ops_of(&f);
		CHECK(mt6899_bp_txn_run(&ops, dup, 2, true, 10,
					&failed) == -EINVAL);
		CHECK(failed == 1);
		CHECK(mt6899_bp_txn_run(&ops, oor, 1, true, 10,
					&failed) == -EINVAL);
		CHECK(mt6899_bp_txn_run(&ops, chain, 0, true, 10,
					&failed) == -EINVAL);
		CHECK(mt6899_bp_txn_run(&ops, chain,
					MT6899_BP_TXN_MAX_TARGETS + 1,
					true, 10, &failed) == -EINVAL);
		CHECK(mt6899_bp_txn_run(NULL, chain, 3, true, 10,
					&failed) == -EINVAL);
		CHECK(f.nwrite == 0 && f.nread == 0);
		/* md 3 + isp-main 4 steps across controllers */
		CHECK(mt6899_bp_txn_run(&ops, cross, 2, true, 10,
					&failed) == 0);
		CHECK(f.nwrite == 7);
	}

	/*
	 * 8. unprotect failure stops and never re-protects:
	 * md clr ack impossible (EMI-semi), conn/peri untouched,
	 * no set write after the failure.
	 */
	fake_init(&f); ops = ops_of(&f);
	CHECK(mt6899_bp_txn_run(&ops, chain, 3, true, 10,
				&failed) == 0);
	f.never_ack_regmap = MT6899_BP_REGMAP_EMI_SEMICFG_AO;
	/* semi sta bit is set; clr write will not drop it */
	ret = mt6899_bp_txn_run(&ops, chain, 3, false, 5, &failed);
	CHECK(ret == -ETIMEDOUT);
	CHECK(failed == 0);
	CHECK(f.nwrite == 8 + 3);	/* only md's 3 clr writes */
	CHECK(writes_are_clr(&f, 8, 11));

	/*
	 * 8b. unprotect failure at index 1: domain 0 (already
	 * unprotected) must not be touched again by an error path.
	 */
	{
		const struct mt6899_bp_target pair[2] = {
			{ MT6899_BP_CTRL_SPM, MT6899_POWER_DOMAIN_CONN },
			{ MT6899_BP_CTRL_SPM, MT6899_POWER_DOMAIN_MD },
		};

		fake_init(&f); ops = ops_of(&f);
		CHECK(mt6899_bp_txn_run(&ops, pair, 2, true, 10,
					&failed) == 0);
		f.never_ack_regmap = MT6899_BP_REGMAP_EMI_SEMICFG_AO;
		ret = mt6899_bp_txn_run(&ops, pair, 2, false, 5, &failed);
		CHECK(ret == -ETIMEDOUT);
		CHECK(failed == 1);
		/* 7 protect + 4 conn clr + 3 md clr, nothing after */
		CHECK(f.nwrite == 14);
		CHECK(writes_are_clr(&f, 7, 14));
	}

	/* 9. public wrappers fail closed, zero regmap access */
	fake_init(&f); ops = ops_of(&f);
	CHECK(MT6899_SCPSYS_ENABLE_ALLOWED == 0);
	CHECK(mt6899_bp_txn_protect(&ops, chain, 3, 10,
				    &failed) == -EACCES);
	CHECK(mt6899_bp_txn_unprotect(&ops, chain, 3, 10,
				      &failed) == -EACCES);
	CHECK(f.nwrite == 0 && f.nread == 0);

	printf(fails ? "host_test_mt6899_bp_txn FAIL %d/%d\n"
		     : "host_test_mt6899_bp_txn PASS %d/%d\n",
	       fails ? fails : checks, checks);
	return fails != 0;
}
