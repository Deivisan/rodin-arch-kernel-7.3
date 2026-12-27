#!/usr/bin/env python3
"""MT6363 regulator binding gate: binding pinado + DTS disabled.

NAO-FLASHABLE HW=0: nenhum teste habilita rail nem flipa status;
mutantes sao texto em memoria sobre os arquivos reais da arvore.
"""
import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "chk", ROOT / "scripts/check-rodin-mt6363-regulator-binding.py")
CHK = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CHK)
BINDING = (ROOT / "Documentation/devicetree/bindings/mfd"
           / "mediatek,mt6363.yaml")
FRAG = ROOT / "arch/arm64/boot/dts/mediatek/mt6899-mt6363.dtsi"


class Stub:
    def __init__(self, text):
        self._text = text

    def is_file(self):
        return True

    def read_text(self):
        return self._text


def run(binding_text=None, frag_text=None):
    fails, warns = [], []
    CHK.check_binding(
        Stub(binding_text if binding_text is not None
             else BINDING.read_text()), fails, warns, None)
    CHK.check_dts(
        Stub(frag_text if frag_text is not None
             else FRAG.read_text()), fails)
    return fails


class Mt6363RegulatorBinding(unittest.TestCase):
    def test_clean_passes(self):
        self.assertEqual(run(), [])

    def test_mutants_fail(self):
        binding = BINDING.read_text()
        frag = FRAG.read_text()
        mutants = {
            "status_const_okay": dict(binding_text=binding.replace(
                "const: disabled", "const: okay")),
            "com_interrupt_parent": dict(binding_text=binding.replace(
                "  interrupt-controller: true\n",
                "  interrupt-controller: true\n\n  interrupt-parent: true\n")),
            "reg_usid5": dict(binding_text=binding.replace(
                "          - const: 4\n          - const: 0",
                "          - const: 5\n          - const: 0")),
            "regulators_opcional": dict(binding_text=binding.replace(
                "  - regulators@30\n", "")),
            "dts_regulators_okay": dict(frag_text=frag.replace(
                'reg = <0x30>;\n\t\t\tstatus = "disabled";',
                'reg = <0x30>;\n\t\t\tstatus = "okay";')),
            "rail_min_maior_max": dict(frag_text=frag.replace(
                "regulator-min-microvolt = <300000>;",
                "regulator-min-microvolt = <9900000>;", 1)),
            "rail_always_on": dict(frag_text=frag.replace(
                "regulator-allow-set-load;",
                "regulator-always-on;", 1)),
            "rail_name_trocado": dict(frag_text=frag.replace(
                'regulator-name = "mt6363_vs2";',
                'regulator-name = "mt6363_vbuck1";')),
        }
        for name, kw in mutants.items():
            with self.subTest(mutant=name):
                self.assertTrue(run(**kw), name)


if __name__ == "__main__":
    unittest.main()
