// SPDX-License-Identifier: GPL-2.0
/*
 * UFS host skeleton for MediaTek MT6899 (POCO X7 Pro / rodin), kernel 7.3.
 *
 * FAIL-CLOSED BY DESIGN -- HW=0 NAO-FLASHABLE.
 * UFS is the maximum-risk device on this platform (boot/storage), so
 * this skeleton deliberately does NOT:
 *   - map MMIO or touch any register,
 *   - allocate/register a SCSI/UFS host,
 *   - issue, queue or translate any command,
 *   - acquire or enable any clock, PHY, reset or supply,
 *   - expose any write/format/erase path.
 * Probe exists only so the compatible string is claimed in-tree and
 * auditable; it always fails via the gate. Before failing it does
 * a read-only DT audit (property presence/shape only, nothing is
 * acquired or enabled) and logs the missing-requirements mask
 * from ufs-mt6899-gate.h, so the enablement blockers -- disabled
 * node, undescribed clocks/resets, unported PHY/clock/reset/
 * supply providers -- are visible in one number. The claimed
 * string must be the ufshci node's own compatible
 * (mediatek,mt6899-ufshci, as in mt6899-storage.dtsi, the binding
 * and patches/rodin/0015): claiming a look-alike string that no
 * node carries left the node unclaimed by this skeleton, so only
 * the real ufs-mediatek driver could ever bind it. The node stays
 * status = "disabled", so this probe still never runs on
 * hardware. Enabling real hardware requires a separate,
 * explicitly reviewed change that removes the gate -- it cannot
 * happen by flipping a flag here (see ufs-mt6899-gate.h, which
 * #errors if the locks are flipped), nor by describing every
 * provider in DT: a complete context still returns -ENODEV.
 */
#include <linux/module.h>
#include <linux/platform_device.h>
#include <linux/of.h>
#include <linux/string.h>
#include <linux/types.h>

#include "ufs-mt6899-gate.h"

static int ufs_mt6899_probe(struct platform_device *pdev)
{
	struct device_node *node = pdev->dev.of_node;
	const char *phy_name = NULL;
	u32 reg[4] = { };
	u32 irqs[27] = { };
	unsigned int i;
	/*
	 * Providers are not ported to 7.3, so every *_validated
	 * flag stays false by construction; DT presence alone
	 * never counts as a validated provider.
	 */
	struct ufs_mt6899_probe_ctx ctx = { };

	if (node) {
		ctx.node_available = of_device_is_available(node);
		ctx.reg_cells =
			of_property_count_u32_elems(node, "reg");
		ctx.irq_cells =
			of_property_count_u32_elems(node, "interrupts");
		/*
		 * Decode the exact values the gate demands, still
		 * read-only DT: a nonzero high reg cell or an IRQ
		 * triplet that is not <0 spi 4> (GIC_SPI, level
		 * high) leaves the 0 sentinel, which never matches
		 * the binding. Nothing is mapped or acquired.
		 */
		if (!of_property_read_u32_array(node, "reg", reg, 4) &&
		    !reg[0] && !reg[2]) {
			ctx.reg_addr = reg[1];
			ctx.reg_size = reg[3];
		}
		if (!of_property_read_u32_array(node, "interrupts",
						irqs, 27)) {
			for (i = 0; i < 9; i++) {
				if (!irqs[3 * i] && irqs[3 * i + 2] == 4)
					ctx.irq_spis[i] = irqs[3 * i + 1];
			}
		}
		ctx.clock_names =
			of_property_count_strings(node, "clock-names");
		ctx.has_phys = of_property_present(node, "phys");
		ctx.phy_name_ok =
			!of_property_read_string(node, "phy-names",
						 &phy_name) &&
			phy_name && !strcmp(phy_name, "ufsphy");
		ctx.has_clocks = of_property_present(node, "clocks");
		ctx.has_resets = of_property_present(node, "resets");
	}
	dev_info(&pdev->dev,
		 "ufs-mt6899: fail-closed skeleton, device disabled (HW=0), missing=0x%x\n",
		 ufs_mt6899_validate_probe_ctx(&ctx));
	return ufs_mt6899_probe_gate_ctx(&ctx);
}

static const struct of_device_id ufs_mt6899_of_match[] = {
	{ .compatible = "mediatek,mt6899-ufshci" },
	{ }
};
MODULE_DEVICE_TABLE(of, ufs_mt6899_of_match);

static struct platform_driver ufs_mt6899_driver = {
	.probe = ufs_mt6899_probe,
	.driver = {
		.name = "ufs-mt6899",
		.of_match_table = ufs_mt6899_of_match,
	},
};
module_platform_driver(ufs_mt6899_driver);

MODULE_DESCRIPTION("UFS MT6899 fail-closed skeleton (disabled, HW=0)");
MODULE_LICENSE("GPL");
