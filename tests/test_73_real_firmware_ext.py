#!/usr/bin/env python3
"""Firmware estrangeiro residual (lane1857, NAO-FLASHABLE, HW=0).

O rodin (MT6899) nao tem coreboot nem Chrome EC: nenhum no
google,cros-ec no DTS. O seed arm64/GKI deixou o cluster
GOOGLE_FIRMWARE/CHROME_PLATFORMS/CROS_EC ligado (=y/=m) no
defconfig e no espelho seed-off, e nenhum checker/mini-build
olhava para ele -- simbolo resolvendo no Kconfig era PASS.

Contrato: cada simbolo do cluster tem pin off EXATO
("# CONFIG_X is not set", linha inteira, uma unica vez) nos
dois arquivos; =y/=m, ausencia, duplicado ou pin falso em
comentario (substring) e FAIL. A guarda espelhada vive no
scripts/ci/mini-build.sh (preflight, antes de fetch/build).
"""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
CONFIGS = (
    ROOT / "arch/arm64/configs/rodin_defconfig",
    ROOT / "arch/arm64/configs/seed-off.config",
)
SYMS = (
    "GOOGLE_FIRMWARE",
    "GOOGLE_CBMEM",
    "GOOGLE_COREBOOT_TABLE",
    "CHROME_PLATFORMS",
    "CROS_EC",
    "CROS_EC_I2C",
    "CROS_EC_RPMSG",
    "CROS_EC_SPI",
    "CROS_KBD_LED_BACKLIGHT",
    "CROS_EC_CHARDEV",
    "KEYBOARD_CROS_EC",
    "I2C_CROS_EC_TUNNEL",
    "EXTCON_USBC_CROS_EC",
    "PWM_CROS_EC",
)


def check_config_text(text):
    """Erros do cluster num texto de config (linha exata, nao substring)."""
    lines = text.splitlines()
    errors = []
    for sym in SYMS:
        pin = "# CONFIG_%s is not set" % sym
        if lines.count(pin) != 1:
            errors.append("%s: pin off exato x%d (esperado 1)"
                          % (sym, lines.count(pin)))
        for line in lines:
            if re.fullmatch(r"CONFIG_%s=[ym]" % sym, line):
                errors.append("%s: ligado (%s)" % (sym, line))
    return errors


def good_text():
    return "\n".join("# CONFIG_%s is not set" % s for s in SYMS) + "\n"


class FirmwareExtTest(unittest.TestCase):
    def test_defconfig_e_seed_off_pinados(self):
        for cfg in CONFIGS:
            errors = check_config_text(cfg.read_text())
            self.assertEqual(errors, [], "%s: %s" % (cfg.name, errors))

    def test_sem_provider_no_dts(self):
        dts = (ROOT / "arch/arm64/boot/dts/mediatek"
               / "mt6899-rodin.dts").read_text()
        self.assertNotIn("cros-ec", dts)
        self.assertNotIn("google,", dts)

    def test_guarda_no_mini_build(self):
        sh = (ROOT / "scripts/ci/mini-build.sh").read_text()
        for sym in SYMS:
            self.assertRegex(sh, r"(?<![A-Z0-9_])%s(?![A-Z0-9_])" % sym,
                             "mini-build sem %s" % sym)
        self.assertIn('grep -qxF "# CONFIG_$sym is not set"', sh)
        self.assertIn("seed-off.config", sh)

    def test_mutacoes_falham(self):
        self.assertEqual(check_config_text(good_text()), [])
        # religado =y / =m
        for val in ("y", "m"):
            bad = good_text().replace(
                "# CONFIG_CROS_EC is not set", "CONFIG_CROS_EC=%s" % val)
            self.assertTrue(check_config_text(bad), val)
        # pin falso em comentario (substring) sem pin real
        bad = good_text().replace(
            "# CONFIG_GOOGLE_FIRMWARE is not set",
            "# nota: # CONFIG_GOOGLE_FIRMWARE is not set (depois)")
        self.assertTrue(check_config_text(bad))
        # pin real + religado depois (duplicidade nao salva)
        bad = good_text() + "CONFIG_CHROME_PLATFORMS=y\n"
        self.assertTrue(check_config_text(bad))
        # ausencia total (default/select religaria invisivel)
        bad = good_text().replace("# CONFIG_PWM_CROS_EC is not set\n", "")
        self.assertTrue(check_config_text(bad))
        # duplicado
        bad = good_text() + "# CONFIG_CROS_EC_SPI is not set\n"
        self.assertTrue(check_config_text(bad))


if __name__ == "__main__":
    unittest.main()
