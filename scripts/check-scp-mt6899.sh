#!/bin/sh
# Fail-closed checker for the MT6899 SCP driver-data lane.
set -eu
root="${1:-.}"
c="$root/drivers/remoteproc/mtk_scp_mt6899.c"
h="$root/drivers/remoteproc/mtk_scp_mt6899.h"
cfg="$root/arch/arm64/configs/rodin-73-scp-driver.config"
for f in "$c" "$h" "$cfg"; do
	[ -f "$f" ] || { echo "missing $f" >&2; exit 1; }
done
# No hardware access, firmware load or IPI may sneak in.
if grep -v '^[[:space:]]*\*' "$c" | sed 's:/\*.*::; s://.*::' | grep -Eq 'writel|readl|ioremap|request_firmware|scp_ipi|reset_control|clk_prepare|pm_runtime'; then
	echo "hardware/firmware access in fail-closed driver" >&2; exit 1
fi
grep -q 'mediatek,mt6899-scp' "$c" || { echo "compatible drift" >&2; exit 1; }
grep -q '\-ENODEV' "$c" || { echo "probe must refuse" >&2; exit 1; }
grep -q 'MT6899_SCP_NUM_IRQS.*7U' "$h" || { echo "irq count drift" >&2; exit 1; }
grep -q 'MT6899_SCP_NUM_MBOX.*5U' "$h" || { echo "mbox count drift" >&2; exit 1; }
grep -q '^CONFIG_MTK_SCP_MT6899=m$' "$cfg" || { echo "config must be =m" >&2; exit 1; }
if grep -q '^CONFIG_MTK_SCP_MT6899=y$' "$cfg"; then
	echo "never built-in before tinysys port" >&2; exit 1
fi
echo "check-scp-mt6899: PASS"
