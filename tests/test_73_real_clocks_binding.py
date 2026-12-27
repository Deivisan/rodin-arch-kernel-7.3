#!/usr/bin/env python3
"""A-BND: clock bindings mt6899 fail-closed (nome no glob CI).

NAO-FLASHABLE HW=0. Mutacoes em memoria sobre check_texts:
remover pin de status, flip okay no DTS, compatible estrangeiro
e examples vazio tem que FAIL; arvore real tem que PASS.
"""
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "chk", ROOT / "scripts/check-rodin-clocks-binding.py")
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

CLOCK = (ROOT / chk.CLOCK).read_text()
MMSYS = (ROOT / chk.MMSYS).read_text()
DTSI = (ROOT / chk.DTSI).read_text()


class ClocksBinding(unittest.TestCase):
    def test_arvore_real_pass(self):
        self.assertEqual(chk.check_texts(CLOCK, MMSYS, DTSI), [])

    def test_sem_pin_status_fail(self):
        mut = CLOCK.replace("  status:\n    const: disabled\n", "")
        self.assertNotEqual(mut, CLOCK)
        self.assertTrue(chk.check_texts(mut, MMSYS, DTSI))

    def test_flip_okay_fail(self):
        mut = DTSI.replace('status = "disabled";',
                           'status = "okay";', 1)
        self.assertTrue(chk.check_texts(CLOCK, MMSYS, mut))

    def test_compatible_estrangeiro_fail(self):
        mut = DTSI.replace("mediatek,mt6899-pericfg_ao",
                           "mediatek,mt6983-pericfg_ao")
        self.assertTrue(chk.check_texts(CLOCK, MMSYS, mut))

    def test_examples_vazio_fail(self):
        mut = MMSYS.split("examples:")[0] + "examples: []\n"
        self.assertTrue(chk.check_texts(CLOCK, mut, DTSI))

    # backlog-2309 lane04: excecao fraca->forte (passavam antes)
    def test_syscon_primeiro_fail(self):
        mut = DTSI.replace('"mediatek,mt6899-mmsys0", "syscon"',
                           '"syscon", "mediatek,mt6899-mmsys0"')
        self.assertNotEqual(mut, DTSI)
        self.assertTrue(chk.check_texts(CLOCK, MMSYS, mut))

    def test_mmsys_sem_status_required_fail(self):
        mut = MMSYS.replace("  - status\n", "")
        self.assertNotEqual(mut, MMSYS)
        self.assertTrue(chk.check_texts(CLOCK, mut, DTSI))

    def test_mmsys_terceiro_item_syscon_fail(self):
        mut = MMSYS.replace("          - const: syscon\n",
                            "          - const: syscon\n"
                            "          - const: simple-bus\n")
        self.assertNotEqual(mut, MMSYS)
        self.assertTrue(chk.check_texts(CLOCK, mut, DTSI))

    def test_mmsys_sem_allof_mm_hw_ccf_fail(self):
        mut = MMSYS.split("allOf:")[0] + "unevaluatedProperties" \
            + MMSYS.split("unevaluatedProperties", 1)[1]  # noite-0842/07: mmsys unevaluated
        self.assertTrue(chk.check_texts(CLOCK, mut, DTSI))

    def test_reg_drift_oraculo_fail(self):
        mut = DTSI.replace("0x11036000", "0x11037000")
        self.assertTrue(chk.check_texts(CLOCK, MMSYS, mut))

    # lane04 coord-0015: passavam antes (errs=[] medido)
    def test_hardware_voter_sem_description_fail(self):
        import re
        mut = re.sub(
            r"(mediatek,hardware-voter:\n    \$ref:[^\n]+\n)"
            r"    description: \|(?:\n      [^\n]*)+", r"\1", CLOCK)
        self.assertNotEqual(mut, CLOCK)
        self.assertTrue(chk.check_texts(mut, MMSYS, DTSI))

    def test_allof_condicao_trocada_fail(self):
        mut = CLOCK.replace(
            "const: mediatek,mt6899-apmixedsys\n    then:\n"
            "      properties:\n        clock-output-names: false",
            "const: mediatek,mt6899-topckgen\n    then:\n"
            "      properties:\n        clock-output-names: false")
        self.assertNotEqual(mut, CLOCK)
        self.assertTrue(chk.check_texts(mut, MMSYS, DTSI))

    def test_prop_extra_no_schema_fail(self):
        mut = CLOCK.replace("  status:\n    const: disabled",
                            "  clocks:\n    maxItems: 1\n"
                            "  status:\n    const: disabled")
        self.assertTrue(chk.check_texts(mut, MMSYS, DTSI))

    def test_example_okay_fail(self):
        mut = CLOCK.replace('status = "disabled";', 'status = "okay";', 1)
        self.assertTrue(chk.check_texts(mut, MMSYS, DTSI))

    def test_mm_hw_ccf_sem_description_fail(self):
        import re
        mut = re.sub(
            r"(mediatek,mm-hw-ccf:\n    \$ref:[^\n]+\n)"
            r"    description: \|(?:\n      [^\n]*)+", r"\1", MMSYS)
        self.assertNotEqual(mut, MMSYS)
        self.assertTrue(chk.check_texts(CLOCK, mut, DTSI))

    def test_label_drift_fail(self):
        mut = DTSI.replace("pericfg_ao_clk:", "pericfg_clk:")
        self.assertTrue(chk.check_texts(CLOCK, MMSYS, mut))


if __name__ == "__main__":
    unittest.main()
