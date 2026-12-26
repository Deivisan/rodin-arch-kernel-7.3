#!/usr/bin/env python3
"""Lane1918: modem/CCIF estrangeiro residual (7.3, NAO-FLASHABLE).

Anti-orfa: o nome casa o glob do CI (tests/test_73_real_*.py),
que e o unico runner de testes do mini-build; o checker
scripts/check-rodin-modem-ccci-disabled.py nao era chamado por
nenhum workflow. Anti-Skipped: nenhum mecanismo de pulo
neste arquivo; mutacao roda em copia em memoria dos textos
reais via check_texts, sem tocar a arvore.
"""
import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "chk_modem_1918",
    ROOT / "scripts/check-rodin-modem-ccci-disabled.py")
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)


def real_texts():
    rels = (chk.DTSI, chk.RODIN) + chk.MIRRORS
    return {rel: (ROOT / rel).read_text() for rel in rels}


class TestModemExt1918(unittest.TestCase):
    def test_arvore_real_passa(self):
        self.assertEqual(chk.check_texts(real_texts()), [])

    def test_tres_espelhos_mesmo_conjunto_off(self):
        txt = real_texts()
        for rel in chk.MIRRORS:
            for pin in chk.OFF_PINS:
                self.assertIn(f"# CONFIG_{pin} is not set", txt[rel],
                              f"{rel} sem pin OFF {pin}")
            self.assertNotIn("CONFIG_WWAN=", txt[rel])
            self.assertNotIn("CONFIG_RMNET=", txt[rel])

    def test_mutacao_apaga_pin_so_do_fragmento(self):
        txt = real_texts()
        txt[chk.FRAGMENT] = txt[chk.FRAGMENT].replace(
            "# CONFIG_WWAN is not set\n", "")
        self.assertTrue(chk.check_texts(txt))

    def test_mutacao_flip_wwan_so_no_seed(self):
        txt = real_texts()
        txt[chk.SEED] = txt[chk.SEED].replace(
            "# CONFIG_WWAN is not set", "CONFIG_WWAN=m")
        self.assertTrue(chk.check_texts(txt))

    def test_mutacao_rmnet_m_nos_tres_espelhos(self):
        txt = real_texts()
        for rel in chk.MIRRORS:
            txt[rel] = txt[rel].replace(
                "# CONFIG_RMNET is not set", "CONFIG_RMNET=m")
        self.assertTrue(chk.check_texts(txt))

    def test_mutacao_estrangeiro_novo_t7xx_no_fragmento(self):
        txt = real_texts()
        txt[chk.FRAGMENT] += "CONFIG_MTK_T7XX=m\n"
        self.assertTrue(chk.check_texts(txt))

    def test_mutacao_estrangeiro_novo_off_fora_do_canon(self):
        txt = real_texts()
        for rel in chk.MIRRORS:
            txt[rel] += "# CONFIG_MHI_BUS is not set\n"
        self.assertTrue(chk.check_texts(txt))

    def test_mutacao_ccif_okay_segue_reprovando(self):
        txt = real_texts()
        txt[chk.RODIN] = txt[chk.RODIN].replace(
            '&ccifdriver {\n\tstatus = "disabled";',
            '&ccifdriver {\n\tstatus = "okay";')
        self.assertTrue(chk.check_texts(txt))

    def test_sem_skip_neste_arquivo(self):
        src = pathlib.Path(__file__).read_text()
        for token in ("skip" + "If", "skip" + "Unless",
                      "@unittest." + "skip", "Skip" + "Test"):
            self.assertNotIn(token, src)


if __name__ == "__main__":
    unittest.main()
