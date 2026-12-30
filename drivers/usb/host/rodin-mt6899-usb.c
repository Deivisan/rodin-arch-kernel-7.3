// SPDX-License-Identifier: GPL-2.0
/*
 * Esqueleto USB rodin/MT6899 - fail-closed (lane 09, 7.3).
 *
 * Sem clk, sem phy e sem acesso a hardware: probe sempre retorna
 * -ENODEV, nenhum host e registrado e nada e enumerado. O no DTS
 * nasce status = "disabled". HW=0, NAO-FLASHABLE, sem credito.
 *
 * Este esqueleto NAO e o driver do controller e nao reivindica
 * os compatibles do MTU3/mtk-xhci (segundo driver proibido):
 * quem sondaria os nos reais sao os drivers upstream, barrados
 * pelo DTS disabled + binding okay-exige-providers. Aqui a
 * ordem xsphy -> mtu3 -> xhci -> impl (usb_mtu3_gate.h) e
 * avaliada com as props reais do no e logada; os bits xsphy/
 * xhci moram em nos irmaos/filho e nunca sao assumidos, logo a
 * cadeia para em WAIT_XSPHY mesmo com props do MTU3 presentes.
 */
#include <linux/array_size.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/platform_device.h>
#include <linux/string.h>

#include <rodin/failclosed_probe.h>
#include <rodin/usb_mtu3_gate.h>
#include <rodin/usb_role_gate.h>

/* Anti-DWC3 em tempo de compilacao: rodin e MTU3/mtk-xhci/xsphy. */
#if defined(CONFIG_USB_DWC3) || defined(CONFIG_USB_DWC3_MODULE)
#error "rodin MT6899 USB is MTU3 + mtk-xhci + xsphy, not DWC3"
#endif

static const struct of_device_id rodin_usb_of_match[] = {
	{ .compatible = "mediatek,mt6899-rodin-usb" },
	{ }
};
MODULE_DEVICE_TABLE(of, rodin_usb_of_match);

/* Allowlist exata do pin MTU3 (binding mediatek,mt6899-mtu3):
 * prop fora da lista = forma DT inventada, recusada antes de
 * qualquer bit de provider ser creditado. phandle/linux,phandle
 * sao gerados pelo DTC, nao descritos a mao.
 */
static const char * const rodin_usb_props[] = {
	"compatible", "reg", "reg-names", "interrupts",
	"#address-cells", "#size-cells", "ranges", "dr_mode",
	"maximum-speed", "status", "clocks", "clock-names",
	"phys", "phy-names", "power-domains", "vbus-supply",
	"usb-role-switch", "phandle", "linux,phandle",
};

/* Nomes de provider: todos legiveis, nao-vazios e unicos. */
static void rodin_usb_names_check(struct device_node *np,
				  const char *names_prop, int count,
				  bool *ok)
{
	int i;
	int j;

	for (i = 0; i < count; i++) {
		const char *a = NULL;

		if (of_property_read_string_index(np, names_prop, i,
							  &a) || !a[0]) {
			*ok = false;
			goto out;
		}
		for (j = i + 1; j < count; j++) {
			const char *b = NULL;

			if (!of_property_read_string_index(np, names_prop,
								   j, &b) &&
				    !strcmp(a, b)) {
				*ok = false;
				goto out;
			}
		}
	}
out:
	;
}

static int rodin_usb_probe(struct platform_device *pdev)
{
	struct device_node *np = pdev->dev.of_node;
	struct device_node *ref;
	struct property *prop;
	const char *str = NULL;
	bool enabled = of_device_is_available(np);
	bool shape_ok = true;
	bool foreign = false;
	u32 present = 0;
	u32 cells = 0;
	int stage_ret;
	int ret;
	int i;
	int n;
	int m;

	/* Compatible unico e exato: fallback estrangeiro (DWC3
	 * etc.) colado ao node nao passa como MTU3.
	 */
	n = 0;
	of_property_for_each_string(np, "compatible", prop, str) {
		n++;
		if (strcmp(str, rodin_usb_of_match[0].compatible))
			shape_ok = false;
	}
	if (n != 1)
		shape_ok = false;

	/* Nenhuma prop inventada fora do pin do binding. */
	for_each_property_of_node(np, prop) {
		bool known = false;

		for (i = 0; i < (int)ARRAY_SIZE(rodin_usb_props); i++)
			if (!strcmp(prop->name, rodin_usb_props[i]))
				known = true;
		if (!known)
			shape_ok = false;
	}

	/* Forma pinada do binding: dr_mode/maximum-speed exatos,
	 * reg-names mac/ippc, cells=2, ranges/interrupts/reg.
	 */
	if (of_property_read_string(np, "dr_mode", &str) ||
	    strcmp(str, "otg"))
		shape_ok = false;
	if (of_property_read_string(np, "maximum-speed", &str) ||
	    strcmp(str, "high-speed"))
		shape_ok = false;
	if (!of_property_present(np, "reg") ||
	    !of_property_present(np, "interrupts") ||
	    !of_property_present(np, "ranges"))
		shape_ok = false;
	if (of_property_read_u32(np, "#address-cells", &cells) ||
	    cells != 2)
		shape_ok = false;
	if (of_property_read_u32(np, "#size-cells", &cells) ||
	    cells != 2)
		shape_ok = false;
	if (of_property_count_strings(np, "reg-names") != 2 ||
	    of_property_read_string_index(np, "reg-names", 0, &str) ||
	    strcmp(str, "mac") ||
	    of_property_read_string_index(np, "reg-names", 1, &str) ||
	    strcmp(str, "ippc"))
		shape_ok = false;

	/* Providers reais descritos no DT (presenca, nao uso):
	 * nenhum clk/phy/regulator e obtido ou ligado aqui. Par
	 * clocks/clock-names (idem phys) so credita bit se as
	 * contagens casam e os nomes sao nao-vazios e unicos:
	 * nome inventado/duplicado nao avanca a cadeia.
	 */
	n = of_count_phandle_with_args(np, "clocks", "#clock-cells");
	m = of_property_count_strings(np, "clock-names");
	if (of_property_present(np, "clocks") ||
	    of_property_present(np, "clock-names")) {
		if (n <= 0 || n != m)
			shape_ok = false;
		rodin_usb_names_check(np, "clock-names", m, &shape_ok);
		if (shape_ok && n > 0 && n == m)
			present |= RODIN_USB_DEP_MTU3_CLOCKS;
	}
	n = of_count_phandle_with_args(np, "phys", "#phy-cells");
	m = of_property_count_strings(np, "phy-names");
	if (of_property_present(np, "phys") ||
	    of_property_present(np, "phy-names")) {
		if (n <= 0 || n != m)
			shape_ok = false;
		rodin_usb_names_check(np, "phy-names", m, &shape_ok);
		if (shape_ok && n > 0 && n == m)
			present |= RODIN_USB_DEP_MTU3_PHYS;
	}
	/* Supply/power/role so creditam se forem phandle de
	 * verdade; string/celula inventada recusa a forma toda.
	 * Resolver phandle nao toca PHY/HW nem liga nada.
	 */
	if (of_property_present(np, "power-domains")) {
		ref = of_parse_phandle(np, "power-domains", 0);
		if (!ref)
			shape_ok = false;
		else
			present |= RODIN_USB_DEP_MTU3_POWER;
		of_node_put(ref);
	}
	if (of_property_present(np, "vbus-supply")) {
		ref = of_parse_phandle(np, "vbus-supply", 0);
		if (!ref)
			shape_ok = false;
		else
			present |= RODIN_USB_DEP_MTU3_VBUS;
		of_node_put(ref);
	}
	if (of_property_present(np, "usb-role-switch")) {
		ref = of_parse_phandle(np, "usb-role-switch", 0);
		if (!ref)
			shape_ok = false;
		else
			present |= RODIN_USB_DEP_MTU3_ROLE;
		of_node_put(ref);
	}

	/* Forma fora do pin = estrangeiro: decide recusa duro
	 * (-ENODEV), sem DEFER e sem bit creditado.
	 */
	foreign = !shape_ok;
	if (!shape_ok)
		present = 0;
	stage_ret = rodin_usb_mtu3_decide(enabled, foreign, present);

	/* Clk/phy nao implementados nesta lane: gates fechados. */
	ret = rodin_usb_probe_decide(enabled, false, false);

	/* Sem provider de clk/phy/VBUS/role/power: gate fechado
	 * antes de MMIO/IRQ/DMA/VBUS/role/gadget (lane 24).
	 */
	ret = rodin_usb_role_decide(enabled, false, false, false,
				    false, false);

	dev_info(&pdev->dev,
		 "usb fail-closed: en=%d stage=%d miss=0x%x sret=%d ret=%d\n",
		 enabled, rodin_usb_stage_of(enabled, foreign, present),
		 rodin_usb_missing_of(enabled, foreign, present),
		 stage_ret, ret);
	return ret;
}

static struct platform_driver rodin_usb_driver = {
	.probe = rodin_usb_probe,
	.driver = {
		.name = "rodin-mt6899-usb",
		.of_match_table = rodin_usb_of_match,
	},
};
module_platform_driver(rodin_usb_driver);

MODULE_DESCRIPTION("Rodin MT6899 USB skeleton (fail-closed, disabled)");
MODULE_LICENSE("GPL");
