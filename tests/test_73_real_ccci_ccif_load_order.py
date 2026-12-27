#!/usr/bin/env python3
"""Ordem de carga ccci_ccif fail-closed (7.3, NAO-FLASHABLE).

Anti-orfa: nome casa o glob do CI (tests/test_73_real_*.py).
Sem mecanismo de pulo: fixture minima em memoria + mutacoes,
uma por superficie banida; arvore real entra via collect().
Tokens sensiveis montados por concatenacao p/ o proprio teste
nao virar superficie de carga ao ser escaneado.
"""
import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "chk_ccif_order",
    ROOT / "scripts/check-rodin-ccci-ccif-load-order.py")
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

CCIF = "ccci" + "_ccif"
DTSI_OK = """
mddriver: mddriver@d180000 {
\tcompatible = "mediatek,mddriver";
\tstatus = "disabled";
};
ccifdriver: ccifdriver@10209000 {
\tcompatible = "mediatek,%s";
\tstatus = "disabled";
};
dpmaif: dpmaif@10014000 {
\tcompatible = "mediatek,dpmaif";
\tstatus = "disabled";
};
""" % CCIF
RODIN_OK = """
&mddriver { status = "disabled"; };
&ccifdriver { status = "disabled"; };
&dpmaif { status = "disabled"; };
"""


def fixture():
    return {chk.DTSI: DTSI_OK, chk.RODIN: RODIN_OK,
            "arch/arm64/configs/rodin_defconfig":
                "# CONFIG_WWAN is not set\n"}


class TestCcifLoadOrder(unittest.TestCase):
    def test_fixture_passa_e_ordem_canonica(self):
        self.assertEqual(chk.check_texts(fixture()), [])
        self.assertEqual(chk.LOAD_ORDER,
                         (CCIF, "mddriver", "dpmaif"))

    def test_arvore_real_passa(self):
        self.assertEqual(chk.check_texts(chk.collect(ROOT)), [])

    def test_mutacao_config_ccci_on(self):
        txt = fixture()
        txt["arch/arm64/configs/rodin_defconfig"] += \
            "CONFIG_MTK_" + "CCCI" + "_CCIF=m\n"
        self.assertTrue(chk.check_texts(txt))

    def test_mutacao_modules_load(self):
        txt = fixture()
        txt["etc/modules-load.d/modem.conf"] = CCIF + "\n"
        self.assertTrue(chk.check_texts(txt))

    def test_mutacao_insmod_em_script(self):
        txt = fixture()
        txt["scripts/boot.sh"] = "ins" + "mod " + CCIF + ".ko\n"
        self.assertTrue(chk.check_texts(txt))

    def test_mutacao_softdep_invertido(self):
        txt = fixture()
        txt["etc/modprobe.d/modem.conf"] = \
            "soft" + "dep dpmaif pre: " + CCIF + "\n"
        self.assertTrue(chk.check_texts(txt))

    def test_mutacao_alias_autoload(self):
        txt = fixture()
        txt["drivers/soc/mediatek/ccci.c"] = \
            "MODULE_" + "ALIAS(\"platform:" + CCIF + "\");\n"
        self.assertTrue(chk.check_texts(txt))

    def test_mutacao_driver_registra_compatible(self):
        txt = fixture()
        txt["drivers/soc/mediatek/ccci.c"] = \
            '{ .compatible = "mediatek,' + CCIF + '" },\n'
        self.assertTrue(chk.check_texts(txt))

    def test_mutacao_phandle_consumidor(self):
        txt = fixture()
        txt["arch/arm64/boot/dts/mediatek/mt6899-rodin.dts"] = \
            RODIN_OK + "\nfoo { hif = <&ccifdriver>; };\n"
        self.assertTrue(chk.check_texts(txt))

    def test_mutacao_ccif_okay(self):
        txt = fixture()
        txt[chk.RODIN] = RODIN_OK.replace(
            '&ccifdriver { status = "disabled"; };',
            '&ccifdriver { status = "okay"; };')
        self.assertTrue(chk.check_texts(txt))

    def test_comentario_nao_e_superficie(self):
        txt = fixture()
        txt["etc/modules-load.d/nota.conf"] = \
            "# " + CCIF + " nunca carregado no 6.6\n"
        self.assertEqual(chk.check_texts(txt), [])

    SKEL = "drivers/misc/mediatek/ccci/mtk-ccci-mt6899.c"

    def _skel(self, ordem, extra=""):
        comp = {"ccif": "mediatek," + CCIF,
                "md": "mediatek,mddriver",
                "dp": "mediatek,dpmaif"}
        stage = {"ccif": "MTK_CCCI_STAGE_CCIF",
                 "md": "MTK_CCCI_STAGE_MDDRIVER",
                 "dp": "MTK_CCCI_STAGE_DPMAIF"}
        linhas = ['{ .compatible = "%s", .data = (void *)%s },'
                  % (comp[k], stage[k]) for k in ordem]
        return "\n".join(linhas) + extra + \
            "\nstatic int probe(void){ return -ENODEV; }\n"

    def test_collect_enxerga_skeleton_misc(self):
        # Ponto cego original: drivers/misc/mediatek fora do
        # scan e o skeleton real invisivel p/ o checker.
        self.assertIn(self.SKEL, chk.collect(ROOT))

    def test_skeleton_canonico_passa(self):
        txt = fixture()
        txt[self.SKEL] = self._skel(("ccif", "md", "dp"))
        self.assertEqual(chk.check_texts(txt), [])

    def test_mutacao_skeleton_ordem_invertida(self):
        txt = fixture()
        txt[self.SKEL] = self._skel(("md", "ccif", "dp"))
        self.assertTrue(chk.check_texts(txt))

    def test_mutacao_skeleton_device_table_autoload(self):
        txt = fixture()
        txt[self.SKEL] = self._skel(
            ("ccif", "md", "dp"),
            "\nMODULE_" + "DEVICE_TABLE(of, m);")
        self.assertTrue(chk.check_texts(txt))

    def test_mutacao_skeleton_return_paren_zero(self):
        # caca-1253: return (0) escapava do regex return 0.
        txt = fixture()
        txt[self.SKEL] = self._skel(("ccif", "md", "dp")).replace(
            "return -ENODEV;",
            "if (1) return (0); return -ENODEV;")
        self.assertTrue(chk.check_texts(txt))

    def test_mutacao_skeleton_return_hex_zero(self):
        txt = fixture()
        txt[self.SKEL] = self._skel(("ccif", "md", "dp")).replace(
            "return -ENODEV;",
            "if (1) return 0x0; return -ENODEV;")
        self.assertTrue(chk.check_texts(txt))

    def test_mutacao_driver_misc_nao_skeleton(self):
        txt = fixture()
        txt["drivers/misc/mediatek/ccci/evil.c"] = \
            '{ .compatible = "mediatek,' + CCIF + '" },\n'
        self.assertTrue(chk.check_texts(txt))

    def test_sem_skip_neste_arquivo(self):
        src = pathlib.Path(__file__).read_text()
        for token in ("skip" + "If", "skip" + "Unless",
                      "@unittest." + "skip", "Skip" + "Test"):
            self.assertNotIn(token, src)


if __name__ == "__main__":
    unittest.main()
