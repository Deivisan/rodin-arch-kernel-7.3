"""HW-CCF CG_9 voter contract mutants (NAO-FLASHABLE, HW=0).

Each mutant passed check-rodin-clocks-provider.py and
test_apmixedsys_mt6899.py on main efebf91 (canal trocado, DONE
offset, timeout zero, SET ignorado); the CG_9 checker must
reject every one while accepting the pristine driver.
"""
import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "cg9", ROOT / "scripts/check-mt6899-hwv-cg9-pll.py")
cg9 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cg9)

DRV = (ROOT / "drivers/clk/mediatek/"
       "clk-mt6899-apmixedsys.c").read_text()


def bit_of(text, name, old, new):
    i = text.index(f'.name = "{name}"')
    j = text.index(f".pll_en_bit = {old},", i)
    return text[:j] + f".pll_en_bit = {new}," + \
        text[j + len(f".pll_en_bit = {old},"):]


class HwvCg9(unittest.TestCase):
    def assertRejected(self, text):
        self.assertNotEqual(text, DRV)
        self.assertTrue(cg9.check_text(text), cg9.check_text(text))

    def test_pristine_passa(self):
        self.assertEqual(cg9.check_text(DRV), [])

    def test_canal_trocado_mainpll_univpll(self):
        self.assertRejected(bit_of(bit_of(DRV, "mainpll", 8, 3),
                                   "univpll", 3, 8))

    def test_canal_duplicado_mmpll(self):
        self.assertRejected(bit_of(DRV, "mmpll", 7, 8))

    def test_done_offset_errado(self):
        self.assertRejected(DRV.replace(
            "#define HWV_CG_9_DONE\t\t0x1c24",
            "#define HWV_CG_9_DONE\t\t0x1c20", 1))

    def test_timeout_zero_prepare(self):
        i = DRV.index("mt6899_hwv_pll_prepare")
        j = DRV.index("10, 10000);", i)
        self.assertRejected(DRV[:j] + "10, 0);" +
                            DRV[j + len("10, 10000);"):])

    def test_set_erro_ignorado(self):
        old = ("\tret = regmap_write(hwv->hwv_regmap, HWV_CG_9_SET,\n"
               "\t\t\t   BIT(hwv->pll.data->pll_en_bit));\n"
               "\tif (ret)\n\t\treturn ret;\n")
        self.assertIn(old, DRV)
        self.assertRejected(DRV.replace(
            old, old.replace("\tif (ret)\n\t\treturn ret;\n", ""), 1))

    def test_rollback_removido(self):
        i = DRV.index("mt6899_hwv_pll_prepare")
        j = DRV.index("mt6899_hwv_vote_clr(hwv);", i)
        self.assertRejected(DRV[:j] + "/*sem rollback*/" +
                            DRV[j + len("mt6899_hwv_vote_clr(hwv);"):])

    def test_ack_invertido(self):
        i = DRV.index("mt6899_hwv_pll_prepare")
        j = DRV.index("val & BIT(hwv->pll.data->pll_en_bit),", i)
        self.assertRejected(
            DRV[:j] + "!(val & BIT(hwv->pll.data->pll_en_bit))," +
            DRV[j + len("val & BIT(hwv->pll.data->pll_en_bit),"):])


if __name__ == "__main__":
    unittest.main()
