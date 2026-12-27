/* SPDX-License-Identifier: GPL-2.0-or-later */
/*
 * MediaTek MT6375 charger PMIC (rodin/MT6899) -- contrato fail-closed.
 *
 * NAO-FLASHABLE, HW=0.  Este header e logica pura (kernel + host test):
 * valida o contrato descrito em mt6899-charger-battery.dtsi e no
 * binding mediatek,mt6375.yaml e NUNCA autoriza atuacao.  Nao ha
 * mapa de registradores provado, IRQ, supply, monitored-battery nem
 * provider de i2c5 medido; sem isso, carregar bateria e escrever
 * corrente/CV/OTG/PD as cegas.  Contrato perfeito tambem recusa
 * (-ENODEV terminal, sem defer: sem retry/storm de probe).
 */
#ifndef MT6375_RODIN_H
#define MT6375_RODIN_H

#ifdef __KERNEL__
#include <linux/types.h>
#else
#include <stdbool.h>
#include <stdint.h>
typedef unsigned int u32;
#endif

/* Endereco vendor-verbatim: pmic@34 em i2c5 (I2C, nao SPMI). */
#define MT6375_RODIN_I2C_ADDR		0x34U

/* Codigos espelham errno do kernel p/ o host test nao inventar outro. */
#define MT6375_RODIN_EINVAL		22
#define MT6375_RODIN_ENODEV		19

/*
 * Fatos extraidos do DT pelo driver.  Qualquer propriedade fora do
 * binding (unevaluatedProperties: false) chega aqui como flag e
 * reprova: IRQ/supply/monitored-battery/pinctrl nao descritos nao
 * podem aparecer por flip parcial do DTS.
 */
struct mt6375_rodin_contract {
	u32 addr;
	bool has_charger_child;		/* mediatek,mt6375-chg */
	bool has_gauge_child;		/* mediatek,mt6375-gauge */
	bool has_interrupts;
	bool has_supply;		/* qualquer *-supply */
	bool has_monitored_battery;
	bool has_pinctrl;
	bool has_extra_property;	/* fora de compatible/reg/status */
	/*
	 * Filho fora do contrato: terceiro filho, charger/gauge
	 * duplicado, compatible com fallback, status != "disabled"
	 * ou qualquer propriedade alem de compatible/status no
	 * filho.  Sem isto so a presenca do compatible era
	 * conferida e um filho "okay" com supply/IRQ validava 0.
	 */
	bool has_child_violation;
};

/*
 * Retorna 0 so se o contrato bate exatamente com o DTS/binding
 * atuais; mesmo assim o probe recusa (ver mt6375_rodin_probe_gate).
 * Endereco errado/propriedade proibida: -EINVAL (DT mentindo).
 * Filho faltando: -ENODEV (contrato incompleto, nao e este chip).
 */
static inline int
mt6375_rodin_validate(const struct mt6375_rodin_contract *c)
{
	if (!c)
		return -MT6375_RODIN_EINVAL;
	if (c->addr != MT6375_RODIN_I2C_ADDR)
		return -MT6375_RODIN_EINVAL;
	if (c->has_interrupts || c->has_supply ||
	    c->has_monitored_battery || c->has_pinctrl ||
	    c->has_extra_property || c->has_child_violation)
		return -MT6375_RODIN_EINVAL;
	if (!c->has_charger_child || !c->has_gauge_child)
		return -MT6375_RODIN_ENODEV;
	return 0;
}

/*
 * Gate final do probe: incondicional nesta lane.  Nao recebe flag
 * de "provider provado" de proposito -- quem um dia provar i2c5 +
 * IRQ + supplies + mapa de registradores em HW escreve driver de
 * verdade e apaga este gate em patch revisado, com OK do Deivison.
 * Ate la, nenhum caminho (DT okay, modulo forcado, filho solto)
 * liga o charger.
 */
static inline int mt6375_rodin_probe_gate(void)
{
	return -MT6375_RODIN_ENODEV;
}

#endif /* MT6375_RODIN_H */
