#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Testes negativos fail-closed: watchdog/RTC/suspend rodin 7.3.

NAO-FLASHABLE, HW=0. Cada mutacao roda numa copia temporaria das
fontes reais; nenhuma arma watchdog, RTC, rtcwake ou suspend.
Rodar: python3 -m unittest tests.test_rodin_watchdog_rtc_suspend
"""
import importlib.util
import pathlib
import shutil
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "check_wdt_rtc", ROOT / "scripts/check-rodin-watchdog-rtc-suspend.py")
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

FILES = (mod.DTSI, mod.BOARD, mod.DEFCONFIG, mod.FRAGMENT)


class WatchdogRtcSuspend(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="wdt-rtc-"))
        for rel in FILES:
            dst = self.tmp / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / rel, dst)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def mutate(self, rel, old, new):
        p = self.tmp / rel
        text = p.read_text()
        self.assertEqual(text.count(old), 1, f"{rel}: {old!r}")
        p.write_text(text.replace(old, new))

    def assertFails(self, needle):
        errors = mod.check(self.tmp)
        self.assertTrue(any(needle in e for e in errors),
                        f"esperava FAIL com {needle!r}, veio {errors}")

    def test_fontes_reais_passam(self):
        self.assertEqual(mod.check(ROOT), [])
        self.assertEqual(mod.check(self.tmp), [])

    def test_watchdog_okay_no_dtsi_falha(self):
        self.mutate(mod.DTSI,
                    'reg = <0 0x1c00b000 0 0x100>;\n\t\t\tstatus = "disabled";',
                    'reg = <0 0x1c00b000 0 0x100>;\n\t\t\tstatus = "okay";')
        self.assertFails("watchdog")

    def test_watchdog_sem_status_falha(self):
        # Implicito no vendor = enabled: remover a linha nao pode passar.
        self.mutate(mod.DTSI,
                    'reg = <0 0x1c00b000 0 0x100>;\n\t\t\tstatus = "disabled";',
                    'reg = <0 0x1c00b000 0 0x100>;')
        self.assertFails("watchdog")

    def test_watchdog_okay_na_board_falha(self):
        self.mutate(mod.BOARD, '&watchdog {\n\tstatus = "disabled";',
                    '&watchdog {\n\tstatus = "okay";')
        self.assertFails("watchdog")

    def test_timeout_sec_falha(self):
        self.mutate(mod.DTSI, 'reg = <0 0x1c00b000 0 0x100>;',
                    'reg = <0 0x1c00b000 0 0x100>;\n\t\t\ttimeout-sec = <30>;')
        self.assertFails("timeout-sec")

    def test_nowayout_falha(self):
        self.mutate(mod.DTSI, 'reg = <0 0x1c00b000 0 0x100>;',
                    'reg = <0 0x1c00b000 0 0x100>;\n\t\t\tnowayout;')
        self.assertFails("nowayout")

    def test_rtc_okay_na_board_falha(self):
        self.mutate(mod.BOARD, '&mt6685_rtc {\n\tstatus = "disabled";',
                    '&mt6685_rtc {\n\tstatus = "okay";')
        self.assertFails("mt6685_rtc")

    def test_ext32k_okay_falha(self):
        self.mutate(mod.BOARD, '&ext_32k {\n\tstatus = "disabled";',
                    '&ext_32k {\n\tstatus = "okay";')
        self.assertFails("ext_32k")

    def test_wakeup_source_no_rtc_falha(self):
        self.mutate(mod.DTSI, 'base = <0x580>;',
                    'base = <0x580>;\n\t\t\t\t\twakeup-source;')
        self.assertFails("wakeup-source")

    def test_comentario_aninhado_falha(self):
        # Regressao real: /* sem fechar engolia o bloco SPMI/MT6368.
        self.mutate(mod.DTSI, "labels keep the vendor names.\n\t\t */",
                    "labels keep the vendor names.")
        self.assertFails("dentro de comentario")

    def test_config_watchdog_ligado_falha(self):
        self.mutate(mod.DEFCONFIG, "# CONFIG_MEDIATEK_WATCHDOG is not set",
                    "CONFIG_MEDIATEK_WATCHDOG=y")
        self.assertFails("MEDIATEK_WATCHDOG")

    def test_config_rtc_mt6685_modulo_falha(self):
        self.mutate(mod.FRAGMENT, "# CONFIG_RTC_DRV_MT6685 is not set",
                    "CONFIG_RTC_DRV_MT6685=m")
        self.assertFails("RTC_DRV_MT6685")

    def test_config_suspend_ligado_falha(self):
        self.mutate(mod.DEFCONFIG, "# CONFIG_SUSPEND is not set",
                    "CONFIG_SUSPEND=y")
        self.assertFails("SUSPEND")

    def test_fragmento_sem_suspend_falha(self):
        # Fragmento e a rede de seguranca: ausencia nao e neutra.
        self.mutate(mod.FRAGMENT, "# CONFIG_SUSPEND is not set\n", "")
        self.assertFails("SUSPEND")

    def test_duplicado_ligado_apos_off_falha(self):
        p = self.tmp / mod.DEFCONFIG
        p.write_text(p.read_text() + "CONFIG_WATCHDOG=y\n")
        self.assertFails("WATCHDOG")

    def test_wq_watchdog_software_nao_falha(self):
        # WQ_WATCHDOG=y ja esta no defconfig e nao arma HW.
        self.assertIn("CONFIG_WQ_WATCHDOG=y",
                      (ROOT / mod.DEFCONFIG).read_text())
        self.assertEqual(mod.check(self.tmp), [])


if __name__ == "__main__":
    unittest.main()
