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
        # Gate virou snapshot/diag: a checagem de clocks e a
        # atribuicao snap.clocks_present (ancora velha do if
        # direto nao existe mais e o mutante era no-op).
        mutant = self.src.replace(
            '\tsnap.clocks_present =\n'
            '\t\tof_property_present(dev->of_node, "clocks");\n',
            "", 1)
        self.assertNotEqual(mutant, self.src)
        errors = self.checker.audit(mutant)
        self.assertTrue(any("clocks" in e for e in errors),
                        errors)

    def test_mutant_power_domains_check_removed_fails(self):
        mutant = self.src.replace(
            '\tsnap.power_domains_present =\n'
            '\t\tof_property_present(dev->of_node, '
            '"power-domains");\n',
            "", 1)
        self.assertNotEqual(mutant, self.src)
        errors = self.checker.audit(mutant)
        self.assertTrue(
            any("power-domains" in e for e in errors), errors)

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
        # Antes (main sem gate/checker): audit reprova.  O
        # comentario do gate mudou p/ Identity/resource/
        # provider; a ancora velha devolvia a fonte inteira
        # (audit [] = mutante no-op verde).
        base = self.src.split(
            "/*\n * Identity/resource/provider gate")[0]
        self.assertNotEqual(base, self.src)
        self.assertNotIn("mtk_ccci_gate_providers", base)
        errors = self.checker.audit(base)
        self.assertTrue(
            any("gate" in e or "probe" in e for e in errors),
            errors)


if __name__ == "__main__":
    unittest.main()
