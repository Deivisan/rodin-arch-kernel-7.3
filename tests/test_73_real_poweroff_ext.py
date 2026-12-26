"""Lane1889: poweroff estrangeiro off fail-closed (NAO-FLASHABLE, HW=0).

POWER_RESET_QCOM_PON (Qualcomm, depends ARCH_QCOM) e
POWER_RESET_MT6323 (PMIC antigo, depends MFD_MT6397; rodin usa
MT6363) existem no Kconfig 7.3 pinado e estavam ausentes dos tres
espelhos e do HARD_OFF. POWER_RESET_ROHM_BD71837 e
POWER_RESET_MAX77620 NAO existem no 7.3.11 (pin seria descartado em
silencio): equivalentes reais MFD_ROHM_BD718XX/MFD_MAX77620, ja
pinados off nos espelhos, entram no HARD_OFF. Checker ligado no
mini-build (antes orfao; teste antigo fora do glob test_73_real_*).
"""
import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CFG = ROOT / "arch/arm64/configs"
MIRRORS = ("rodin_defconfig", "seed-off.config",
           "rodin-73-power-failclosed.config")
EXT = ("POWER_RESET_QCOM_PON", "POWER_RESET_MT6323",
       "MFD_ROHM_BD718XX", "MFD_MAX77620")
BOGUS = ("POWER_RESET_ROHM_BD71837", "POWER_RESET_MAX77620")

_spec = importlib.util.spec_from_file_location(
    "powerchk", ROOT / "scripts/check-rodin-defconfig-power.py")
CHK = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(CHK)
TEXTS = {name: (CFG / name).read_text() for name in MIRRORS}


def anchored(text, sym):
    return sum(1 for ln in text.splitlines()
               if ln == f"# CONFIG_{sym} is not set")


def errors_of(text):
    errors = []
    cfg = CHK.parse(text, "rodin_defconfig", errors)
    CHK.check_cfg(cfg, "rodin_defconfig", errors,
                  require_explicit_off=True)
    return errors


class TestPoweroffExt(unittest.TestCase):
    def test_pins_ancorados_1x_nos_3_espelhos(self):
        for name, text in TEXTS.items():
            for sym in EXT:
                with self.subTest(mirror=name, sym=sym):
                    self.assertEqual(anchored(text, sym), 1)
            for sym in BOGUS:
                with self.subTest(mirror=name, bogus=sym):
                    self.assertNotIn(sym, text)

    def test_hard_off_e_wiring_mini_build(self):
        for sym in EXT:
            self.assertIn(sym, CHK.HARD_OFF)
        mini = (ROOT / "scripts/ci/mini-build.sh").read_text()
        self.assertIn(
            'python3 "$ROOT/scripts/check-rodin-defconfig-power.py"',
            mini.splitlines())

    def test_defconfig_real_pass(self):
        self.assertEqual(errors_of(TEXTS["rodin_defconfig"]), [])

    def test_reativar_ou_remover_pin_barra(self):
        good = TEXTS["rodin_defconfig"]
        for sym in EXT:
            for new in (f"CONFIG_{sym}=y", f"CONFIG_{sym}=m", ""):
                with self.subTest(sym=sym, new=new):
                    mut = good.replace(f"# CONFIG_{sym} is not set\n",
                                       new + "\n" if new else "", 1)
                    self.assertNotEqual(mut, good)
                    self.assertTrue(errors_of(mut))

    def test_pin_falso_em_comentario_e_duplicado_barram(self):
        good = TEXTS["rodin_defconfig"]
        fake = good.replace(
            "# CONFIG_POWER_RESET_QCOM_PON is not set",
            "# CONFIG_POWER_RESET_QCOM_PON is not set (comentario)", 1)
        self.assertTrue(errors_of(fake))
        dup = good.replace(
            "# CONFIG_POWER_RESET_XGENE is not set\n",
            "# CONFIG_POWER_RESET_XGENE is not set\n"
            "# CONFIG_POWER_RESET_MT6323 is not set\n", 1)
        self.assertTrue(errors_of(dup))


if __name__ == "__main__":
    unittest.main()
