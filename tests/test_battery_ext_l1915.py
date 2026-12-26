#!/usr/bin/env python3
"""Lane1915: BATTERY_* estrangeiro residual (NAO-FLASHABLE, HW=0).

Furo provado na base 7f75f7f: check-rodin-defconfig-power.py tinha
CHARGER_* na familia purgada mas nao BATTERY_* -- CONFIG_BATTERY_
DS2780/MAX17040/CW2015/BQ27XXX_HDQ=m passavam (so SBS/MAX17042 em
HARD_OFF). E o pin MFD_MT6375_RODIN=m dos fragmentos charger-battery/
fonte-unica, sem espelho no defconfig, reprovava o mesmo checker
(test_staging_fragments_pass vermelho): checker orfao da realidade.

Fix: familia BATTERY_* com excecao exata =m do par gauge BQ27XXX e
do esqueleto MT6375 (-ENODEV), pins off explicitos nos 3 espelhos
(defconfig, seed-off, fragmento power-failclosed) e no canon
fonte-unica. Sem skip: toda mutacao roda sempre.
"""
import importlib.util
import pathlib
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
CFG = ROOT / "arch/arm64/configs"
PINS = ("BATTERY_BQ27XXX_HDQ", "BATTERY_CW2015", "BATTERY_DS2780",
        "BATTERY_MAX17040")
ESPELHOS = ("rodin_defconfig", "seed-off.config",
            "rodin-73-power-failclosed.config")


def load(name, rel):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CHK = load("powerchk1915", "scripts/check-rodin-defconfig-power.py")
FONTE = load("fonte1915", "scripts/check-rodin-power-fonte-unica.py")
GOOD = (CFG / "rodin_defconfig").read_text()


def errors_of(text, require_off=True):
    errors = []
    cfg = CHK.parse(text, "rodin_defconfig", errors)
    CHK.check_cfg(cfg, "rodin_defconfig", errors,
                  require_explicit_off=require_off)
    return errors


class BatteryExt1915(unittest.TestCase):
    def test_base_real_passa_nos_dois_checkers(self):
        self.assertEqual(errors_of(GOOD), [])
        for args in (["scripts/check-rodin-defconfig-power.py"],
                     ["scripts/check-rodin-power-fonte-unica.py",
                      "--effective"]):
            r = subprocess.run([sys.executable, "-B", str(ROOT / args[0])]
                               + args[1:], capture_output=True,
                               text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_mutacao_battery_estrangeiro_reprova(self):
        # Pins conhecidos e membro novo da familia, =m e =y.
        for sym in PINS + ("BATTERY_GOLDFISH", "BATTERY_NOVA_PECA"):
            for val in ("m", "y"):
                with self.subTest(sym=sym, val=val):
                    mut = GOOD.replace(f"# CONFIG_{sym} is not set",
                                       f"CONFIG_{sym}={val}")
                    if mut == GOOD:
                        mut = GOOD + f"CONFIG_{sym}={val}\n"
                    self.assertTrue(errors_of(mut), sym)

    def test_pin_ausente_no_defconfig_reprova(self):
        for sym in PINS:
            with self.subTest(sym=sym):
                self.assertTrue(errors_of(GOOD.replace(
                    f"# CONFIG_{sym} is not set\n", "")))

    def test_tres_espelhos_mesmos_pins_off(self):
        for nome in ESPELHOS:
            texto = (CFG / nome).read_text()
            for sym in PINS:
                with self.subTest(espelho=nome, sym=sym):
                    self.assertIn(f"# CONFIG_{sym} is not set\n", texto)
                    self.assertNotIn(f"CONFIG_{sym}=y", texto)
                    self.assertNotIn(f"CONFIG_{sym}=m", texto)
        for sym in PINS:  # canon fonte-unica concorda: off
            self.assertEqual(FONTE.CANON[sym], "n")
            self.assertEqual(FONTE.family(sym), "charger-battery")

    def test_excecoes_exatas_so_m(self):
        # Par gauge =m+=m e esqueleto MT6375 =m passam; =y reprova.
        self.assertEqual(errors_of(
            "CONFIG_BATTERY_BQ27XXX=m\n"
            "CONFIG_BATTERY_BQ27XXX_I2C=m\n"
            "CONFIG_MFD_MT6375_RODIN=m\n", require_off=False), [])
        self.assertTrue(errors_of(
            "CONFIG_MFD_MT6375_RODIN=y\n", require_off=False))
        self.assertTrue(errors_of(GOOD.replace(
            "CONFIG_BATTERY_BQ27XXX=m", "CONFIG_BATTERY_BQ27XXX=y")))
        # Fragmentos reais (incl. charger-battery) sem erro de familia.
        for frag in sorted(CFG.glob("rodin-73-*.config")):
            with self.subTest(frag=frag.name):
                self.assertEqual(
                    errors_of(frag.read_text(), require_off=False), [])


if __name__ == "__main__":
    unittest.main()
