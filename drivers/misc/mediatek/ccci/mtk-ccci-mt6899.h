/* SPDX-License-Identifier: GPL-2.0 */
/*
 * MediaTek MT6899 modem (CCCI) skeleton -- Linux 7.3 rodin.
 *
 * NAO-FLASHABLE, HW=0.  Window data mirrors mt6899-modem.dtsi
 * (live 6.6 DT inventory, see that file); nothing here is a
 * measured hardware fact beyond that inventory.  The dpmaif
 * window size is unknown in the inventory and stays 0 rather
 * than invented.
 *
 * Diagnostic gate/parser below are pure, read-only logic over
 * a caller-filled snapshot: no MMIO, no IRQ request, no clock
 * or power handling, and every modem action (boot, reset,
 * CCCI write) is -EPERM by construction.  Known HW symptom
 * this only classifies, never fixes: md_state=0 with CCCI
 * read failures around 1/s on 6.6.  Dual kernel/host header
 * so tests/host_test_mtk_ccci_diag_gate.c exercises the exact
 * code the compile-only CI object builds.  Guarded by
 * scripts/check-rodin-modem-ccci-diag-gate.py.
 */
#ifndef MTK_CCCI_MT6899_H
#define MTK_CCCI_MT6899_H

#ifdef __KERNEL__
#include <linux/errno.h>
#include <linux/types.h>
#else
#include <errno.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
/* Tipos kernel no host (u32/u64: 4/8 bytes). */
typedef unsigned int u32;
typedef unsigned long long u64;
typedef u64 phys_addr_t;
typedef u64 resource_size_t;
#endif

struct mtk_ccci_window {
	const char *name;
	phys_addr_t base;
	resource_size_t size;	/* 0 = unknown, not invented */
};

/*
 * Canonical load/probe order (fail-closed, HW=0): the CCIF HIF
 * must come up before the MD sequencer, and the DPMAIF data
 * path last -- the 6.6 HS1 failure was exactly ccifdriver
 * unbound while consumers expected it.  Consumers probing
 * before their predecessor is ready must never start the MD;
 * in this skeleton every stage refuses with -ENODEV.
 * Cross-checked by scripts/check-rodin-ccci-ccif-load-order.py
 * and scripts/check-rodin-modem-ccci-skeleton.py.
 */
enum mtk_ccci_stage {
	MTK_CCCI_STAGE_CCIF = 0,
	MTK_CCCI_STAGE_MDDRIVER = 1,
	MTK_CCCI_STAGE_DPMAIF = 2,
	MTK_CCCI_NR_STAGES,
};

enum mtk_ccci_window_id {
	MT6899_CCCI_MDDRIVER,
	MT6899_CCCI_CCIF_AP,
	MT6899_CCCI_CCIF_MD,
	MT6899_CCCI_DPMAIF,
	MT6899_CCCI_NR_WINDOWS,
};

/* Pinned inventory (mt6899-modem.dtsi); dpmaif size unknown. */
#define MTK_CCCI_DIAG_MD_BASE		0x0d180000ULL
#define MTK_CCCI_DIAG_MD_SIZE		0x2000ULL
#define MTK_CCCI_DIAG_CCIF_AP_BASE	0x10209000ULL
#define MTK_CCCI_DIAG_CCIF_MD_BASE	0x1020a000ULL
#define MTK_CCCI_DIAG_CCIF_SIZE		0x1000ULL
#define MTK_CCCI_DIAG_DPMAIF_BASE	0x10014000ULL
#define MTK_CCCI_DIAG_SRAM_SIZE		512U
#define MTK_CCCI_DIAG_CCIF_IRQ_AP	878U
#define MTK_CCCI_DIAG_CCIF_IRQ_MD	879U
/* Full <type spi trigger> triplet is identity, not just
 * the SPI number: GIC_SPI (0), IRQ_TYPE_LEVEL_HIGH (4),
 * as in mt6899-modem.dtsi.  A PPI/edge rewrite keeping
 * 878/879 must refuse, not inherit a future provider.
 */
#define MTK_CCCI_DIAG_IRQ_GIC_SPI	0U
#define MTK_CCCI_DIAG_IRQ_LEVEL_HIGH	4U
#define MTK_CCCI_DIAG_MAX_RES		2U
/*
 * Present-but-malformed interrupts: exceeds every stage's
 * exact IRQ count, so the gate refuses it as resources.
 */
#define MTK_CCCI_DIAG_IRQS_MALFORMED	(MTK_CCCI_DIAG_MAX_RES + 1U)

struct mtk_ccci_diag_res {
	u64 start;
	u64 size;
	bool is_mem;
};

/*
 * Snapshot of DT/platform descriptors only.  Filling it must
 * never map MMIO, request an IRQ or enable a provider; the
 * gate compares it against the pinned inventory above.
 */
struct mtk_ccci_diag_snapshot {
	int stage;
	bool compat_ok;
	bool available;
	bool clocks_present;
	bool power_domains_present;
	u32 num_res;
	struct mtk_ccci_diag_res res[MTK_CCCI_DIAG_MAX_RES];
	u32 num_irqs;
	u32 irq[MTK_CCCI_DIAG_MAX_RES];
	u32 irq_type[MTK_CCCI_DIAG_MAX_RES];
	u32 irq_trigger[MTK_CCCI_DIAG_MAX_RES];
	bool sram_present;
	u32 sram_size;
};

/*
 * interrupts cells are <GIC_SPI spi type> triplets.  A
 * present property whose cell count is not a positive
 * multiple of 3 must not truncate (7 cells -> 2 IRQs,
 * 1 cell -> 0) into a pinned identity: report the
 * malformed sentinel instead.  Absent stays 0 (mddriver).
 */
static inline u32
mtk_ccci_diag_num_irqs(bool present, int cells)
{
	if (!present)
		return 0;
	if (cells <= 0 || cells % 3)
		return MTK_CCCI_DIAG_IRQS_MALFORMED;
	return (u32)cells / 3U;
}

enum mtk_ccci_diag_verdict {
	MTK_CCCI_DIAG_REFUSE_IDENTITY = 0,
	MTK_CCCI_DIAG_REFUSE_DISABLED,
	MTK_CCCI_DIAG_REFUSE_RESOURCES,
	MTK_CCCI_DIAG_REFUSE_PROVIDERS,
	/* Identity+resources+providers pinned; still not a
	 * bind permission: probe() refuses -ENODEV regardless.
	 */
	MTK_CCCI_DIAG_ONLY_OK,
};

static inline bool
mtk_ccci_diag_res_is(const struct mtk_ccci_diag_snapshot *s,
		     u32 idx, u64 base, u64 size)
{
	return idx < MTK_CCCI_DIAG_MAX_RES && s->res[idx].is_mem &&
		s->res[idx].start == base && s->res[idx].size == size;
}

static inline enum mtk_ccci_diag_verdict
mtk_ccci_diag_gate(const struct mtk_ccci_diag_snapshot *s)
{
	if (!s || s->stage < 0 || s->stage >= MTK_CCCI_NR_STAGES ||
	    !s->compat_ok)
		return MTK_CCCI_DIAG_REFUSE_IDENTITY;
	if (!s->available)
		return MTK_CCCI_DIAG_REFUSE_DISABLED;

	switch (s->stage) {
	case MTK_CCCI_STAGE_CCIF:
		if (s->num_res != 2 || s->num_irqs != 2 ||
		    !mtk_ccci_diag_res_is(s, 0,
					  MTK_CCCI_DIAG_CCIF_AP_BASE,
					  MTK_CCCI_DIAG_CCIF_SIZE) ||
		    !mtk_ccci_diag_res_is(s, 1,
					  MTK_CCCI_DIAG_CCIF_MD_BASE,
					  MTK_CCCI_DIAG_CCIF_SIZE) ||
		    s->irq[0] != MTK_CCCI_DIAG_CCIF_IRQ_AP ||
		    s->irq[1] != MTK_CCCI_DIAG_CCIF_IRQ_MD ||
		    s->irq_type[0] != MTK_CCCI_DIAG_IRQ_GIC_SPI ||
		    s->irq_type[1] != MTK_CCCI_DIAG_IRQ_GIC_SPI ||
		    s->irq_trigger[0] !=
			    MTK_CCCI_DIAG_IRQ_LEVEL_HIGH ||
		    s->irq_trigger[1] !=
			    MTK_CCCI_DIAG_IRQ_LEVEL_HIGH ||
		    !s->sram_present ||
		    s->sram_size != MTK_CCCI_DIAG_SRAM_SIZE)
			return MTK_CCCI_DIAG_REFUSE_RESOURCES;
		break;
	case MTK_CCCI_STAGE_MDDRIVER:
		if (s->num_res != 1 || s->num_irqs != 0 ||
		    !mtk_ccci_diag_res_is(s, 0, MTK_CCCI_DIAG_MD_BASE,
					  MTK_CCCI_DIAG_MD_SIZE) ||
		    s->sram_present)
			return MTK_CCCI_DIAG_REFUSE_RESOURCES;
		break;
	default:
		/* DPMAIF window size is unknown (0, not invented),
		 * so its identity can never be complete today.
		 */
		return MTK_CCCI_DIAG_REFUSE_RESOURCES;
	}

	/* The disabled-only binding has neither property, so
	 * this is where every real node stops today.
	 */
	if (!s->clocks_present || !s->power_domains_present)
		return MTK_CCCI_DIAG_REFUSE_PROVIDERS;
	return MTK_CCCI_DIAG_ONLY_OK;
}

/*
 * Read-only diagnostic state parser.  Grammar is exact and
 * bounded, e.g. "md_state=0 ccci_read_fail_milli=1000\n"
 * (1000 milli = the ~1/s read failure seen on 6.6).  It
 * classifies a caller-supplied sample; it reads no hardware
 * and its verdict authorises no modem action.
 */
#define MTK_CCCI_DIAG_MAX_INPUT		64U
#define MTK_CCCI_DIAG_MAX_MD_STATE	255U
#define MTK_CCCI_DIAG_MAX_FAIL_MILLI	1000000U
#define MTK_CCCI_DIAG_STORM_MILLI	5000U

enum mtk_ccci_md_class {
	MTK_CCCI_MD_UNKNOWN = 0,
	MTK_CCCI_MD_OFF,
	MTK_CCCI_MD_OFF_READ_FAIL,
	MTK_CCCI_MD_READ_FAIL_STORM,
	MTK_CCCI_MD_STATE_NONZERO_DIAG,
};

struct mtk_ccci_md_diag {
	u32 md_state;
	u32 read_fail_milli;
	enum mtk_ccci_md_class class;
};

static inline bool
mtk_ccci_diag_prefix(const char *buf, size_t len, size_t *pos,
		     const char *prefix)
{
	size_t i = 0;

	while (prefix[i]) {
		if (*pos + i >= len || buf[*pos + i] != prefix[i])
			return false;
		i++;
	}
	*pos += i;
	return true;
}

static inline bool
mtk_ccci_diag_u32(const char *buf, size_t len, size_t *pos,
		  u32 max, u32 *out)
{
	u32 val = 0;
	bool any = false;

	while (*pos < len && buf[*pos] >= '0' && buf[*pos] <= '9') {
		u32 digit = (u32)(buf[*pos] - '0');

		if (val > (max - digit) / 10U)
			return false;
		val = val * 10U + digit;
		any = true;
		(*pos)++;
	}
	if (!any)
		return false;
	*out = val;
	return true;
}

static inline int
mtk_ccci_diag_parse_md_state(const char *buf, size_t len,
			     struct mtk_ccci_md_diag *out)
{
	struct mtk_ccci_md_diag diag;
	size_t pos = 0;

	if (!buf || !out || len == 0)
		return -EINVAL;
	if (len > MTK_CCCI_DIAG_MAX_INPUT)
		return -E2BIG;
	if (!mtk_ccci_diag_prefix(buf, len, &pos, "md_state=") ||
	    !mtk_ccci_diag_u32(buf, len, &pos,
			       MTK_CCCI_DIAG_MAX_MD_STATE,
			       &diag.md_state) ||
	    !mtk_ccci_diag_prefix(buf, len, &pos,
				  " ccci_read_fail_milli=") ||
	    !mtk_ccci_diag_u32(buf, len, &pos,
			       MTK_CCCI_DIAG_MAX_FAIL_MILLI,
			       &diag.read_fail_milli))
		return -EINVAL;
	if (pos < len && buf[pos] == '\n')
		pos++;
	if (pos != len)
		return -EINVAL;

	if (diag.read_fail_milli >= MTK_CCCI_DIAG_STORM_MILLI)
		diag.class = MTK_CCCI_MD_READ_FAIL_STORM;
	else if (diag.md_state == 0 && diag.read_fail_milli == 0)
		diag.class = MTK_CCCI_MD_OFF;
	else if (diag.md_state == 0)
		diag.class = MTK_CCCI_MD_OFF_READ_FAIL;
	else
		diag.class = MTK_CCCI_MD_STATE_NONZERO_DIAG;
	*out = diag;
	return 0;
}

/*
 * Every modem action is -EPERM by construction: no boot, no
 * reset, no CCCI write exists to call, for any argument
 * (including NULL/zero length).  Arming any of these needs
 * measured providers, a measured HS1 handshake and explicit
 * OK from Deivison, as a new reviewed change.
 */
static inline int mtk_ccci_diag_boot(void)
{
	return -EPERM;
}

static inline int mtk_ccci_diag_reset(void)
{
	return -EPERM;
}

static inline int mtk_ccci_diag_write(const void *buf, size_t len)
{
	(void)buf;
	(void)len;
	return -EPERM;
}

struct mtk_ccci_diag_ops {
	int (*boot)(void);
	int (*reset)(void);
	int (*write)(const void *buf, size_t len);
};

#endif /* MTK_CCCI_MT6899_H */
