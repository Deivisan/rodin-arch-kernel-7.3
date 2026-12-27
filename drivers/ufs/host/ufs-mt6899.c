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
 *   - expose any write/format/erase path.
 * Probe exists only so the compatible string is claimed in-tree and
 * auditable; it always returns -ENODEV via the gate. The claimed
 * string must be the ufshci node's own compatible
 * (mediatek,mt6899-ufshci, as in mt6899-storage.dtsi, the binding
 * and patches/rodin/0015): claiming a look-alike string that no
 * node carries left the node unclaimed by this skeleton, so only
 * the real ufs-mediatek driver could ever bind it. The node stays
 * status = "disabled", so this probe still never runs on
 * hardware. Enabling real
 * hardware requires a separate, explicitly reviewed change that
 * removes the gate -- it cannot happen by flipping a flag here
 * (see ufs-mt6899-gate.h, which #errors if the locks are flipped).
 */
#include <linux/module.h>
#include <linux/platform_device.h>
#include <linux/of.h>

#include "ufs-mt6899-gate.h"

static int ufs_mt6899_probe(struct platform_device *pdev)
{
	dev_info(&pdev->dev,
		 "ufs-mt6899: fail-closed skeleton, device disabled (HW=0)\n");
	return ufs_mt6899_probe_gate(); /* always -ENODEV */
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
