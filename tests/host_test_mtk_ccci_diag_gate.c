/* SPDX-License-Identifier: GPL-2.0 */
/*
 * Host test for the MT6899 CCCI diagnostic gate/parser.
 * NAO-FLASHABLE, HW=0: pure logic over snapshots/samples,
 * no hardware access.  Build (from repo root):
 *   cc -std=c11 -Wall -Wextra -Werror \
 *     tests/host_test_mtk_ccci_diag_gate.c -o /tmp/diag_gate
 */
#include <stdio.h>
#include <string.h>

#include "../drivers/misc/mediatek/ccci/mtk-ccci-mt6899.h"

static int failures;

#define CHECK(cond) do { \
	if (!(cond)) { \
		printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond); \
		failures++; \
	} \
} while (0)

static struct mtk_ccci_diag_snapshot ccif_ok(void)
{
	struct mtk_ccci_diag_snapshot s = { 0 };

	s.stage = MTK_CCCI_STAGE_CCIF;
	s.compat_ok = true;
	s.available = true;
	s.clocks_present = true;
	s.power_domains_present = true;
	s.num_res = 2;
	s.res[0].start = MTK_CCCI_DIAG_CCIF_AP_BASE;
	s.res[0].size = MTK_CCCI_DIAG_CCIF_SIZE;
	s.res[0].is_mem = true;
	s.res[1].start = MTK_CCCI_DIAG_CCIF_MD_BASE;
	s.res[1].size = MTK_CCCI_DIAG_CCIF_SIZE;
	s.res[1].is_mem = true;
	s.num_irqs = 2;
	s.irq[0] = MTK_CCCI_DIAG_CCIF_IRQ_AP;
	s.irq[1] = MTK_CCCI_DIAG_CCIF_IRQ_MD;
	s.irq_type[0] = MTK_CCCI_DIAG_IRQ_GIC_SPI;
	s.irq_type[1] = MTK_CCCI_DIAG_IRQ_GIC_SPI;
	s.irq_trigger[0] = MTK_CCCI_DIAG_IRQ_LEVEL_HIGH;
	s.irq_trigger[1] = MTK_CCCI_DIAG_IRQ_LEVEL_HIGH;
	s.sram_present = true;
	s.sram_size = MTK_CCCI_DIAG_SRAM_SIZE;
	return s;
}

int main(void)
{
	struct mtk_ccci_diag_snapshot s = ccif_ok();
	struct mtk_ccci_md_diag d;
	const struct mtk_ccci_diag_ops ops = {
		.boot = mtk_ccci_diag_boot,
		.reset = mtk_ccci_diag_reset,
		.write = mtk_ccci_diag_write,
	};
	char big[MTK_CCCI_DIAG_MAX_INPUT + 2];

	/* Gate: fully pinned snapshot is diag-only, never bind. */
	CHECK(mtk_ccci_diag_gate(&s) == MTK_CCCI_DIAG_ONLY_OK);
	CHECK(mtk_ccci_diag_gate(NULL) ==
	      MTK_CCCI_DIAG_REFUSE_IDENTITY);
	s.compat_ok = false;
	CHECK(mtk_ccci_diag_gate(&s) ==
	      MTK_CCCI_DIAG_REFUSE_IDENTITY);
	s = ccif_ok();
	s.stage = MTK_CCCI_NR_STAGES;
	CHECK(mtk_ccci_diag_gate(&s) ==
	      MTK_CCCI_DIAG_REFUSE_IDENTITY);
	s = ccif_ok();
	s.available = false;
	CHECK(mtk_ccci_diag_gate(&s) ==
	      MTK_CCCI_DIAG_REFUSE_DISABLED);
	s = ccif_ok();
	s.res[1].start += 0x1000;
	CHECK(mtk_ccci_diag_gate(&s) ==
	      MTK_CCCI_DIAG_REFUSE_RESOURCES);
	s = ccif_ok();
	s.irq[1] = 880;
	CHECK(mtk_ccci_diag_gate(&s) ==
	      MTK_CCCI_DIAG_REFUSE_RESOURCES);
	/* Same SPI numbers, wrong type/trigger: not identity. */
	s = ccif_ok();
	s.irq_type[0] = 1; /* GIC_PPI, not GIC_SPI */
	CHECK(mtk_ccci_diag_gate(&s) ==
	      MTK_CCCI_DIAG_REFUSE_RESOURCES);
	s = ccif_ok();
	s.irq_trigger[1] = 1; /* edge, not level-high */
	CHECK(mtk_ccci_diag_gate(&s) ==
	      MTK_CCCI_DIAG_REFUSE_RESOURCES);
	s = ccif_ok();
	s.sram_size = 256;
	CHECK(mtk_ccci_diag_gate(&s) ==
	      MTK_CCCI_DIAG_REFUSE_RESOURCES);
	s = ccif_ok();
	s.num_res = 3;
	CHECK(mtk_ccci_diag_gate(&s) ==
	      MTK_CCCI_DIAG_REFUSE_RESOURCES);
	/* Today: binding has no clocks/power-domains. */
	s = ccif_ok();
	s.clocks_present = false;
	s.power_domains_present = false;
	CHECK(mtk_ccci_diag_gate(&s) ==
	      MTK_CCCI_DIAG_REFUSE_PROVIDERS);

	/* mddriver pinned; dpmaif can never complete identity. */
	s = ccif_ok();
	s.stage = MTK_CCCI_STAGE_MDDRIVER;
	s.num_res = 1;
	s.res[0].start = MTK_CCCI_DIAG_MD_BASE;
	s.res[0].size = MTK_CCCI_DIAG_MD_SIZE;
	s.num_irqs = 0;
	s.sram_present = false;
	CHECK(mtk_ccci_diag_gate(&s) == MTK_CCCI_DIAG_ONLY_OK);
	s.stage = MTK_CCCI_STAGE_DPMAIF;
	s.num_res = 1;
	s.res[0].start = MTK_CCCI_DIAG_DPMAIF_BASE;
	s.res[0].size = 0;
	CHECK(mtk_ccci_diag_gate(&s) ==
	      MTK_CCCI_DIAG_REFUSE_RESOURCES);
	s.res[0].size = 0x1000; /* invented size still refuses */
	CHECK(mtk_ccci_diag_gate(&s) ==
	      MTK_CCCI_DIAG_REFUSE_RESOURCES);

	/* Parser: known HW symptom md_state=0, ~1/s read fail. */
	CHECK(mtk_ccci_diag_parse_md_state(
		"md_state=0 ccci_read_fail_milli=1000\n",
		strlen("md_state=0 ccci_read_fail_milli=1000\n"),
		&d) == 0);
	CHECK(d.md_state == 0 && d.read_fail_milli == 1000);
	CHECK(d.class == MTK_CCCI_MD_OFF_READ_FAIL);
	CHECK(mtk_ccci_diag_parse_md_state(
		"md_state=0 ccci_read_fail_milli=0",
		strlen("md_state=0 ccci_read_fail_milli=0"), &d) == 0);
	CHECK(d.class == MTK_CCCI_MD_OFF);
	CHECK(mtk_ccci_diag_parse_md_state(
		"md_state=0 ccci_read_fail_milli=5000",
		strlen("md_state=0 ccci_read_fail_milli=5000"),
		&d) == 0);
	CHECK(d.class == MTK_CCCI_MD_READ_FAIL_STORM);
	CHECK(mtk_ccci_diag_parse_md_state(
		"md_state=3 ccci_read_fail_milli=0",
		strlen("md_state=3 ccci_read_fail_milli=0"), &d) == 0);
	CHECK(d.class == MTK_CCCI_MD_STATE_NONZERO_DIAG);

	/* Parser limits: oversize, overflow, garbage, negative. */
	memset(big, '0', sizeof(big));
	CHECK(mtk_ccci_diag_parse_md_state(big, sizeof(big), &d) ==
	      -E2BIG);
	CHECK(mtk_ccci_diag_parse_md_state(
		"md_state=256 ccci_read_fail_milli=0",
		strlen("md_state=256 ccci_read_fail_milli=0"), &d) ==
	      -EINVAL);
	CHECK(mtk_ccci_diag_parse_md_state(
		"md_state=0 ccci_read_fail_milli=1000001",
		strlen("md_state=0 ccci_read_fail_milli=1000001"),
		&d) == -EINVAL);
	CHECK(mtk_ccci_diag_parse_md_state(
		"md_state=-1 ccci_read_fail_milli=0",
		strlen("md_state=-1 ccci_read_fail_milli=0"), &d) ==
	      -EINVAL);
	CHECK(mtk_ccci_diag_parse_md_state(
		"md_state=0 ccci_read_fail_milli=0 extra",
		strlen("md_state=0 ccci_read_fail_milli=0 extra"),
		&d) == -EINVAL);
	CHECK(mtk_ccci_diag_parse_md_state("", 0, &d) == -EINVAL);
	CHECK(mtk_ccci_diag_parse_md_state(NULL, 1, &d) == -EINVAL);
	CHECK(mtk_ccci_diag_parse_md_state("md_state=0", 10,
					   NULL) == -EINVAL);

	/* Malformed interrupts must not truncate into identity. */
	CHECK(mtk_ccci_diag_num_irqs(false, -22) == 0);
	CHECK(mtk_ccci_diag_num_irqs(true, 6) == 2);
	CHECK(mtk_ccci_diag_num_irqs(true, 7) ==
	      MTK_CCCI_DIAG_IRQS_MALFORMED);
	CHECK(mtk_ccci_diag_num_irqs(true, 1) ==
	      MTK_CCCI_DIAG_IRQS_MALFORMED);
	CHECK(mtk_ccci_diag_num_irqs(true, 0) ==
	      MTK_CCCI_DIAG_IRQS_MALFORMED);
	s = ccif_ok();
	s.num_irqs = mtk_ccci_diag_num_irqs(true, 7);
	CHECK(mtk_ccci_diag_gate(&s) ==
	      MTK_CCCI_DIAG_REFUSE_RESOURCES);

	/* Actions: -EPERM by construction, any argument. */
	CHECK(ops.boot() == -EPERM);
	CHECK(ops.reset() == -EPERM);
	CHECK(ops.write("x", 1) == -EPERM);
	CHECK(ops.write(NULL, 0) == -EPERM);

	if (failures) {
		printf("FAIL host_test_mtk_ccci_diag_gate: %d\n",
		       failures);
		return 1;
	}
	printf("PASS host_test_mtk_ccci_diag_gate\n");
	return 0;
}
