#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Watchdog estrangeiro fail-closed (lane 1836), NAO-FLASHABLE, HW=0.

Regressao: o checker so casava sufixo _WATCHDOG e so lia defconfig +
fragmento power. CONFIG_QCOM_WDT=y, CONFIG_BCM2835_WDT=y,
CONFIG_WATCHDOG_SYSFS=y e CONFIG_SP5100_TCO=y passavam; qualquer
watchdog num outro fragmento (ex.: rodin-73-usb.config) nem era lido;
e o checker nao era chamado pelo mini-build/CI (orfao).
"""
import importlib.util
import pathlib
import shutil
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "check_wdt_ext", ROOT / "scripts/check-rodin-watchdog-rtc-suspend.py")
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

CONFIGS = "arch/arm64/configs"


class WatchdogEstrangeiro(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="wdt-ext-"))
        for rel in (mod.DTSI, mod.BOARD):
            dst = self.tmp / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / rel, dst)
        dst = self.tmp / CONFIGS
        dst.mkdir(parents=True, exist_ok=True)
        for src in sorted((ROOT / CONFIGS).glob("*.config")):
            shutil.copyfile(src, dst / src.name)
        shutil.copyfile(ROOT / mod.DEFCONFIG, self.tmp / mod.DEFCONFIG)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def append(self, rel, line):
        p = self.tmp / rel
        p.write_text(p.read_text() + line + "\n")

    def assertFails(self, needle):
        errors = mod.check(self.tmp)
        self.assertTrue(any(needle in e for e in errors),
                        f"esperava FAIL com {needle!r}, veio {errors}")

    def test_fontes_reais_passam(self):
        # Inclui CONFIG_WQ_WATCHDOG=y (software) no defconfig/seed-off.
        self.assertEqual(mod.check(ROOT), [])
        self.assertEqual(mod.check(self.tmp), [])

    def test_wdt_estrangeiro_no_defconfig_falha(self):
        for sym in ("QCOM_WDT", "BCM2835_WDT", "IMX2_WDT",
                    "RENESAS_WDT", "WATCHDOG_CORE", "WATCHDOG_SYSFS",
                    "SP5100_TCO"):
            with self.subTest(sym=sym):
                self.setUp()
                try:
                    self.append(mod.DEFCONFIG, f"CONFIG_{sym}=y")
                    self.assertFails(sym)
                finally:
                    self.tearDown()

    def test_watchdog_em_outro_fragmento_falha(self):
        self.append(f"{CONFIGS}/rodin-73-usb.config",
                    "CONFIG_MEDIATEK_WATCHDOG=y")
        self.assertFails("MEDIATEK_WATCHDOG")

    def test_wdt_modulo_no_seed_off_falha(self):
        self.append(f"{CONFIGS}/seed-off.config", "CONFIG_QCOM_WDT=m")
        self.assertFails("QCOM_WDT")

    def test_checker_ligado_no_mini_build(self):
        text = (ROOT / "scripts/ci/mini-build.sh").read_text()
        self.assertIn("check-rodin-watchdog-rtc-suspend.py", text)


if __name__ == "__main__":
    unittest.main()
