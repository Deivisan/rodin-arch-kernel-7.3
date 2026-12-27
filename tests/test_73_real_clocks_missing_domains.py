#!/usr/bin/env python3
"""Lane3 reposicao-2155: 6 dominios clock sem provider (glob CI).

NAO-FLASHABLE HW=0. Mutacao por dominio tem que FAIL; arvore
real PASS. Cobre infra/pericfg (sem driver), vlp (ausente) e
mmsys0/mmsys1/ovlsys (skeleton defer).
"""
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "chk", ROOT / "scripts/check-rodin-clocks-missing-domains.py")
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

RELS = {"dtsi": chk.DTSI, "clock": chk.CLOCK, "mmsys": chk.MMSYS,
        "mmsys_c": chk.MMSYS_C, "top_c": chk.TOP_C,
        "apm_c": chk.APM_C, "makefile": chk.MAKEFILE}
REAL = {k: (ROOT / v).read_text() for k, v in RELS.items()}


def mut(key, old, new):
    t = dict(REAL)
    assert old in t[key], (key, old)
    t[key] = t[key].replace(old, new, 1)
    return t


class MissingDomains(unittest.TestCase):
    def test_arvore_real_pass(self):
        self.assertEqual(chk.check_texts(REAL), [])

    def test_flip_pericfg_fail(self):
        # pericfg e o 4o no disabled; flip so dele via compatible
        t = dict(REAL)
        i = t["dtsi"].index("mt6899-pericfg_ao")
        j = t["dtsi"].index('status = "disabled"', i)
        t["dtsi"] = (t["dtsi"][:j] + 'status = "okay"'
                     + t["dtsi"][j + len('status = "disabled"'):])
        self.assertTrue(chk.check_texts(t))

    def test_driver_infra_parcial_fail(self):
        t = mut("top_c", "mediatek,mt6899-topckgen",
                "mediatek,mt6899-infra_infracfg_ao_reg")
        self.assertTrue(chk.check_texts(t))

    def test_vlp_so_binding_fail(self):
        t = mut("clock", "- mediatek,mt6899-pericfg_ao",
                "- mediatek,mt6899-pericfg_ao\n"
                "      - mediatek,mt6899-vlp_cksys")
        self.assertTrue(chk.check_texts(t))

    def test_vlp_so_objeto_fail(self):
        t = mut("makefile", "clk-mt6899-apmixedsys.o clk-mt6899-mmsys.o",
                "clk-mt6899-apmixedsys.o clk-mt6899-mmsys.o "
                "clk-mt6899-vlpckgen.o")
        self.assertTrue(chk.check_texts(t))

    def test_skeleton_registra_provider_fail(self):
        t = mut("mmsys_c", "-EPROBE_DEFER",
                "of_clk_add_hw_provider")
        self.assertTrue(chk.check_texts(t))

    def test_skeleton_sem_defer_fail(self):
        t = dict(REAL)
        t["mmsys_c"] = t["mmsys_c"].replace("-EPROBE_DEFER", "-ENODEV")
        self.assertTrue(chk.check_texts(t))

    def test_voter_no_mmsys1_fail(self):
        t = mut("dtsi", "mediatek,mm-hw-ccf = <&mm_hw_ccf>;",
                "mediatek,mm-hw-ccf = <&mm_hw_ccf>;\n"
                "\t\t\tmediatek,hardware-voter = <&hw_ccf>;")
        self.assertTrue(chk.check_texts(t))


if __name__ == "__main__":
    unittest.main()
