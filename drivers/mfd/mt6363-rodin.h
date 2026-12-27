/* SPDX-License-Identifier: GPL-2.0-or-later */
/*
 * MediaTek MT6363 main PMIC (SPMI USID 4) -- contrato fail-closed
 * rodin/MT6899, Linux 7.3.  NAO-FLASHABLE, HW=0, zero atuacao.
 *
 * Delta desta lane: o DTS (36 rails disabled), o binding MFD, a
 * topologia SPMI, os consumidores e o gate do charger ja existiam,
 * mas nao havia driver MFD/regulator nenhum -- MFD_MT6363 e
 * REGULATOR_MT6363 eram so pins "not set" sem simbolo/objeto por
 * tras.  Este header e a logica pura (kernel + host test) do
 * esqueleto: valida o contrato do fragmento mt6899-mt6363.dtsi e
 * a faixa de tensao vendor de cada rail, e NUNCA autoriza probe
 * nem enable.  Sem mapa de registradores SPMI provado, sem IRQ
 * domain medido e sem consumidor validado em HW, ligar rail e
 * atuar as cegas no PMIC principal (vemc/vio18 alimentam UFS).
 */
#ifndef MT6363_RODIN_H
#define MT6363_RODIN_H

#ifdef __KERNEL__
#include <linux/types.h>
#else
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
typedef uint32_t u32;
#endif

/* Fatos vendor-verbatim do fragmento (checker cruza com o DTS). */
#define MT6363_RODIN_USID		4U
#define MT6363_RODIN_REG_SECOND_CELL	0U
#define MT6363_RODIN_IRQ_PERIPHERAL	0U
#define MT6363_RODIN_IRQ_FLAGS		4U /* LEVEL_HIGH, dominio 3 celulas */
#define MT6363_RODIN_REGULATORS_REG	0x30U
#define MT6363_RODIN_RAIL_COUNT		36U

/* Codigos espelham errno do kernel p/ o host test nao inventar outro. */
#define MT6363_RODIN_EINVAL		22
#define MT6363_RODIN_ENODEV		19
#define MT6363_RODIN_ERANGE		34
#define MT6363_RODIN_EOPNOTSUPP		95

/*
 * Fatos extraidos do DT pelo driver (so leitura de DT, zero SPMI).
 * Qualquer propriedade de atuacao chega como flag e reprova:
 * always-on/boot-on/supply ligado nao podem aparecer por flip
 * parcial do DTS enquanto o provider nao existe.
 */
struct mt6363_rodin_contract {
	u32 reg_cells; /* celulas exatas de reg (binding: 2) */
	u32 irq_cells; /* celulas exatas de interrupts (binding: 3) */
	u32 child_count; /* filhos totais do no (binding: so regulators) */
	u32 regulators_child_count; /* duplicado 18+18 nao pode somar 36 */
	u32 regulators_reg_cells; /* celulas exatas do reg do filho (1) */
	u32 usid;
	u32 reg_second_cell;
	u32 irq_usid;
	u32 irq_peripheral;
	u32 irq_flags;
	bool has_regulators_child; /* mediatek,mt6363-regulator */
	u32 regulators_reg;
	u32 rail_count;
	bool has_always_on;
	bool has_boot_on;
	bool has_supply_wired; /* qualquer *-supply na subarvore */
};

/*
 * Retorna 0 so se o contrato bate exatamente com o DTS/binding
 * atuais; mesmo assim o probe recusa (mt6363_rodin_probe_gate).
 * Identidade errada/propriedade de atuacao: -EINVAL (DT mentindo).
 * Filho/rails faltando: -ENODEV (contrato incompleto).
 */
static inline int
mt6363_rodin_validate(const struct mt6363_rodin_contract *c)
{
	if (!c)
		return -MT6363_RODIN_EINVAL;
	if (c->reg_cells != 2U || c->irq_cells != 3U ||
	    c->child_count != 1U || c->regulators_child_count != 1U ||
	    c->regulators_reg_cells != 1U)
		return -MT6363_RODIN_EINVAL;
	if (c->usid != MT6363_RODIN_USID ||
	    c->reg_second_cell != MT6363_RODIN_REG_SECOND_CELL ||
	    c->irq_usid != MT6363_RODIN_USID ||
	    c->irq_peripheral != MT6363_RODIN_IRQ_PERIPHERAL ||
	    c->irq_flags != MT6363_RODIN_IRQ_FLAGS)
		return -MT6363_RODIN_EINVAL;
	if (c->has_always_on || c->has_boot_on || c->has_supply_wired)
		return -MT6363_RODIN_EINVAL;
	if (!c->has_regulators_child ||
	    c->regulators_reg != MT6363_RODIN_REGULATORS_REG ||
	    c->rail_count != MT6363_RODIN_RAIL_COUNT)
		return -MT6363_RODIN_ENODEV;
	return 0;
}

/*
 * Gate final do probe: incondicional nesta lane, sem flag de
 * "provider provado" de proposito (precedente mt6375-rodin).
 * Quem provar SPMI/IRQ/regmap em HW escreve o driver de verdade
 * e apaga este gate em patch revisado, com OK do Deivison.
 */
static inline int mt6363_rodin_probe_gate(void)
{
	return -MT6363_RODIN_ENODEV;
}

struct mt6363_rodin_rail {
	const char *name; /* == regulator-name/label no DTS */
	u32 min_uv;
	u32 max_uv; /* 0/0: vendor sem faixa (isink_load) */
};

/* Faixas vendor-verbatim; checker exige igualdade com o DTS. */
static const struct mt6363_rodin_rail mt6363_rodin_rails[] = {
	{ "mt6363_vs2", 300000U, 1600000U },
	{ "mt6363_vbuck1", 300000U, 1193750U },
	{ "mt6363_vbuck2", 300000U, 1193750U },
	{ "mt6363_vbuck3", 300000U, 1193750U },
	{ "mt6363_vbuck4", 300000U, 1193750U },
	{ "mt6363_vbuck5", 300000U, 1193750U },
	{ "mt6363_vbuck6", 300000U, 1193750U },
	{ "mt6363_vbuck7", 300000U, 1193750U },
	{ "mt6363_vs1", 300000U, 2200000U },
	{ "mt6363_vs3", 300000U, 1193750U },
	{ "mt6363_vsram_digrf", 400000U, 1193750U },
	{ "mt6363_vsram_mdfe", 400000U, 1193750U },
	{ "mt6363_vsram_modem", 400000U, 1193750U },
	{ "mt6363_vsram_cpub", 400000U, 1193750U },
	{ "mt6363_vsram_cpum", 400000U, 1193750U },
	{ "mt6363_vsram_cpul", 400000U, 1193750U },
	{ "mt6363_vsram_apu", 400000U, 1193750U },
	{ "mt6363_vemc", 1200000U, 3500000U },
	{ "mt6363_vcn13", 900000U, 1810000U },
	{ "mt6363_vtref18", 1800000U, 3300000U },
	{ "mt6363_vaux18", 1800000U, 3300000U },
	{ "mt6363_vcn15", 600000U, 2100000U },
	{ "mt6363_vufs18", 600000U, 2100000U },
	{ "mt6363_vio18", 600000U, 2100000U },
	{ "mt6363_vm18", 550000U, 1850000U },
	{ "mt6363_va15", 600000U, 2100000U },
	{ "mt6363_vrf18", 600000U, 2100000U },
	{ "mt6363_vrfio18", 600000U, 2100000U },
	{ "mt6363_vio075", 600000U, 800000U },
	{ "mt6363_vufs12", 550000U, 1850000U },
	{ "mt6363_va12_1", 600000U, 2100000U },
	{ "mt6363_va12_2", 600000U, 2100000U },
	{ "mt6363_vrf12", 600000U, 2100000U },
	{ "mt6363_vrf13", 900000U, 1810000U },
	{ "mt6363_vrf09", 900000U, 1810000U },
	{ "mt6363_isink_load", 0U, 0U },
};

/*
 * Gate de enable de rail: logica pura p/ o futuro driver
 * regulator.  Hoje e inalcancavel (probe sempre -ENODEV), e
 * mesmo com parent/consumidor alegados a tensao tem que estar
 * dentro da faixa vendor do rail -- fora dela, -ERANGE, nunca
 * clamp silencioso.  Rail sem faixa vendor: -EOPNOTSUPP.
 */
static inline int
mt6363_rodin_rail_uv_gate(size_t idx, u32 uv, bool parent_probed,
			  bool consumer_validated)
{
	const struct mt6363_rodin_rail *rail;

	if (idx >= sizeof(mt6363_rodin_rails) /
		   sizeof(mt6363_rodin_rails[0]))
		return -MT6363_RODIN_EINVAL;
	if (!parent_probed)
		return -MT6363_RODIN_ENODEV;
	if (!consumer_validated)
		return -MT6363_RODIN_EOPNOTSUPP;
	rail = &mt6363_rodin_rails[idx];
	if (!rail->min_uv && !rail->max_uv)
		return -MT6363_RODIN_EOPNOTSUPP;
	if (uv < rail->min_uv || uv > rail->max_uv)
		return -MT6363_RODIN_ERANGE;
	return 0;
}

#endif /* MT6363_RODIN_H */
