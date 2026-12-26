#!/usr/bin/env python3
"""Lane1898: hwmon estrangeiro residual fail-closed (NAO-FLASHABLE).

Furo novo sobre a 1820: a regex dela nao casa HWMON_VID/
HWMON_DEBUG_CHIP (HWMON_*), I8K/MAX31827 nao tem prefixo SENSORS_,
e default/select (THERMAL_HWMON, SENSORS_CROS_EC/IBMPOWERNV/
SPD5118_DETECT, select HWMON_VID) religava sem pin nem espelho.
Anti-Skipped: arquivo ausente FALHA no setUp, zero skipTest.
"""
import importlib.util
import pathlib
import re
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts/check-rodin-hwmon-estrangeiro.py"
FRAGMENTO = ROOT / "arch/arm64/configs/rodin-73-hwmon-ext.config"
REGEX_1820 = re.compile(
    r"^CONFIG_(HWMON|THERMAL_HWMON|SENSORS_[A-Z0-9_]+)=[ym]$", re.M)


def carrega_checker():
    spec = importlib.util.spec_from_file_location("hwmon_ext", CHECKER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class HwmonEstrangeiro(unittest.TestCase):
    def setUp(self):
        # Anti-Skipped: ausente = FAIL, nunca skip.
        for p in (CHECKER, FRAGMENTO,
                  ROOT / "arch/arm64/configs/rodin_defconfig",
                  ROOT / "arch/arm64/configs/seed-off.config",
                  ROOT / "scripts/ci/mini-build.sh",
                  ROOT / "scripts/build-rodin-dtb.sh"):
            self.assertTrue(p.is_file() and p.stat().st_size > 0, str(p))
        self.ck = carrega_checker()
        pins = "".join(f"# CONFIG_{p} is not set\n" for p in self.ck.PINS)
        self.base = dict(
            defconfig="CONFIG_ARCH_MEDIATEK=y\nCONFIG_FANOTIFY=y\n" + pins,
            seed="CONFIG_ARCH_MEDIATEK=y\nCONFIG_FANOTIFY=y\n" + pins,
            fragmento=pins,
            fragmentos={"rodin-73-power-failclosed.config":
                        "# CONFIG_REGULATOR_FAN53555 is not set\n"},
            mini=self.ck.WIRING_MINI + "\n" + self.ck.GUARD_MARKER + "\n",
            dtb_sh=self.ck.WIRING_DTB + "\n",
            dts={"mt6899-rodin.dts":
                 'compatible = "mediatek,mt6577-uart";\n'},
        )

    def erros(self, **mut):
        kw = dict(self.base)
        kw.update(mut)
        return self.ck.check_texts(**kw)

    def test_arvore_real_passa(self):
        r = subprocess.run([sys.executable, str(CHECKER), "--root", str(ROOT)],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("hwmon-estrangeiro OK", r.stdout)

    def test_sintetico_passa_e_fanotify_nao_e_fan(self):
        self.assertEqual(self.erros(), [])

    def test_furo_1820_hwmon_underscore(self):
        # A regex da 1820 deixava os dois passarem; o checker nao.
        for sym in ("HWMON_VID", "HWMON_DEBUG_CHIP", "I8K", "MAX31827"):
            self.assertIsNone(REGEX_1820.search(f"CONFIG_{sym}=y\n"), sym)
            mut = self.base["defconfig"].replace(
                f"# CONFIG_{sym} is not set", f"CONFIG_{sym}=y")
            self.assertTrue(self.erros(defconfig=mut), sym)

    def test_default_select_ligado_falha(self):
        for sym in ("HWMON", "THERMAL_HWMON", "SENSORS_CROS_EC",
                    "SENSORS_IBMPOWERNV", "SENSORS_SPD5118_DETECT",
                    "SENSORS_GPIO_FAN", "SENSORS_PWM_FAN"):
            mut = self.base["seed"].replace(
                f"# CONFIG_{sym} is not set", f"CONFIG_{sym}=m")
            self.assertTrue(self.erros(seed=mut), sym)

    def test_espelho_seed_e_fragmento(self):
        sem = self.base["seed"].replace(
            "# CONFIG_HWMON_VID is not set\n", "")
        self.assertTrue(self.erros(seed=sem))
        flip = self.base["fragmento"].replace(
            "# CONFIG_THERMAL_HWMON is not set", "CONFIG_THERMAL_HWMON=y")
        self.assertTrue(self.erros(fragmento=flip))
        self.assertTrue(self.erros(fragmento=""))

    def test_substring_comentario_e_prefixo(self):
        # Comentario com o texto do pin nao conta como pin.
        mut = self.base["defconfig"].replace(
            "# CONFIG_HWMON is not set\n",
            "# nota: # CONFIG_HWMON is not set (so comentario)\n")
        self.assertTrue(self.erros(defconfig=mut))
        # Pin de HWMON_VID nao satisfaz HWMON (prefixo != simbolo).
        mut = self.base["defconfig"].replace(
            "# CONFIG_HWMON is not set\n", "")
        self.assertIn("CONFIG_HWMON_VID", mut)
        self.assertTrue(self.erros(defconfig=mut))

    def test_censo_simbolo_novo_e_allowlist(self):
        novo = dict(self.base["fragmentos"])
        novo["rodin-73-x.config"] = "CONFIG_SENSORS_TMP102=m\n"
        self.assertTrue(self.erros(fragmentos=novo))
        lig = self.base["defconfig"] + "CONFIG_REGULATOR_FAN53555=y\n"
        self.assertTrue(self.erros(defconfig=lig))
        arch = self.base["defconfig"] + "CONFIG_ARCH_QCOM=y\n"
        self.assertTrue(self.erros(defconfig=arch))

    def test_checker_orfao_e_guarda(self):
        self.assertTrue(self.erros(mini=self.ck.GUARD_MARKER + "\n"))
        self.assertTrue(self.erros(mini=self.ck.WIRING_MINI + "\n"))
        self.assertTrue(self.erros(dtb_sh="echo sem wiring\n"))

    def test_dts_compatible_vs_comentario(self):
        self.assertTrue(self.erros(dts={
            "x.dtsi": 'fan { compatible = "gpio-fan"; };\n'}))
        self.assertEqual(self.erros(dts={
            "x.dtsi": "/* sem gpio-fan nem hwmon aqui */\n"
                      'compatible = "mediatek,mt6577-uart";\n'}), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
