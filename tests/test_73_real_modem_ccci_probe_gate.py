#!/usr/bin/env python3
"""Lane22: CCCI probe provider-gate order (rodin MT6899, 7.3).

NAO-FLASHABLE, HW=0, sem flip: o probe do esqueleto recusa
-ENODEV no gate de providers (no disabled ou sem
clocks/power-domains, ausentes do binding disabled-only)
antes de qualquer MMIO/IRQ, e o esqueleto nao tem token de
hardware nenhum. Mutantes em memoria: writel antes do gate,
chamada do gate removida e checagem de clocks removida tem
que reprovar com linha apontada. Anti-orfa: nome casa
tests/test_73_real_*.py do CI.
"""
import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts/check-rodin-modem-ccci-probe-gate.py"
DRIVER = ROOT / "drivers/misc/mediatek/ccci/mtk-ccci-mt6899.c"


def load_checker():
    spec = importlib.util.spec_from_file_location(
        "probe_gate", CHECKER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class ProbeGateTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.checker = load_checker()
        cls.src = DRIVER.read_text()

    def test_real_driver_passes(self):
        self.assertEqual(self.checker.audit(self.src), [])

    def test_mutant_writel_before_gate_fails(self):
        mutant = self.src.replace(
            "\tint ret = mtk_ccci_gate_providers(&pdev->dev);",
            "\twritel(1, NULL);\n"
            "\tint ret = mtk_ccci_gate_providers(&pdev->dev);",
            1)
        self.assertNotEqual(mutant, self.src)
        errors = self.checker.audit(mutant)
        self.assertTrue(
            any("writel" in e and "driver:" in e
                for e in errors), errors)

    def test_mutant_gate_call_removed_fails(self):
        mutant = self.src.replace(
            "\tint ret = mtk_ccci_gate_providers(&pdev->dev);\n"
            "\n\tif (ret)\n\t\treturn ret;\n",
            "", 1)
        self.assertNotEqual(mutant, self.src)
        self.assertTrue(self.checker.audit(mutant))

    def test_mutant_clocks_check_removed_fails(self):
        mutant = self.src.replace(
            '\tif (!of_property_present(dev->of_node, "clocks") ||\n'
            '\t    !of_property_present(dev->of_node, '
            '"power-domains"))\n\t\treturn -ENODEV;\n',
            "", 1)
        self.assertNotEqual(mutant, self.src)
        self.assertTrue(self.checker.audit(mutant))

    def test_mutant_return_paren_zero_after_gate_fails(self):
        # caca-1253: gate intacto + return (0) condicional
        # bindava; presenca de return ret/-ENODEV nao basta.
        final = "\treturn -ENODEV;\n}\n\n/*\n * Canonical order"
        mutant = self.src.replace(
            final,
            "\tif (stage == MTK_CCCI_STAGE_CCIF)\n"
            "\t\treturn (0);\n" + final, 1)
        self.assertNotEqual(mutant, self.src)
        errors = self.checker.audit(mutant)
        self.assertTrue(any("whitelist" in e for e in errors),
                        errors)

    def test_mutant_ret_zero_after_gate_fails(self):
        final = "\treturn -ENODEV;\n}\n\n/*\n * Canonical order"
        mutant = self.src.replace(
            final, "\tret = 0;\n\treturn ret;\n" + final, 1)
        self.assertNotEqual(mutant, self.src)
        self.assertTrue(self.checker.audit(mutant))

    def test_base_without_gate_fails(self):
        # Antes (main sem gate/checker): audit reprova.
        base = self.src.split("/*\n * Provider gate")[0]
        self.assertTrue(self.checker.audit(base))


if __name__ == "__main__":
    unittest.main()
