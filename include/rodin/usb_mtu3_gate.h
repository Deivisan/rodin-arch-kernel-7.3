/* SPDX-License-Identifier: GPL-2.0 */
#ifndef RODIN_USB_MTU3_GATE_H
#define RODIN_USB_MTU3_GATE_H

/*
 * Ordem de dependencia USB rodin/MT6899 (kernel 7.3, lane 07):
 *   1. xsphy/tphy  (clocks+ref, power-domains, vusb33-supply)
 *   2. MTU3        (clocks, phys, power-domains, vbus-supply,
 *                   usb-role-switch) -- gadget/OTG
 *   3. mtk-xhci    (clocks, phys, power-domains) -- host, filho
 *                   do ssusb/MTU3 no DTS
 *   4. implementacao provada (tuning/sequencia com fonte + HW)
 *
 * USB do rodin e MTU3 + mtk-xhci + xsphy, nunca DWC3: um no
 * estrangeiro (foreign_controller) e recusado antes de tudo.
 * Funcoes puras, sem efeito colateral e host-testaveis: a etapa
 * diz ONDE a cadeia parou, a decisao nunca retorna 0 nesta lane
 * (sem implementacao provada, provider presente nao autoriza
 * probe/MMIO/IRQ/DMA/VBUS/role). HW=0, NAO-FLASHABLE.
 */
#ifdef __KERNEL__
#include <linux/bits.h>
#include <linux/errno.h>
#include <linux/types.h>
#else
#include <errno.h>
#include <stdbool.h>
#include <stdint.h>
/* Tipo kernel no host (u32: 4 bytes). */
typedef unsigned int u32;
#ifndef BIT
#define BIT(nr) (1UL << (nr))
#endif
#ifndef EPROBE_DEFER
#define EPROBE_DEFER 517
#endif
#endif

enum rodin_usb_stage {
	RODIN_USB_STAGE_DISABLED = 0,
	RODIN_USB_STAGE_WAIT_XSPHY,
	RODIN_USB_STAGE_WAIT_MTU3,
	RODIN_USB_STAGE_WAIT_XHCI,
	RODIN_USB_STAGE_WAIT_IMPL,
};

#define RODIN_USB_DEP_XSPHY_CLOCKS	BIT(0)
#define RODIN_USB_DEP_XSPHY_REF_NAME	BIT(1)
#define RODIN_USB_DEP_XSPHY_POWER	BIT(2)
#define RODIN_USB_DEP_XSPHY_VUSB33	BIT(3)
#define RODIN_USB_DEP_MTU3_CLOCKS	BIT(4)
#define RODIN_USB_DEP_MTU3_PHYS		BIT(5)
#define RODIN_USB_DEP_MTU3_POWER	BIT(6)
#define RODIN_USB_DEP_MTU3_VBUS		BIT(7)
#define RODIN_USB_DEP_MTU3_ROLE		BIT(8)
#define RODIN_USB_DEP_XHCI_CLOCKS	BIT(9)
#define RODIN_USB_DEP_XHCI_PHYS		BIT(10)
#define RODIN_USB_DEP_XHCI_POWER	BIT(11)

#define RODIN_USB_REQ_XSPHY					\
	(RODIN_USB_DEP_XSPHY_CLOCKS | RODIN_USB_DEP_XSPHY_REF_NAME | \
	 RODIN_USB_DEP_XSPHY_POWER | RODIN_USB_DEP_XSPHY_VUSB33)
#define RODIN_USB_REQ_MTU3					\
	(RODIN_USB_DEP_MTU3_CLOCKS | RODIN_USB_DEP_MTU3_PHYS |	\
	 RODIN_USB_DEP_MTU3_POWER | RODIN_USB_DEP_MTU3_VBUS |	\
	 RODIN_USB_DEP_MTU3_ROLE)
#define RODIN_USB_REQ_XHCI					\
	(RODIN_USB_DEP_XHCI_CLOCKS | RODIN_USB_DEP_XHCI_PHYS |	\
	 RODIN_USB_DEP_XHCI_POWER)
#define RODIN_USB_REQ_ALL					\
	(RODIN_USB_REQ_XSPHY | RODIN_USB_REQ_MTU3 | RODIN_USB_REQ_XHCI)

/* Etapa onde a cadeia para; ordem fixa xsphy -> mtu3 -> xhci. */
static inline enum rodin_usb_stage
rodin_usb_stage_of(bool enabled, bool foreign_controller, u32 present)
{
	/* Bit fora do pin = forma DT inventada: recusa dura
	 * (-ENODEV), nunca DEFER aguardando provider inventado.
	 */
	if (!enabled || foreign_controller ||
	    (present & ~RODIN_USB_REQ_ALL))
		return RODIN_USB_STAGE_DISABLED;
	if ((present & RODIN_USB_REQ_XSPHY) != RODIN_USB_REQ_XSPHY)
		return RODIN_USB_STAGE_WAIT_XSPHY;
	if ((present & RODIN_USB_REQ_MTU3) != RODIN_USB_REQ_MTU3)
		return RODIN_USB_STAGE_WAIT_MTU3;
	if ((present & RODIN_USB_REQ_XHCI) != RODIN_USB_REQ_XHCI)
		return RODIN_USB_STAGE_WAIT_XHCI;
	return RODIN_USB_STAGE_WAIT_IMPL;
}

/* Bits faltantes so da etapa atual (0 em DISABLED/WAIT_IMPL). */
static inline u32 rodin_usb_missing_of(bool enabled,
				       bool foreign_controller, u32 present)
{
	switch (rodin_usb_stage_of(enabled, foreign_controller, present)) {
	case RODIN_USB_STAGE_WAIT_XSPHY:
		return RODIN_USB_REQ_XSPHY & ~present;
	case RODIN_USB_STAGE_WAIT_MTU3:
		return RODIN_USB_REQ_MTU3 & ~present;
	case RODIN_USB_STAGE_WAIT_XHCI:
		return RODIN_USB_REQ_XHCI & ~present;
	default:
		return 0;
	}
}

/*
 * Decisao fail-closed: disabled/estrangeiro/sem implementacao
 * provada = -ENODEV; provider faltante em no okay = -EPROBE_DEFER
 * (aguarda a etapa anterior, nunca sonda meio-alimentado).
 * Nunca 0: ligar exige lane propria com fonte + prova de HW.
 */
static inline int rodin_usb_mtu3_decide(bool enabled,
					bool foreign_controller, u32 present)
{
	switch (rodin_usb_stage_of(enabled, foreign_controller, present)) {
	case RODIN_USB_STAGE_WAIT_XSPHY:
	case RODIN_USB_STAGE_WAIT_MTU3:
	case RODIN_USB_STAGE_WAIT_XHCI:
		return -EPROBE_DEFER;
	default:
		return -ENODEV;
	}
}

#endif /* RODIN_USB_MTU3_GATE_H */
