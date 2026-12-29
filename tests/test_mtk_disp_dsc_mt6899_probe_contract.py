#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Contrato de probe do disp-dsc MT6899: disabled-first + exactly-one.

O probe do DSI MT6899 ja recusa no disabled antes de adquirir
qualquer recurso e recusa um segundo reg/IRQ em vez de ignora-lo
nos lookups de indice 0; o probe do DSC nao fazia nenhum dos dois
e ainda colapsava irq==0 no -EINVAL do contrato.  Este teste fixa
a paridade no codigo real (comentarios/strings removidos antes dos
pins) e muta cada guarda: mutante tem que reprovar.
NAO-FLASHABLE, HW=0: nenhum hardware e tocado.
"""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
DRV = ROOT / "drivers/gpu/drm/mediatek/mtk_disp_dsc_mt6899.c"


def strip_c(text):
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    text = re.sub(r"//[^\n]*", " ", text)
    return re.sub(r'"(?:\\.|[^"\\])*"', '""', text)


def validate(text):
    """Lista de violacoes do contrato de probe (vazia == pass)."""
    code = strip_c(text)
    err = []

    def need(cond, msg):
        if not cond:
            err.append(msg)

    def before(a, b):
        return a in code and b in code and code.index(a) < code.index(b)

    # Disabled-first: antes de match_data, reg, IRQ e clock.
    need("if (!of_device_is_available(dev->of_node))" in code,
         "probe sem guarda disabled-first")
    for later in ("of_device_get_match_data(dev)",
                  "platform_get_resource(pdev, IORESOURCE_MEM, 0)",
                  "platform_get_irq(pdev, 0)",
                  "devm_clk_get(dev, NULL)"):
        need(before("of_device_is_available(dev->of_node)", later),
             f"guarda disabled depois de {later}")
    # irq==0 e -ENXIO, nao o -EINVAL permanente do contrato;
    # erro negativo (defer) continua propagado.
    need(re.search(r"if \(irq < 0\)\s*return irq;", code) is not None,
         "defer de IRQ nao propagado")
    need(re.search(r"if \(!irq\)\s*return -ENXIO;", code) is not None,
         "irq==0 sem -ENXIO")
    # Exactly-one: segundo reg/IRQ recusado, antes do clock.
    need("platform_get_resource(pdev, IORESOURCE_MEM, 1)" in code,
         "segundo reg nao checado")
    need("platform_irq_count(pdev) != 1" in code,
         "contagem de IRQ nao checada")
    need(before("platform_irq_count(pdev) != 1",
                "devm_clk_get(dev, NULL)"),
         "exactly-one depois do clock")
    # Continua fail-closed: recusa -ENODEV, nunca toca hardware.
    need(code.count("return -ENODEV;") >= 3, "probe sem -ENODEV")
    for bad in ("writel", "clk_enable", "devm_ioremap", "request_irq"):
        need(bad not in code, f"driver chama {bad}")
    return err


class DispDscProbeContract(unittest.TestCase):
    def setUp(self):
        self.text = DRV.read_text()

    def test_arvore_passa(self):
        self.assertEqual(validate(self.text), [])

    def mutated(self, old, new=""):
        self.assertIn(old, self.text)
        return self.text.replace(old, new, 1)

    def test_mutante_sem_disabled_first_falha(self):
        t = self.mutated("if (!of_device_is_available(dev->of_node))",
                         "if (false)")
        self.assertTrue(validate(t))

    def test_mutante_disabled_em_comentario_falha(self):
        t = self.mutated("if (!of_device_is_available(dev->of_node))",
                         "/* if (!of_device_is_available(dev->of_node)) */"
                         " if (false)")
        self.assertTrue(validate(t))

    def test_mutante_sem_segundo_reg_falha(self):
        t = self.mutated(
            "platform_get_resource(pdev, IORESOURCE_MEM, 1) ||")
        self.assertTrue(validate(t))

    def test_mutante_sem_contagem_irq_falha(self):
        t = self.mutated("platform_irq_count(pdev) != 1", "false")
        self.assertTrue(validate(t))

    def test_mutante_irq_zero_sem_enxio_falha(self):
        t = self.mutated("if (!irq)\n\t\treturn -ENXIO;")
        self.assertTrue(validate(t))

    def test_mutante_clock_antes_do_exactly_one_falha(self):
        t = self.mutated("clk = devm_clk_get(dev, NULL);")
        t = t.replace("if (platform_get_resource(pdev, IORESOURCE_MEM, 1)",
                      "clk = devm_clk_get(dev, NULL);\n"
                      "\tif (platform_get_resource(pdev, IORESOURCE_MEM, 1)",
                      1)
        self.assertTrue(validate(t))


if __name__ == "__main__":
    unittest.main()
