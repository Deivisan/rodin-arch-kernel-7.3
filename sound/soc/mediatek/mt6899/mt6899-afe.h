/* SPDX-License-Identifier: GPL-2.0 */
/*
 * MediaTek MT6899 AFE (rodin) -- driver data, fail-closed skeleton.
 *
 * NAO-FLASHABLE, HW=0.  Facts below are only what the 7.3 tree
 * itself describes (arch/arm64/boot/dts/mediatek/mt6899.dtsi):
 * afe: mt6899-afe-pcm@11050000, compatible
 * "mediatek,mt6899-sound", reg 0x11050000/0x10000, GIC_SPI 701,
 * status = "disabled", with the vendor afe_clk syscon nested at
 * the same base; audio-sram@11060000, btcvsd, the board sound
 * node (mediatek,platform = <&afe>, mediatek,ipm = <1>) and
 * snd-audio-dsp are likewise disabled, at SoC and board level.
 * There are zero dai-link nodes/properties anywhere in the DTS.
 *
 * HARD RULE: no DL0 playback and no FS19xx speaker amp -- that
 * path dropped the unit on 6.6 and stays forbidden until
 * Deivison re-authorises it by name.  This header therefore
 * claims no register offset, no clock/reset/power-domain/
 * pinctrl/DMA provider, no ETDm/I2S format and no routing:
 * none is described in the 7.3 DTS, and inventing one would
 * half-arm a path that must stay off.
 *
 * The probe guard refuses unconditionally.  Turning this into
 * a real ASoC driver is a new, reviewed change that must, at
 * minimum: describe and prove the providers from vendor
 * source, prove the register map, HW-validate on rodin with
 * the forbidden path still excluded, and get Deivison's
 * explicit OK.  Flipping a boolean here, or adding the missing
 * DTS properties alone, is deliberately NOT sufficient.
 */
#ifndef MT6899_AFE_H
#define MT6899_AFE_H

#ifdef __KERNEL__
#include <linux/errno.h>
#include <linux/types.h>
#else
#include <errno.h>
#include <stdbool.h>
#include <stddef.h>
#endif

struct mt6899_afe_data {
	/* Compatible of the single AFE node in mt6899.dtsi. */
	const char *compatible;
	/* Reg windows described in DTS (addresses stay in DTS). */
	unsigned int num_reg_windows;
	/* Links described in DTS: zero, by hard rule. */
	unsigned int num_links;
	/* No AFE register access has been HW-validated on rodin. */
	bool hw_validated;
	/* Clock/power/DMA/pinctrl providers are not described. */
	bool providers_described;
	/* Any link/routing surface is forbidden by this skeleton. */
	bool links_allowed;
	/* Speaker-amp actuation is never authorised here. */
	bool amp_allowed;
};

static const struct mt6899_afe_data mt6899_afe_data = {
	.compatible = "mediatek,mt6899-sound",
	.num_reg_windows = 1,
	.num_links = 0,
	.hw_validated = false,
	.providers_described = false,
	.links_allowed = false,
	.amp_allowed = false,
};

/*
 * Presence flags observed by probe() from the device tree only
 * (property existence; no provider is acquired and no hardware
 * is touched).  They document the gates; they cannot open them.
 */
struct mt6899_afe_dt_presence {
	bool has_clocks;
	bool has_power_domains;
	bool has_dmas;
	bool has_pinctrl;
};

/*
 * Fail-closed probe guard: always -ENODEV.
 *
 * Without proven providers and a proven register map there is
 * no honest ASoC component to register, so refusal is the only
 * outcome.  The final unconditional refusal documents that even
 * complete-looking DTS properties do not turn this file into an
 * audio driver: there is no code path from here to any register
 * access, clock enable, IRQ request, PCM or link registration.
 */
static inline int
mt6899_afe_probe_guard(const struct mt6899_afe_data *data,
		       const struct mt6899_afe_dt_presence *dt)
{
	if (!data || !dt)
		return -ENODEV;
	if (!data->hw_validated || !data->providers_described ||
	    data->links_allowed || data->amp_allowed ||
	    data->num_links != 0)
		return -ENODEV;
	if (!dt->has_clocks || !dt->has_power_domains ||
	    !dt->has_dmas || !dt->has_pinctrl)
		return -ENODEV;

	/* No proven register map or routing: still refuse. */
	return -ENODEV;
}

#endif /* MT6899_AFE_H */
