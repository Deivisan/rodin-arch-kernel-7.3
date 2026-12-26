#!/usr/bin/env python3
"""Onda2/3: modem CCCI residual (7.3, NAO-FLASHABLE, HW=0).

Base 92db9afa: o checker modem passava com (1) pools
reserved-memory dpmaif flipados p/ okay em mt6899-rodin.dts,
(2) ccci-scp descrito / clocks num override &ccifdriver no
.dts (proibicao so valia no .dtsi) e 2o override ignorado,
(3) flip/remocao no 4o espelho parcial rodin-73-net-rmnet.
Anti-orfa: nome casa o glob do CI (tests/test_73_real_*.py) e
o checker ja e chamado por scripts/ci/mini-build.sh.
Anti-Skipped: sem mecanismo de pulo; mutacoes em copia em
memoria dos textos reais via check_texts.
"""
import importlib.util
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "chk_modem_onda23",
    ROOT / "scripts/check-rodin-modem-ccci-disabled.py")
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)


def real_texts():
    rels = (chk.DTSI, chk.RODIN) + chk.MIRRORS
    return {rel: (ROOT / rel).read_text() for rel in rels}


class TestModemCcciOnda23(unittest.TestCase):
    def test_arvore_real_passa(self):
        self.assertEqual(chk.check_texts(real_texts()), [])

    def test_quatro_espelhos_mesmo_canon_off(self):
        txt = real_texts()
        self.assertEqual(len(chk.MIRRORS), 4)
        for rel in chk.MIRRORS:
            for pin in chk.OFF_PINS:
                self.assertIn(f"# CONFIG_{pin} is not set", txt[rel],
                              f"{rel} sem pin OFF {pin}")

    def test_mutacao_pool_dpmaif_okay(self):
        txt = real_texts()
        txt[chk.RODIN] = re.sub(
            r'(mediatek,dpmaif-resv-cache-mem".*?status = )"disabled"',
            r'\1"okay"', txt[chk.RODIN], flags=re.S)
        self.assertTrue(chk.check_texts(txt))

    def test_mutacao_pool_override_okay(self):
        txt = real_texts()
        txt[chk.RODIN] += ('\n&dpmaif_resv_nocache_mem {\n'
                           '\tstatus = "okay";\n};\n')
        self.assertTrue(chk.check_texts(txt))

    def test_mutacao_consumidor_memory_region(self):
        txt = real_texts()
        txt[chk.RODIN] = txt[chk.RODIN].replace(
            '&dpmaif {\n\tstatus = "disabled";',
            '&dpmaif {\n\tmemory-region = '
            '<&dpmaif_resv_cache_mem>;\n\tstatus = "disabled";')
        self.assertTrue(chk.check_texts(txt))

    def test_mutacao_segundo_override_okay(self):
        txt = real_texts()
        txt[chk.RODIN] += ('\n&ccifdriver {\n'
                           '\tstatus = "okay";\n};\n')
        self.assertTrue(chk.check_texts(txt))

    def test_mutacao_override_clocks_no_dts(self):
        txt = real_texts()
        txt[chk.RODIN] += '\n&ccifdriver { clocks = <&x 1>; };\n'
        self.assertTrue(chk.check_texts(txt))

    def test_mutacao_ccci_scp_no_dts(self):
        txt = real_texts()
        txt[chk.RODIN] += ('\nccci-scp@1023c000 {\n'
                           '\tstatus = "okay";\n};\n')
        self.assertTrue(chk.check_texts(txt))

    def test_mutacao_flip_wwan_so_no_net_rmnet(self):
        txt = real_texts()
        txt[chk.NET_FRAGMENT] = txt[chk.NET_FRAGMENT].replace(
            "# CONFIG_WWAN is not set", "CONFIG_WWAN=m")
        self.assertTrue(chk.check_texts(txt))

    def test_mutacao_apaga_debugfs_so_do_net_rmnet(self):
        txt = real_texts()
        txt[chk.NET_FRAGMENT] = txt[chk.NET_FRAGMENT].replace(
            "# CONFIG_WWAN_DEBUGFS is not set\n", "")
        self.assertTrue(chk.check_texts(txt))

    def test_mutacao_t7xx_so_no_net_rmnet(self):
        txt = real_texts()
        txt[chk.NET_FRAGMENT] += "CONFIG_MTK_T7XX=m\n"
        self.assertTrue(chk.check_texts(txt))

    def test_sem_skip_neste_arquivo(self):
        src = pathlib.Path(__file__).read_text()
        for token in ("skip" + "If", "skip" + "Unless",
                      "@unittest." + "skip", "Skip" + "Test"):
            self.assertNotIn(token, src)


if __name__ == "__main__":
    unittest.main()
