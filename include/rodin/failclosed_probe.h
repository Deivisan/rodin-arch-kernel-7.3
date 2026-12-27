/* SPDX-License-Identifier: GPL-2.0 */
#ifndef RODIN_FAILCLOSED_PROBE_H
#define RODIN_FAILCLOSED_PROBE_H

/*
 * Decisao de probe fail-closed (rodin/MT6899, kernel 7.3, lane 09).
 *
 * Nao existe provider/clk/phy implementado nem caminho de acesso a
 * hardware revisado nesta lane. Por isso a decisao e sempre -ENODEV:
 * no desabilitado, gate ausente ou mesmo todos os gates presentes
 * (sem implementacao real por tras deles) nao autoriza probe.
 * HW=0, NAO-FLASHABLE. Um caminho real exige lane propria revisada.
 */
#ifdef __KERNEL__
#include <linux/errno.h>
#include <linux/types.h>
#else
#include <errno.h>
#include <stdbool.h>
#endif

static inline int rodin_sensors_probe_decide(bool enabled,
					     bool has_provider,
					     bool has_clk)
{
	(void)enabled;
	(void)has_provider;
	(void)has_clk;
	return -ENODEV;
}

static inline int rodin_usb_probe_decide(bool enabled, bool has_clk,
					 bool has_phy)
{
	(void)enabled;
	(void)has_clk;
	(void)has_phy;
	return -ENODEV;
}

#endif /* RODIN_FAILCLOSED_PROBE_H */
