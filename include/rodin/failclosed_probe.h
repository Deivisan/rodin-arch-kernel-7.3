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
 * Forma DT fora do pin exato (compatible unico, status disabled,
 * zero prop estrangeira, zero filho) e -EINVAL, nunca DEFER nem
 * credito de provider: reg/clocks/mboxes inventados nao viram
 * topologia. HW=0, NAO-FLASHABLE. Um caminho real exige lane
 * propria revisada.
 */
#ifdef __KERNEL__
#include <linux/errno.h>
#include <linux/types.h>
#else
#include <errno.h>
#include <stdbool.h>
#endif

/* Contagens vem da varredura do node no probe; aqui so a
 * regra pura, testavel em host: qualquer desvio = estrangeiro.
 */
static inline bool rodin_dt_shape_exact(unsigned int n_compatible,
					bool compatible_exact,
					bool status_disabled,
					unsigned int n_foreign_props,
					unsigned int n_children)
{
	return n_compatible == 1 && compatible_exact &&
		status_disabled && !n_foreign_props && !n_children;
}

static inline int rodin_sensors_probe_decide(bool enabled, bool foreign,
					     bool has_provider,
					     bool has_clk)
{
	(void)enabled;
	(void)has_provider;
	(void)has_clk;
	if (foreign)
		return -EINVAL;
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

#ifdef __KERNEL__
#include <linux/of.h>
#include <linux/string.h>

/*
 * Varredura da forma DT exata de um no reservado fail-closed:
 * compatible unico e exato, status = "disabled" unico, nenhuma
 * prop alem de compatible/status (phandle/linux,phandle sao
 * gerados pelo DTC) e nenhum filho. want_name NULL = sem nome
 * canonico (compatible orfao, sem no/binding); nome com
 * unit-address inventado nao casa. So le o DT: nao resolve
 * phandle, nao obtem clk/regulator e nao toca hardware.
 */
static inline bool rodin_dt_shape_scan(struct device_node *np,
				       const char *compatible,
				       const char *want_name)
{
	struct device_node *child;
	struct property *prop;
	const char *str = NULL;
	unsigned int n_compatible = 0;
	unsigned int n_foreign_props = 0;
	unsigned int n_children = 0;
	bool compatible_exact = true;
	bool status_disabled = false;
	bool name_ok = np && (!want_name || !strcmp(np->name, want_name));

	if (np) {
		of_property_for_each_string(np, "compatible", prop, str) {
			n_compatible++;
			if (strcmp(str, compatible))
				compatible_exact = false;
		}
		status_disabled =
			of_property_count_strings(np, "status") == 1 &&
			!of_property_read_string(np, "status", &str) &&
			!strcmp(str, "disabled");
		for_each_property_of_node(np, prop) {
			if (strcmp(prop->name, "compatible") &&
			    strcmp(prop->name, "status") &&
			    strcmp(prop->name, "phandle") &&
			    strcmp(prop->name, "linux,phandle"))
				n_foreign_props++;
		}
		for_each_child_of_node(np, child)
			n_children++;
	}
	return name_ok && rodin_dt_shape_exact(n_compatible,
					       compatible_exact,
					       status_disabled,
					       n_foreign_props,
					       n_children);
}
#endif /* __KERNEL__ */

#endif /* RODIN_FAILCLOSED_PROBE_H */
