/* SPDX-License-Identifier: (GPL-2.0 OR MIT) */
/*
 * MT6899 display clock ids (mmsys0/mmsys1/ovlsys_config).
 *
 * Source: consumer clock specifiers in the vendor-derived
 * series patches 0119 (providers, DT vivo HH97), 0120
 * (mutex/ovl/dsc) and 0121 (dsi engine/digital) of the
 * consolidado repo. Only ids actually consumed there are
 * listed; the vendor gate table (gate names, register
 * offsets, parents, total clock count) is NOT in the
 * consolidado corpus, so no *_NR_CLK, gate name or offset
 * is invented here. Macro names are derived from the
 * consuming node/clock-name, not vendor gate names.
 * Do not renumber: ids are the DT ABI of 0120/0121.
 */
#ifndef _DT_BINDINGS_CLOCK_MT6899_MMSYS_H
#define _DT_BINDINGS_CLOCK_MT6899_MMSYS_H

/* mediatek,mt6899-mmsys0 @ 0x14000000 (dispsys_config_clk) */
#define CLK_MMSYS0_DISP_MUTEX		3

/* mediatek,mt6899-mmsys1 @ 0x14200000 (dispsys1_config_clk) */
#define CLK_MMSYS1_DISP_MUTEX		3
#define CLK_MMSYS1_DISP_DSC		21
#define CLK_MMSYS1_DSI_ENGINE		29
#define CLK_MMSYS1_DSI_DIGITAL		53

/* mediatek,mt6899-ovlsys_config @ 0x14400000 (ovlsys_config_clk) */
#define CLK_OVLSYS_DISP_MUTEX		7
#define CLK_OVLSYS_DISP_OVL		9

#endif /* _DT_BINDINGS_CLOCK_MT6899_MMSYS_H */
