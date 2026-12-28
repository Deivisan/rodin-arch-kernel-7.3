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
typedef unsigned int u32;
typedef int s32;
#endif

/* Fatos vendor-verbatim do fragmento (checker cruza com o DTS). */
#define MT6363_RODIN_USID		4U
#define MT6363_RODIN_REG_SECOND_CELL	0U
#define MT6363_RODIN_IRQ_PERIPHERAL	0U
#define MT6363_RODIN_IRQ_FLAGS		4U /* LEVEL_HIGH, dominio 3 celulas */
#define MT6363_RODIN_IRQ_CELLS		3U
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
	u32 child_count; /* filhos totais (binding: regulators@30 + adc) */
	u32 regulators_child_count; /* duplicado 18+18 nao pode somar 36 */
	u32 auxadc_child_count; /* adc auxadc, filho obrigatorio do binding */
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
	bool regulators_name_ok; /* filho chama-se regulators@30 */
	bool regulators_disabled; /* filho regulators@30 status disabled */
	bool auxadc_ok; /* adc: nome/#io-channel-cells=1/status disabled */
	bool irq_shape_ok; /* interrupt-controller + #cells 3/1/0 */
	u32 rail_mismatch_count; /* rails != tabela vendor abaixo */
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
	    c->child_count != 2U || c->regulators_child_count != 1U ||
	    c->auxadc_child_count != 1U ||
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
	/*
	 * Contagem so nao basta: sem cruzar nome/faixa/ramp/modes/
	 * set-load de cada rail com a tabela vendor, um drift no
	 * DTS (ex.: vemc max acima do vendor) passava no contrato
	 * e so o checker externo -- ausente desta arvore -- via.
	 */
	if (!c->regulators_name_ok || !c->regulators_disabled ||
	    !c->auxadc_ok || !c->irq_shape_ok ||
	    c->rail_mismatch_count)
		return -MT6363_RODIN_EINVAL;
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

/*
 * Gate de spec IRQ (degrau pos-regulator-ops): o binding declara
 * interrupt-controller/#interrupt-cells=<3> e o DTS pinna
 * interrupts=<4 0 4>, mas nenhum filho (regulator/auxadc/charger)
 * pode pedir IRQ ainda -- dominio nao medido em HW e celula
 * peripheral nao verificada (binding).  So a spec exatamente
 * pinnada passa do formato; peripheral/flags diferentes sao
 * -EINVAL (nunca inventar faixa de peripheral), sem parent
 * provado -ENODEV, sem dominio provado -EOPNOTSUPP.  Inalcancavel
 * hoje: probe segue -ENODEV incondicional.
 */
static inline int
mt6363_rodin_irq_spec_gate(u32 cells, u32 usid, u32 peripheral,
			   u32 flags, bool parent_probed,
			   bool domain_proven)
{
	if (cells != MT6363_RODIN_IRQ_CELLS ||
	    usid != MT6363_RODIN_USID ||
	    peripheral != MT6363_RODIN_IRQ_PERIPHERAL ||
	    flags != MT6363_RODIN_IRQ_FLAGS)
		return -MT6363_RODIN_EINVAL;
	if (!parent_probed)
		return -MT6363_RODIN_ENODEV;
	if (!domain_proven)
		return -MT6363_RODIN_EOPNOTSUPP;
	return 0;
}

struct mt6363_rodin_rail {
	const char *name; /* == regulator-name/label no DTS */
	u32 min_uv;
	u32 max_uv; /* 0/0: vendor sem faixa (isink_load) */
	u32 ramp_delay_us; /* regulator-enable-ramp-delay, 0: sem vendor */
	u32 modes_mask; /* bit N = regulator-allowed-modes contem N */
	bool allow_set_load; /* regulator-allow-set-load presente */
};

/* Faixa/ramp/modes/set-load vendor-verbatim do DTS; checker
 * exige igualdade campo a campo (drift em qualquer um reprova).
 */
static const struct mt6363_rodin_rail mt6363_rodin_rails[] = {
	{ "mt6363_vs2", 300000U, 1600000U, 180U, 7U, true },
	{ "mt6363_vbuck1", 300000U, 1193750U, 180U, 7U, false },
	{ "mt6363_vbuck2", 300000U, 1193750U, 200U, 7U, false },
	{ "mt6363_vbuck3", 300000U, 1193750U, 200U, 7U, false },
	{ "mt6363_vbuck4", 300000U, 1193750U, 200U, 7U, false },
	{ "mt6363_vbuck5", 300000U, 1193750U, 200U, 7U, false },
	{ "mt6363_vbuck6", 300000U, 1193750U, 300U, 7U, false },
	{ "mt6363_vbuck7", 300000U, 1193750U, 300U, 7U, false },
	{ "mt6363_vs1", 300000U, 2200000U, 180U, 7U, true },
	{ "mt6363_vs3", 300000U, 1193750U, 180U, 7U, true },
	{ "mt6363_vsram_digrf", 400000U, 1193750U, 180U, 5U, false },
	{ "mt6363_vsram_mdfe", 400000U, 1193750U, 180U, 5U, false },
	{ "mt6363_vsram_modem", 400000U, 1193750U, 180U, 5U, false },
	{ "mt6363_vsram_cpub", 400000U, 1193750U, 180U, 5U, false },
	{ "mt6363_vsram_cpum", 400000U, 1193750U, 180U, 5U, false },
	{ "mt6363_vsram_cpul", 400000U, 1193750U, 180U, 5U, false },
	{ "mt6363_vsram_apu", 400000U, 1193750U, 180U, 5U, false },
	{ "mt6363_vemc", 1200000U, 3500000U, 680U, 5U, true },
	{ "mt6363_vcn13", 900000U, 1810000U, 180U, 5U, true },
	{ "mt6363_vtref18", 1800000U, 3300000U, 240U, 5U, true },
	{ "mt6363_vaux18", 1800000U, 3300000U, 240U, 5U, true },
	{ "mt6363_vcn15", 600000U, 2100000U, 180U, 5U, true },
	{ "mt6363_vufs18", 600000U, 2100000U, 680U, 5U, true },
	{ "mt6363_vio18", 600000U, 2100000U, 680U, 5U, true },
	{ "mt6363_vm18", 550000U, 1850000U, 280U, 5U, true },
	{ "mt6363_va15", 600000U, 2100000U, 180U, 5U, true },
	{ "mt6363_vrf18", 600000U, 2100000U, 180U, 5U, true },
	{ "mt6363_vrfio18", 600000U, 2100000U, 180U, 5U, true },
	{ "mt6363_vio075", 600000U, 800000U, 3000U, 5U, false },
	{ "mt6363_vufs12", 550000U, 1850000U, 280U, 5U, true },
	{ "mt6363_va12_1", 600000U, 2100000U, 180U, 5U, true },
	{ "mt6363_va12_2", 600000U, 2100000U, 180U, 5U, true },
	{ "mt6363_vrf12", 600000U, 2100000U, 180U, 5U, true },
	{ "mt6363_vrf13", 900000U, 1810000U, 180U, 5U, true },
	{ "mt6363_vrf09", 900000U, 1810000U, 180U, 5U, true },
	{ "mt6363_isink_load", 0U, 0U, 0U, 0U, false },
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

/*
 * Ops regulator (degrau apos o gate de enable): logica pura do
 * contrato que o futuro driver vai expor via regulator_ops, sem
 * registrador/step inventado.  Fonte de tudo: propriedades vendor
 * ja no mt6899-mt6363.dtsi (ramp-delay/allowed-modes/allow-set-
 * load).  Sem parent provado: -ENODEV; sem consumidor validado:
 * -EOPNOTSUPP -- igual ao rail_uv_gate, nada aqui atua em HW.
 */
static inline const struct mt6363_rodin_rail *
mt6363_rodin_rail_at(size_t idx)
{
	if (idx >= sizeof(mt6363_rodin_rails) /
		   sizeof(mt6363_rodin_rails[0]))
		return NULL;
	return &mt6363_rodin_rails[idx];
}

static inline int
mt6363_rodin_ops_preamble(const struct mt6363_rodin_rail *rail,
			  bool parent_probed, bool consumer_validated)
{
	if (!rail)
		return -MT6363_RODIN_EINVAL;
	if (!parent_probed)
		return -MT6363_RODIN_ENODEV;
	if (!consumer_validated)
		return -MT6363_RODIN_EOPNOTSUPP;
	return 0;
}

/*
 * Janela de set_voltage(req_min, req_max): intersecao do pedido
 * com a faixa vendor do rail.  Pedido invertido: -EINVAL (nunca
 * trocar min/max em silencio).  Sem intersecao: -ERANGE (nunca
 * clamp p/ fora do pedido).  Sucesso devolve so a janela viavel:
 * o seletor/step exato dentro dela exige mapa upstream provado,
 * que esta lane nao inventa.  Rail sem faixa: -EOPNOTSUPP.
 */
static inline int
mt6363_rodin_rail_set_voltage_window(size_t idx, u32 req_min_uv,
				     u32 req_max_uv, bool parent_probed,
				     bool consumer_validated,
				     u32 *win_min_uv, u32 *win_max_uv)
{
	const struct mt6363_rodin_rail *rail = mt6363_rodin_rail_at(idx);
	int ret = mt6363_rodin_ops_preamble(rail, parent_probed,
					    consumer_validated);

	if (!win_min_uv || !win_max_uv)
		return -MT6363_RODIN_EINVAL;
	*win_min_uv = 0U;
	*win_max_uv = 0U;
	if (ret)
		return ret;
	if (req_min_uv > req_max_uv)
		return -MT6363_RODIN_EINVAL;
	if (!rail->min_uv && !rail->max_uv)
		return -MT6363_RODIN_EOPNOTSUPP;
	if (req_max_uv < rail->min_uv || req_min_uv > rail->max_uv)
		return -MT6363_RODIN_ERANGE;
	*win_min_uv = req_min_uv > rail->min_uv ? req_min_uv : rail->min_uv;
	*win_max_uv = req_max_uv < rail->max_uv ? req_max_uv : rail->max_uv;
	return 0;
}

/* set_mode: so ids vendor de regulator-allowed-modes do rail. */
static inline int
mt6363_rodin_rail_mode_gate(size_t idx, u32 mode, bool parent_probed,
			    bool consumer_validated)
{
	const struct mt6363_rodin_rail *rail = mt6363_rodin_rail_at(idx);
	int ret = mt6363_rodin_ops_preamble(rail, parent_probed,
					    consumer_validated);

	if (ret)
		return ret;
	if (!rail->modes_mask)
		return -MT6363_RODIN_EOPNOTSUPP;
	if (mode >= 32U || !(rail->modes_mask & (1U << mode)))
		return -MT6363_RODIN_EINVAL;
	return 0;
}

/*
 * set_load: permissao vendor (regulator-allow-set-load) apenas.
 * O teto de carga em uA nao esta no DTS e nao e inventado aqui;
 * o driver real tem que capa-lo da fonte provada antes de atuar.
 */
static inline int
mt6363_rodin_rail_set_load_gate(size_t idx, s32 load_ua,
				bool parent_probed, bool consumer_validated)
{
	const struct mt6363_rodin_rail *rail = mt6363_rodin_rail_at(idx);
	int ret = mt6363_rodin_ops_preamble(rail, parent_probed,
					    consumer_validated);

	if (ret)
		return ret;
	if (load_ua < 0)
		return -MT6363_RODIN_EINVAL;
	if (!rail->allow_set_load)
		return -MT6363_RODIN_EOPNOTSUPP;
	return 0;
}

/* Ramp vendor do rail (leitura estatica, zero atuacao). */
static inline int
mt6363_rodin_rail_ramp_delay_us(size_t idx, u32 *delay_us)
{
	const struct mt6363_rodin_rail *rail = mt6363_rodin_rail_at(idx);

	if (!rail || !delay_us)
		return -MT6363_RODIN_EINVAL;
	*delay_us = 0U;
	if (!rail->ramp_delay_us)
		return -MT6363_RODIN_EOPNOTSUPP;
	*delay_us = rail->ramp_delay_us;
	return 0;
}

#endif /* MT6363_RODIN_H */
