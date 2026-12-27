#!/usr/bin/env python3
"""Lane 48 testes: fixture valida + negativos por mutacao."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

import check_touch_node as c

ROOT = Path(__file__).parent.parent
SHAPE = (ROOT / "lab/touch48/mt6899-touch-focaltech-node.dtsi").read_text()
BINDING = (ROOT / "Documentation/devicetree/bindings/input/"
           "touchscreen/focaltech,ft3683g.yaml").read_text()
HARNESS = (ROOT / "lab/touch48/harness.dts").read_text()

GOODIX = """&spi1 {
\tgoodix_touch: touch@0 {
\t\tcompatible = "xiaomi,touch-spi";
\t\treg = <0x0>;
\t\tspi-max-frequency = <15000000>;
\t\tstatus = "disabled";
\t};
};
"""
FOCAL = "&goodix_touch {\n" + "".join(
    f"\t{p} = {v};\n" for p, v in c.FOCAL_PROPS.items()) + \
    '\tstatus = "disabled";\n};\n'
RODIN = ('#include "mt6899-touch-goodix.dtsi"\n'
         '#include "mt6899-touch-focaltech.dtsi"\n'
         '&spi1 {\n\tstatus = "disabled";\n};\n'
         '&goodix_touch {\n\tstatus = "disabled";\n};\n')
DRIVER = ('static const struct of_device_id m[] = {\n'
          '\t{ .compatible = "focaltech,ft3683g" },\n};\n'
          'static int probe(void) { return -ENODEV; }\n')


def base():
    return {"goodix": GOODIX, "focaltech": FOCAL, "rodin": RODIN,
            "driver": DRIVER, "shape": SHAPE, "binding": BINDING,
            "harness": HARNESS}


class TouchNode(unittest.TestCase):
    def mut(self, key, old, new):
        t = base()
        assert old in t[key], (key, old)
        t[key] = t[key].replace(old, new, 1)
        return c.check(t)

    def test_valida_fail_closed(self):
        r = c.check(base())
        self.assertTrue(r["ok"], r["errors"])
        self.assertFalse(r["authorizes_flip"])
        self.assertEqual(r["hw"], 0)
        self.assertEqual(r["state"], "NAO-FLASHABLE")

    def test_flip_shape(self):
        self.assertFalse(self.mut("shape", 'status = "disabled";',
                                  'status = "okay";')["ok"])

    def test_shape_compativel_compartilhado(self):
        r = self.mut("shape", 'compatible = "focaltech,ft3683g";',
                     'compatible = "xiaomi,touch-spi", '
                     '"focaltech,ft3683g";')
        self.assertFalse(r["ok"])

    def test_shape_segundo_filho_cs0(self):
        r = self.mut("shape", "&goodix_touch {",
                     "&spi1 {\n\tfocal_touch: touch@0 {")
        self.assertFalse(r["ok"])

    def test_shape_irq_inventada(self):
        r = self.mut("shape", 'status = "disabled";',
                     'interrupts = <9 8>;\n\tstatus = "disabled";')
        self.assertFalse(r["ok"])

    def test_shape_reset_gpio_inventado(self):
        r = self.mut("shape", 'status = "disabled";',
                     'reset-gpios = <&pio 134 0>;\n\tstatus = "disabled";')
        self.assertFalse(r["ok"])

    def test_shape_supply_inventado(self):
        r = self.mut("shape", 'status = "disabled";',
                     'iovdd_focal-supply = <&mt6368_vtp>;\n'
                     '\tstatus = "disabled";')
        self.assertFalse(r["ok"])

    def test_shape_spi_acima_teto(self):
        self.assertFalse(
            self.mut("shape", "<15000000>", "<20000000>")["ok"])

    def test_shape_incluido_no_default(self):
        r = self.mut("rodin", '#include "mt6899-touch-focaltech.dtsi"',
                     '#include "mt6899-touch-focaltech.dtsi"\n'
                     '#include "mt6899-touch-focaltech-node.dtsi"')
        self.assertFalse(r["ok"])

    def test_main_asserta_chip(self):
        r = self.mut("goodix", '"xiaomi,touch-spi"',
                     '"xiaomi,touch-spi", "focaltech,ft3683g"')
        self.assertFalse(r["ok"])

    def test_main_flip(self):
        self.assertFalse(self.mut("goodix", '"disabled"', '"okay"')["ok"])

    def test_fragmento_ganha_compatible(self):
        r = self.mut("focaltech", "&goodix_touch {",
                     '&goodix_touch {\n\tcompatible = "focaltech,ft3683g";')
        self.assertFalse(r["ok"])

    def test_driver_reivindica_compartilhado(self):
        r = self.mut("driver", '"focaltech,ft3683g"',
                     '"xiaomi,touch-spi"')
        self.assertFalse(r["ok"])

    def test_driver_sem_recusa(self):
        self.assertFalse(self.mut("driver", "return -ENODEV;",
                                  "return 0;")["ok"])

    def test_driver_toca_hw(self):
        r = self.mut("driver", "return -ENODEV;",
                     "writel(1, p); return -ENODEV;")
        self.assertFalse(r["ok"])

    def test_shape_arming_prefixo_vendor_e_singular(self):
        for ins in ("goodix,reset-gpio = <&pio 134 0>;",
                    "goodix,reset-gpios = <&pio 134 0>;",
                    "goodix,iovdd-supply = <&mt6368_vtp>;",
                    "interrupts-extended = <&pio 9 8>;",
                    "wakeup-source;",
                    "/delete-property/ status;",
                    "reg = <1>;",
                    "spi-max-frequency = <48000000>;"):
            r = self.mut("shape", 'status = "disabled";',
                         ins + '\n\tstatus = "disabled";')
            self.assertFalse(r["ok"], ins)

    def test_driver_toca_hw_devm_e_irmaos(self):
        for ins in ("devm_gpiod_get(d, \"reset\", 0);",
                    "spi_read(spi, buf, 4);",
                    "request_threaded_irq(9, 0, h, 0, \"t\", 0);",
                    "devm_regulator_get(d, \"iovdd\");",
                    "clk_prepare_enable(devm_clk_get(d, 0));"):
            r = self.mut("driver", "return -ENODEV;",
                         ins + " return -ENODEV;")
            self.assertFalse(r["ok"], ins)

    def test_binding_exige_irq(self):
        r = self.mut("binding", "  reg:\n    const: 0",
                     "  interrupts:\n    maxItems: 1\n"
                     "  reg:\n    const: 0")
        self.assertFalse(r["ok"])

    def test_status_shape_so_em_comentario_linha(self):
        # // status disabled nao desabilita: no fica implicit okay.
        r = self.mut("shape", '\tstatus = "disabled";',
                     '\t// status = "disabled";')
        self.assertFalse(r["ok"])

    def test_rodin_so_em_comentario_linha(self):
        t = base()
        t["rodin"] = ('// #include "mt6899-touch-goodix.dtsi"\n'
                      '// #include "mt6899-touch-focaltech.dtsi"\n'
                      '// &spi1 { status = "disabled"; };\n'
                      '// &goodix_touch { status = "disabled"; };\n')
        self.assertFalse(c.check(t)["ok"])

    def test_driver_so_em_comentario_linha(self):
        t = base()
        t["driver"] = ('// { .compatible = "focaltech,ft3683g" },\n'
                       '// return -ENODEV;\n')
        self.assertFalse(c.check(t)["ok"])

    def test_harness_include_so_em_comentario_linha(self):
        r = self.mut("harness",
                     '/include/ "mt6899-touch-focaltech-node.dtsi"',
                     '// /include/ "mt6899-touch-focaltech-node.dtsi"')
        self.assertFalse(r["ok"])

    def test_comentario_dentro_de_string_nao_engole_codigo(self):
        # /* */ dentro de string nao e comentario: interrupts real
        # entre as duas strings tem que continuar visivel e reprovar.
        r = self.mut("shape", '\tstatus = "disabled";',
                     '\tmodel = "/*";\n\tinterrupts = <9 8>;\n'
                     '\tfoo = "*/";\n\tstatus = "disabled";')
        self.assertFalse(r["ok"])

    def test_harness_dois_filhos(self):
        r = self.mut("harness", "goodix_touch: touch@0 {",
                     "goodix_touch: touch@0 {\n\t\t\t};\n"
                     "\t\t\tfocal_touch: touch@0 {")
        self.assertFalse(r["ok"])


if __name__ == "__main__":
    unittest.main()
