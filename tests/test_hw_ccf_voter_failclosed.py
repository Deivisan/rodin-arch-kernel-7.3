#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""HW-CCF voter fail-closed: sem voto provado nao habilita clock.

Mutants mutate the real DTSI text in memory; each must be rejected.
HW=0, NAO-FLASHABLE; nothing here credits a hardware cell.
"""
import importlib.util
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "voter", ROOT / "scripts/check-rodin-hw-ccf-voter.py")
voter = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(voter)

DTS = ROOT / "arch/arm64/boot/dts/mediatek"
VOTER = (DTS / "mt6899-hw-ccf-voter.dtsi").read_text()
CLOCKS = (DTS / "mt6899-clocks.dtsi").read_text()


def flip_after(text, label):
    """status disabled -> okay in the first node at/after label."""
    i = text.index(label)
    return text[:i] + text[i:].replace(
        'status = "disabled";', 'status = "okay";', 1)


class HwCcfVoterFailClosed(unittest.TestCase):
    def assertRejected(self, v=VOTER, c=CLOCKS):
        self.assertTrue(voter.check(v, c), "mutant accepted (fail-open)")

    def test_base_real_passa(self):
        self.assertEqual(voter.check(VOTER, CLOCKS), [])

    def test_mutante_hw_ccf_okay(self):
        self.assertRejected(v=flip_after(VOTER, "hw_ccf:"))

    def test_mutante_mm_hw_ccf_okay(self):
        self.assertRejected(v=flip_after(VOTER, "mm_hw_ccf:"))

    def test_mutante_apmixed_sozinho_vota_cego(self):
        # Syscon lookup ignores status: lone consumer flip must fail.
        self.assertRejected(c=flip_after(CLOCKS, "apmixedsys_clk:"))

    def test_mutante_topckgen_sozinho_vota_cego(self):
        self.assertRejected(c=flip_after(CLOCKS, "topckgen_clk:"))

    def test_mutante_mmsys1_sozinho(self):
        self.assertRejected(c=flip_after(CLOCKS, "dispsys1_config_clk:"))

    def test_mutante_status_ausente_eh_habilitado(self):
        i = CLOCKS.index("apmixedsys_clk:")
        c = CLOCKS[:i] + CLOCKS[i:].replace('status = "disabled";', "", 1)
        self.assertRejected(c=c)

    def test_mutante_voter_como_clock_provider(self):
        v = VOTER.replace('status = "disabled";',
                          '#clock-cells = <1>;\n\tstatus = "disabled";', 1)
        self.assertRejected(v=v)

    def test_mutante_clocks_referencia_voter(self):
        c = CLOCKS + '\n&pericfg_ao_clk { clocks = <&hw_ccf 0>; };\n'
        self.assertRejected(c=c)

    def test_mutante_consumidor_extra_sem_prova(self):
        c = CLOCKS.replace("pericfg_ao_clk: clock-controller@11036000 {",
                           "pericfg_ao_clk: clock-controller@11036000 {\n"
                           "\t\t\tmediatek,hardware-voter = <&hw_ccf>;")
        self.assertRejected(c=c)

    def test_mutante_voto_alvo_errado(self):
        c = CLOCKS.replace("mediatek,mm-hw-ccf = <&mm_hw_ccf>;",
                           "mediatek,mm-hw-ccf = <&hw_ccf>;")
        self.assertRejected(c=c)

    def test_mutante_voto_removido(self):
        c = CLOCKS.replace("mediatek,hardware-voter = <&hw_ccf>;", "", 1)
        self.assertRejected(c=c)

    def test_mutante_reg_tamanho_inventado(self):
        self.assertRejected(v=VOTER.replace("0x10320000 0x0 0x2000",
                                            "0x10320000 0x0 0x1000"))

    def test_mutante_compatible_typo(self):
        self.assertRejected(v=VOTER.replace("mediatek,mt6899-hw_ccf",
                                            "mediatek,mt6899-hwccf"))

    def test_mutante_voter_duplicado(self):
        node = re.search(r"hw_ccf: syscon@10320000 \{.*?\};", VOTER, re.S)
        self.assertRejected(v=VOTER + "\n" + node.group(0) + "\n")

    def test_mutante_mm_hw_ccf_ausente(self):
        v = re.sub(r"mm_hw_ccf: syscon@1163a000 \{.*?\};", "", VOTER, flags=re.S)
        self.assertRejected(v=v)


if __name__ == "__main__":
    unittest.main()
