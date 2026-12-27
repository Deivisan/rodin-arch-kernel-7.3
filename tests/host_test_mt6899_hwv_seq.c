/* SPDX-License-Identifier: GPL-2.0-only */
/*
 * Host test for mt6899-hwv-seq.h against a fake mm-hw-ccf regmap.
 *
 * Build (repo root):
 *   cc -Wall -Wextra -Werror \
 *     -I tests/pmdomain-stub-include -I drivers/pmdomain/mediatek \
 *     tests/host_test_mt6899_hwv_seq.c -o /tmp/host_test_mt6899_hwv_seq
 *
 * The fake models the upstream HWV contract: DONE bit set = idle,
 * a SET write reads back set once the vote starts and raises EN
 * (SET_STA clear) when enable completes; a CLR write reads back
 * clear once started and leaves CLR_STA clear when disable
 * completes.  Every access is counted/logged so order, the
 * no-opposite-vote rule and zero-access refusals are asserted
 * exactly.  NAO-FLASHABLE, HW=0: no hardware is touched.
 */
#include <errno.h>
#include <stdio.h>
#include <string.h>

#include "mt6899-hwv-seq.h"

static int fails, checks;
#define CHECK(c) do { checks++; if (!(c)) { \
	printf("FAIL %s:%d %s\n", __FILE__, __LINE__, #c); fails++; } } while (0)

#define REGS_NR (0x2000 / 4)
struct fake {
	unsigned int regs[REGS_NR];
	unsigned int rd_count[REGS_NR];
	unsigned int wr_offs[8], wr_mask[8];
	int nread, nwrite, nsettle, ndelay;
	int never_started, never_en, stuck_set_sta, stuck_clr_sta;
	int fail_read_at;	/* 1-based read index, 0 = never */
	int fail_write;
	int en_delay_reads, en_pending_countdown;
	unsigned int en_pending_mask;
};

static void fake_init(struct fake *f)
{
	memset(f, 0, sizeof(*f));
	/* DONE: every recorded shift idle; EN/SET_STA/CLR_STA clear. */
	f->regs[hfrpsys_hwv_domain_data_mt6899[1].done / 4] = 0xff;
}

static int fake_write(void *ctx, unsigned int offs, unsigned int mask)
{
	struct fake *f = ctx;
	const struct scpsys_hwv_domain_data *d =
		&hfrpsys_hwv_domain_data_mt6899[1];

	if (f->nwrite < 8) {
		f->wr_offs[f->nwrite] = offs;
		f->wr_mask[f->nwrite] = mask;
	}
	f->nwrite++;
	if (f->fail_write)
		return -EIO;
	if (offs == d->set) {
		if (!f->never_started)
			f->regs[offs / 4] |= mask;
		if (f->stuck_set_sta)
			f->regs[d->set_sta / 4] |= mask;
		if (!f->never_en) {
			f->en_pending_mask = mask;
			f->en_pending_countdown = f->en_delay_reads;
			if (!f->en_delay_reads)
				f->regs[d->en / 4] |= mask;
		}
	} else if (offs == d->clr) {
		if (f->never_started)
			f->regs[offs / 4] |= mask;
		else
			f->regs[offs / 4] &= ~mask;
		f->regs[d->en / 4] &= ~mask;
		if (f->stuck_clr_sta)
			f->regs[d->clr_sta / 4] |= mask;
	}
	return 0;
}

static int fake_read(void *ctx, unsigned int offs, unsigned int *val)
{
	struct fake *f = ctx;
	const struct scpsys_hwv_domain_data *d =
		&hfrpsys_hwv_domain_data_mt6899[1];

	f->nread++;
	if (offs / 4 < REGS_NR)
		f->rd_count[offs / 4]++;
	if (f->fail_read_at == f->nread)
		return -EIO;
	if (offs == d->en && f->en_pending_mask &&
	    f->en_pending_countdown > 0 &&
	    --f->en_pending_countdown == 0)
		f->regs[d->en / 4] |= f->en_pending_mask;
	*val = offs / 4 < REGS_NR ? f->regs[offs / 4] : 0;
	return 0;
}

static void fake_delay(void *ctx) { ((struct fake *)ctx)->ndelay++; }
static void fake_settle(void *ctx) { ((struct fake *)ctx)->nsettle++; }

static struct mt6899_hwv_ops ops_for(struct fake *f)
{
	struct mt6899_hwv_ops ops = {
		.ctx = f, .write = fake_write, .read = fake_read,
		.poll_delay = fake_delay, .settle = fake_settle,
	};

	return ops;
}

int main(void)
{
	static const unsigned int named[] = { 1, 5, 6, 7, 8, 9, 18 };
	static const int shifts[] = { 0, 3, 4, 5, 6, 1, 7 };
	struct fake f;
	struct mt6899_hwv_ops ops;
	unsigned int i;
	int named_count = 0;

	/* Recorded table shape: 7 named, shift 2 unassigned. */
	for (i = 0; i < ARRAY_SIZE(hfrpsys_hwv_domain_data_mt6899); i++) {
		const struct scpsys_hwv_domain_data *d =
			&hfrpsys_hwv_domain_data_mt6899[i];

		if (!d->name)
			continue;
		named_count++;
		CHECK(d->set == 0x0198 && d->clr == 0x019c &&
		      d->done == 0x141c && d->en == 0x1410 &&
		      d->set_sta == 0x146c && d->clr_sta == 0x1470);
		CHECK(d->setclr_bit != 2);
	}
	CHECK(named_count == 7);
	CHECK(ARRAY_SIZE(hfrpsys_hwv_domain_data_mt6899) == 19);

	/* Every named domain votes on then off, exact write. */
	for (i = 0; i < ARRAY_SIZE(named); i++) {
		fake_init(&f);
		ops = ops_for(&f);
		CHECK(mt6899_hwv_seq_run(&ops, named[i], true, 4) == 0);
		CHECK(f.nwrite == 1 && f.wr_offs[0] == 0x0198 &&
		      f.wr_mask[0] == (1U << shifts[i]));
		CHECK(f.nsettle == 0);
		CHECK(mt6899_hwv_seq_run(&ops, named[i], false, 4) == 0);
		CHECK(f.nwrite == 2 && f.wr_offs[1] == 0x019c &&
		      f.wr_mask[1] == (1U << shifts[i]));
		CHECK(f.nsettle == 1);
	}

	/* Enable gate: public wrappers refuse, zero regmap access. */
	fake_init(&f);
	ops = ops_for(&f);
	CHECK(MT6899_SCPSYS_ENABLE_ALLOWED == 0);
	CHECK(mt6899_hwv_power_on(&ops, 1, 4) == -EACCES);
	CHECK(mt6899_hwv_power_off(&ops, 1, 4) == -EACCES);
	CHECK(f.nread == 0 && f.nwrite == 0 && f.nsettle == 0);

	/* Holes are -ENODATA, out-of-table -EINVAL, zero access. */
	fake_init(&f);
	ops = ops_for(&f);
	CHECK(mt6899_hwv_seq_run(&ops, 0, true, 4) == -ENODATA);
	CHECK(mt6899_hwv_seq_run(&ops, 2, true, 4) == -ENODATA);
	CHECK(mt6899_hwv_seq_run(&ops, 10, false, 4) == -ENODATA);
	CHECK(mt6899_hwv_seq_run(&ops, 19, true, 4) == -EINVAL);
	CHECK(mt6899_hwv_seq_run(&ops, 999, true, 4) == -EINVAL);
	CHECK(mt6899_hwv_seq_run(&ops, 1, true, 0) == -EINVAL);
	CHECK(mt6899_hwv_seq_run(NULL, 1, true, 4) == -EINVAL);
	CHECK(f.nread == 0 && f.nwrite == 0);

	/* HWV never idle: timeout, no vote written, bounded reads. */
	fake_init(&f);
	f.regs[hfrpsys_hwv_domain_data_mt6899[1].done / 4] = 0;
	ops = ops_for(&f);
	CHECK(mt6899_hwv_seq_run(&ops, 1, true, 3) == -ETIMEDOUT);
	CHECK(f.nwrite == 0 && f.nread == 3 && f.ndelay == 2);

	/* Started-ack never lands (on): 1 SET write, no CLR vote. */
	fake_init(&f);
	f.never_started = 1;
	ops = ops_for(&f);
	CHECK(mt6899_hwv_seq_run(&ops, 9, true, 3) == -ETIMEDOUT);
	CHECK(f.nwrite == 1 && f.wr_offs[0] == 0x0198 &&
	      f.wr_mask[0] == (1U << 1));

	/* Started-ack never lands (off): 1 CLR write, no SET vote. */
	fake_init(&f);
	f.never_started = 1;
	ops = ops_for(&f);
	CHECK(mt6899_hwv_seq_run(&ops, 9, false, 3) == -ETIMEDOUT);
	CHECK(f.nwrite == 1 && f.wr_offs[0] == 0x019c);
	CHECK(f.nsettle == 0);

	/* Enable-done: EN never rises, and SET_STA stuck, both fail. */
	fake_init(&f);
	f.never_en = 1;
	ops = ops_for(&f);
	CHECK(mt6899_hwv_seq_run(&ops, 5, true, 3) == -ETIMEDOUT);
	CHECK(f.nwrite == 1);
	fake_init(&f);
	f.stuck_set_sta = 1;
	ops = ops_for(&f);
	CHECK(mt6899_hwv_seq_run(&ops, 5, true, 3) == -ETIMEDOUT);
	CHECK(f.nwrite == 1);

	/* Disable-done: CLR_STA stuck fails after exactly one settle. */
	fake_init(&f);
	f.stuck_clr_sta = 1;
	ops = ops_for(&f);
	CHECK(mt6899_hwv_seq_run(&ops, 18, false, 3) == -ETIMEDOUT);
	CHECK(f.nwrite == 1 && f.nsettle == 1);

	/* Delayed EN ack still succeeds within the poll bound. */
	fake_init(&f);
	f.en_delay_reads = 3;
	ops = ops_for(&f);
	CHECK(mt6899_hwv_seq_run(&ops, 7, true, 5) == 0);
	CHECK(f.rd_count[hfrpsys_hwv_domain_data_mt6899[7].en / 4] == 3);

	/* Read/write errors propagate, no vote after a read error. */
	fake_init(&f);
	f.fail_read_at = 1;
	ops = ops_for(&f);
	CHECK(mt6899_hwv_seq_run(&ops, 1, true, 4) == -EIO);
	CHECK(f.nwrite == 0);
	fake_init(&f);
	f.fail_write = 1;
	ops = ops_for(&f);
	CHECK(mt6899_hwv_seq_run(&ops, 1, false, 4) == -EIO);
	CHECK(f.nwrite == 1 && f.nsettle == 0);

	printf("%s hwv-seq host %d/%d checks\n",
	       fails ? "FAIL" : "PASS", checks - fails, checks);
	return fails ? 1 : 0;
}
