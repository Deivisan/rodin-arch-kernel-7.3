#!/usr/bin/env python3
"""Lane1820: hwmon fail-closed no mini-build (NAO-FLASHABLE, HW=0).

Furo: CONFIG_HWMON e menuconfig "default y" upstream (7.3.11
drivers/hwmon/Kconfig) e THERMAL_HWMON tambem e "default y"
(depends HWMON, THERMAL=y no rodin). Apagar o pin
"# CONFIG_HWMON is not set" do rodin_defconfig ligava os dois no
olddefconfig e o loop generico do mini-build passava, porque ele
so confere linhas presentes no defconfig. Sem driver hwmon nem
sensor provado no rodin (zero drivers/hwmon, zero no hwmon/fan
no DTS), hwmon tem que ficar off de forma explicita e provada
no .config resolvido, nao por ausencia.
"""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
MINI = ROOT / "scripts/ci/mini-build.sh"
DEFCONFIG = ROOT / "arch/arm64/configs/rodin_defconfig"
PIN = "# CONFIG_HWMON is not set"
LIGADO = re.compile(
    r"^CONFIG_(HWMON|THERMAL_HWMON|SENSORS_[A-Z0-9_]+)=[ym]$", re.M)
DTB_PROIBIDO = re.compile(r'compatible = "[^"]*(hwmon|fan)', re.I)


def guard_defconfig(texto):
    """Pin exato obrigatorio: delecao/flip = FAIL (default y religa)."""
    return PIN in texto.splitlines()


def guard_config(texto):
    """Not-set exato presente e nenhum filho ligado por default/select."""
    return PIN in texto.splitlines() and not LIGADO.search(texto)


def guard_dtb(texto):
    return not DTB_PROIBIDO.search(texto)


class HwmonFailClosed(unittest.TestCase):
    def test_mini_build_tem_as_tres_guardas(self):
        mini = MINI.read_text()
        self.assertIn('grep -qxF "# CONFIG_HWMON is not set" "$DEFCONFIG"',
                      mini)
        self.assertIn('grep -qxF "# CONFIG_HWMON is not set" "$OUT/.config"',
                      mini)
        self.assertIn("CONFIG_(HWMON|THERMAL_HWMON|SENSORS_", mini)
        self.assertIn('compatible = "[^"]*(hwmon|fan)', mini)

    def test_defconfig_atual_passa(self):
        self.assertTrue(guard_defconfig(DEFCONFIG.read_text()))

    def test_negativos_defconfig(self):
        base = DEFCONFIG.read_text()
        for mut in (base.replace(PIN + "\n", "", 1),
                    base.replace(PIN, "CONFIG_HWMON=y", 1),
                    base.replace(PIN, "CONFIG_HWMON=m", 1)):
            self.assertFalse(guard_defconfig(mut))

    def test_negativos_config_resolvido(self):
        self.assertTrue(guard_config(PIN + "\nCONFIG_THERMAL=y\n"))
        for mut in ("CONFIG_HWMON=y\nCONFIG_THERMAL_HWMON=y\n",
                    "CONFIG_HWMON=m\n",
                    PIN + "\nCONFIG_THERMAL_HWMON=y\n",
                    PIN + "\nCONFIG_SENSORS_TMP102=m\n",
                    "CONFIG_THERMAL=y\n"):  # ausencia != off (default y)
            self.assertFalse(guard_config(mut), mut)

    def test_negativos_dtb(self):
        self.assertTrue(guard_dtb(
            'compatible = "mediatek,mt6577-uart";'))
        for mut in ('compatible = "gpio-fan";',
                    'compatible = "acme,hwmon-sensor";'):
            self.assertFalse(guard_dtb(mut), mut)


if __name__ == "__main__":
    unittest.main(verbosity=2)
