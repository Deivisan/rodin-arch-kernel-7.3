/* SPDX-License-Identifier: GPL-2.0 */
#ifndef RODIN_USB_ROLE_GATE_H
#define RODIN_USB_ROLE_GATE_H

/*
 * Gate role/VBUS do USB rodin/MT6899 (MTU3 + mtk-xhci, lane 24).
 *
 * Controller nao assume host/device, nao liga VBUS e nao registra
 * gadget sem provider provado de clk, phy, vbus/regulator,
 * role-switch (Type-C/extcon) e power-domain. Nenhum provider
 * esta portado/provado no 7.3: a decisao e sempre -ENODEV, antes
 * de qualquer ioremap/IRQ/DMA/MMIO. HW=0, NAO-FLASHABLE, teto
 * parcial de usb:driver/build, sem credito novo. Um caminho real
 * exige lane propria revisada (PHY=lane 25, Type-C=lane 26).
 */
#ifdef __KERNEL__
#include <linux/errno.h>
#include <linux/types.h>
#else
#include <errno.h>
#include <stdbool.h>
#endif

static inline int rodin_usb_role_decide(bool enabled, bool has_clk,
					bool has_phy, bool has_vbus,
					bool has_role, bool has_power)
{
	(void)enabled;
	(void)has_clk;
	(void)has_phy;
	(void)has_vbus;
	(void)has_role;
	(void)has_power;
	return -ENODEV;
}

#endif /* RODIN_USB_ROLE_GATE_H */
