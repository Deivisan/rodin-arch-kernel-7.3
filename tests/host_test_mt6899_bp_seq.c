/* SPDX-License-Identifier: GPL-2.0-only */
/*
 * Host test for mt6899-bp-seq.h against a fake regmap.
 *
 * Build (repo root):
 *   cc -Wall -Wextra -Werror \
 *     -I tests/pmdomain-stub-include -I drivers/pmdomain/mediatek \
 *     tests/host_test_mt6899_bp_seq.c -o /tmp/host_test_mt6899_bp_seq
 *
 * The fake models the vendor set/clr/sta contract: a write of
 * mask to a step's set_offs raises mask in its sta_offs (after a
 * configurable number of sta reads), a write to clr_offs drops
 * it.  Every write/read is logged so order, ack waits and the
 * rollback path are asserted exactly, not approximately.
 * NAO-FLASHABLE, HW=0: no hardware is touched.
 */
#include <errno.h>
#include <stdio.h>
#include <string.h>

#include "mt6899-bp-seq.h"

static int fails, checks;
#define CHECK(c) do { checks++; if (!(c)) { \
	printf("FAIL %s:%d %s\n", __FILE__, __LINE__, #c); fails++; } } while (0)

#define MAX_LOG 128
struct logent { char kind; unsigned int regmap; unsigned int offs;
		unsigned int mask; };
struct fake {
	unsigned int sta[MT6899_BP_REGMAP_COUNT][0x1000 / 4];
	struct logent log[MAX_LOG];
	int nlog, nread, nwrite;
	int ack_delay_reads;	/* sta reads before a pending ack lands */
	int pending_reads;
	unsigned int pend_regmap, pend_offs, pend_mask;
	int pend_set;
	int never_ack_regmap;	/* -1 = ack everything */
	int fail_write_at;	/* 1-based write index to fail, 0 = never */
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
		f->log[f->nlog++] = (struct logent){ 'W', regmap, offs, mask };
	if (f->fail_write_at == f->nwrite)
		return -EIO;
	for (i = 0; i < ARRAY_SIZE(mt6899_bp_steps); i++) {
		const struct mt6899_bp_step *s = &mt6899_bp_steps[i];

		if (s->regmap != regmap)
			continue;
		if (offs == s->set_offs && mask == s->mask) {
			f->pend_regmap = regmap;
			f->pend_offs = s->sta_offs;
			f->pend_mask = mask;
			f->pend_set = 1;
			f->pending_reads = f->ack_delay_reads;
		} else if (offs == s->clr_offs && mask == s->mask) {
			f->pend_regmap = regmap;
			f->pend_offs = s->sta_offs;
			f->pend_mask = mask;
			f->pend_set = 0;
			f->pending_reads = f->ack_delay_reads;
		}
	}
	return 0;
}

static int fake_read(void *ctx, unsigned int regmap, unsigned int offs,
		     unsigned int *val)
{
	struct fake *f = ctx;

	f->nread++;
	if (f->nlog < MAX_LOG)
		f->log[f->nlog++] = (struct logent){ 'R', regmap, offs, 0 };
	if (f->pend_mask && (int)f->pend_regmap != f->never_ack_regmap &&
	    f->pending_reads-- <= 0) {
		if (f->pend_set)
			f->sta[f->pend_regmap][f->pend_offs / 4] |= f->pend_mask;
		else
			f->sta[f->pend_regmap][f->pend_offs / 4] &= ~f->pend_mask;
		f->pend_mask = 0;
	}
	*val = f->sta[regmap][offs / 4];
	return 0;
}

static struct mt6899_bp_ops ops_of(struct fake *f)
{
	struct mt6899_bp_ops ops = { f, fake_write, fake_read, NULL };

	return ops;
}

/* The nth write (0-based) equals (regmap, offs, mask). */
static int write_is(struct fake *f, int nth, unsigned int regmap,
		    unsigned int offs, unsigned int mask)
{
	int i, seen = 0;

	for (i = 0; i < f->nlog; i++) {
		if (f->log[i].kind != 'W')
			continue;
		if (seen++ == nth)
			return f->log[i].regmap == regmap &&
			       f->log[i].offs == offs &&
			       f->log[i].mask == mask;
	}
	return 0;
}

int main(void)
{
	struct fake f;
	struct mt6899_bp_ops ops;
	int ret;

	/* md steps, vendor mtk-scpsys-mt6899.c:202/204/206 */
	const unsigned int md_set[3] = { 0x24, 0x84, 0x84 };
	const unsigned int md_clr[3] = { 0x28, 0x88, 0x88 };
	const unsigned int md_mask[3] = { 0x60000000, 0xc0, 0xc0 };

	/* 1. protect md: IFR -> EMI-nemi -> EMI-semi, ack each */
	fake_init(&f); ops = ops_of(&f);
	ret = mt6899_bp_seq_run(&ops, MT6899_BP_CTRL_SPM,
				MT6899_POWER_DOMAIN_MD, true, 10);
	CHECK(ret == 0);
	CHECK(f.nwrite == 3 && f.nread == 3);
	CHECK(write_is(&f, 0, MT6899_BP_REGMAP_INFRA_IFRBUS_AO,
		       md_set[0], md_mask[0]));
	CHECK(write_is(&f, 1, MT6899_BP_REGMAP_EMI_NEMICFG_AO,
		       md_set[1], md_mask[1]));
	CHECK(write_is(&f, 2, MT6899_BP_REGMAP_EMI_SEMICFG_AO,
		       md_set[2], md_mask[2]));

	/* 2. unprotect md: clr in registry order, ack waited (md
	 *    is the only non-IGN domain, EMI steps included) */
	ret = mt6899_bp_seq_run(&ops, MT6899_BP_CTRL_SPM,
				MT6899_POWER_DOMAIN_MD, false, 10);
	CHECK(ret == 0);
	CHECK(f.nwrite == 6 && f.nread == 6);
	CHECK(write_is(&f, 3, MT6899_BP_REGMAP_INFRA_IFRBUS_AO,
		       md_clr[0], md_mask[0]));
	CHECK(write_is(&f, 4, MT6899_BP_REGMAP_EMI_NEMICFG_AO,
		       md_clr[1], md_mask[1]));
	CHECK(write_is(&f, 5, MT6899_BP_REGMAP_EMI_SEMICFG_AO,
		       md_clr[2], md_mask[2]));

	/* 3. unprotect conn (all BUS_PROT_IGN): clr writes, no polls */
	fake_init(&f); ops = ops_of(&f);
	ret = mt6899_bp_seq_run(&ops, MT6899_BP_CTRL_SPM,
				MT6899_POWER_DOMAIN_CONN, false, 10);
	CHECK(ret == 0);
	CHECK(f.nwrite == 4 && f.nread == 0);

	/* 4. protect conn: ack is still waited on set, IGN or not */
	fake_init(&f); ops = ops_of(&f);
	ret = mt6899_bp_seq_run(&ops, MT6899_BP_CTRL_SPM,
				MT6899_POWER_DOMAIN_CONN, true, 10);
	CHECK(ret == 0);
	CHECK(f.nwrite == 4 && f.nread == 4);

	/* 5. EMI-semi ack never comes: bounded timeout, then
	 *    rollback clr in reverse order (semi, nemi, ifr) */
	fake_init(&f); ops = ops_of(&f);
	f.never_ack_regmap = MT6899_BP_REGMAP_EMI_SEMICFG_AO;
	ret = mt6899_bp_seq_run(&ops, MT6899_BP_CTRL_SPM,
				MT6899_POWER_DOMAIN_MD, true, 5);
	CHECK(ret == -ETIMEDOUT);
	CHECK(f.nread == 2 + 5);	/* 2 acked + 5 bounded tries */
	CHECK(f.nwrite == 3 + 3);	/* 3 set + 3 rollback clr */
	CHECK(write_is(&f, 3, MT6899_BP_REGMAP_EMI_SEMICFG_AO,
		       md_clr[2], md_mask[2]));
	CHECK(write_is(&f, 4, MT6899_BP_REGMAP_EMI_NEMICFG_AO,
		       md_clr[1], md_mask[1]));
	CHECK(write_is(&f, 5, MT6899_BP_REGMAP_INFRA_IFRBUS_AO,
		       md_clr[0], md_mask[0]));

	/* 6. delayed ack inside the bound still succeeds */
	fake_init(&f); ops = ops_of(&f);
	f.ack_delay_reads = 3;
	ret = mt6899_bp_seq_run(&ops, MT6899_BP_CTRL_SPM,
				MT6899_POWER_DOMAIN_MD, true, 10);
	CHECK(ret == 0);
	CHECK(f.nread == 12);		/* 4 reads per step */

	/* 7. set write fails on step 2: rollback step 1 only,
	 *    step 3 never attempted */
	fake_init(&f); ops = ops_of(&f);
	f.fail_write_at = 2;
	ret = mt6899_bp_seq_run(&ops, MT6899_BP_CTRL_SPM,
				MT6899_POWER_DOMAIN_MD, true, 10);
	CHECK(ret == -EIO);
	CHECK(f.nwrite == 3);		/* set, failed set, rollback clr */
	CHECK(write_is(&f, 2, MT6899_BP_REGMAP_INFRA_IFRBUS_AO,
		       md_clr[0], md_mask[0]));

	/* 8. public wrappers fail closed while ENABLE_ALLOWED=0:
	 *    zero regmap access on the refused path */
	fake_init(&f); ops = ops_of(&f);
	CHECK(MT6899_SCPSYS_ENABLE_ALLOWED == 0);
	CHECK(mt6899_bp_protect(&ops, MT6899_BP_CTRL_SPM,
				MT6899_POWER_DOMAIN_MD, 10) == -EACCES);
	CHECK(mt6899_bp_unprotect(&ops, MT6899_BP_CTRL_SPM,
				  MT6899_POWER_DOMAIN_MD, 10) == -EACCES);
	CHECK(f.nwrite == 0 && f.nread == 0);

	/* 9. domain with no vendor bp steps: -ENODATA, no writes
	 *    (mm-infra is one of the 11 without a bp_table entry) */
	fake_init(&f); ops = ops_of(&f);
	ret = mt6899_bp_seq_run(&ops, MT6899_BP_CTRL_HFRP,
				MT6899_POWER_DOMAIN_MM_INFRA, true, 10);
	CHECK(ret == -ENODATA);
	CHECK(f.nwrite == 0 && f.nread == 0);

	/* 10. invalid input rejected before any regmap access */
	fake_init(&f); ops = ops_of(&f);
	CHECK(mt6899_bp_seq_run(&ops, MT6899_BP_CTRL_SPM,
				MT6899_POWER_DOMAIN_MD, true, 0) == -EINVAL);
	CHECK(mt6899_bp_seq_run(NULL, MT6899_BP_CTRL_SPM,
				MT6899_POWER_DOMAIN_MD, true, 10) == -EINVAL);
	CHECK(mt6899_bp_seq_run(&ops, 99, MT6899_POWER_DOMAIN_MD,
				true, 10) == -EINVAL);
	CHECK(f.nwrite == 0 && f.nread == 0);

	/* 11. unprotect ack never comes on step 2: stop, step 3
	 *     never attempted, and NO re-protect (asymmetry vs
	 *     case 5: a powering-on domain is never bus-isolated
	 *     again by an error path) */
	fake_init(&f); ops = ops_of(&f);
	ret = mt6899_bp_seq_run(&ops, MT6899_BP_CTRL_SPM,
				MT6899_POWER_DOMAIN_MD, true, 10);
	CHECK(ret == 0);
	f.never_ack_regmap = MT6899_BP_REGMAP_EMI_NEMICFG_AO;
	ret = mt6899_bp_seq_run(&ops, MT6899_BP_CTRL_SPM,
				MT6899_POWER_DOMAIN_MD, false, 5);
	CHECK(ret == -ETIMEDOUT);
	CHECK(f.nwrite == 3 + 2);	/* 3 set + 2 clr, no re-protect */
	CHECK(f.nread == 3 + 1 + 5);	/* protect acks + IFR ack + tries */
	CHECK(write_is(&f, 3, MT6899_BP_REGMAP_INFRA_IFRBUS_AO,
		       md_clr[0], md_mask[0]));
	CHECK(write_is(&f, 4, MT6899_BP_REGMAP_EMI_NEMICFG_AO,
		       md_clr[1], md_mask[1]));

	/* 12. unprotect clr write fails on step 2: same contract,
	 *     step 3 never attempted, no set_offs written */
	fake_init(&f); ops = ops_of(&f);
	ret = mt6899_bp_seq_run(&ops, MT6899_BP_CTRL_SPM,
				MT6899_POWER_DOMAIN_MD, true, 10);
	CHECK(ret == 0);
	f.fail_write_at = 5;	/* 3 set + IFR clr + failing nemi clr */
	ret = mt6899_bp_seq_run(&ops, MT6899_BP_CTRL_SPM,
				MT6899_POWER_DOMAIN_MD, false, 10);
	CHECK(ret == -EIO);
	CHECK(f.nwrite == 5);
	CHECK(f.nread == 3 + 1);	/* protect acks + IFR clr ack */

	printf(fails ? "host_test_mt6899_bp_seq FAIL %d/%d\n"
		     : "host_test_mt6899_bp_seq PASS %d/%d\n",
	       fails ? fails : checks, checks);
	return fails != 0;
}
