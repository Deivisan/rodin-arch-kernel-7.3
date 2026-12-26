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


if __name__ == "__main__":
    unittest.main()
