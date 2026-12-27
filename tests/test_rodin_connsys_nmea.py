#!/usr/bin/env python3
# C-GPS: parser NMEA puro do GPS connsys MT6899 (rodin, 7.3).
# NAO-FLASHABLE, HW=0. Compila parser+harness com o cc do host e
# executa casos validos/invalidos + dupla posse power/clock;
# mutacoes (checksum desligado, posse dupla aceita) TEM que falhar.
# Guardas de fonte: sem UART/firmware/regulator/clock/MMIO e sem
# simbolo da familia CONFIG_GNSS* (pin do check-rodin-gps-connsys).
import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
GNSS = ROOT / "drivers" / "gnss"
PARSER = GNSS / "rodin-connsys-nmea.c"
HEADER = GNSS / "rodin-connsys-nmea.h"
HARNESS = GNSS / "rodin-connsys-nmea-test.c"
FRAG = ROOT / "arch/arm64/configs/rodin-73-gps-nmea.config"

BANNED = ("request_firmware", "ioremap", "regulator_", "clk_",
          "tty_", "uart", "power-domains", "of_device", "platform_driver")


def build_and_run(parser_src, tmp):
    src = pathlib.Path(tmp) / "parser.c"
    src.write_text(parser_src)
    exe = pathlib.Path(tmp) / "nmea-test"
    cc = subprocess.run(
        ["cc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-O2",
         "-I", str(GNSS), "-o", str(exe), str(src), str(HARNESS)],
        capture_output=True, text=True)
    if cc.returncode != 0:
        return cc
    return subprocess.run([str(exe)], capture_output=True, text=True)


class RodinConnsysNmeaTest(unittest.TestCase):
    def test_parser_harness_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = build_and_run(PARSER.read_text(), tmp)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("RODIN_NMEA_TEST_OK", r.stdout)

    def test_mutation_checksum_off_fails(self):
        src = PARSER.read_text()
        mut = src.replace(
            "if (checksum != (u8)((hi << 4) | lo))", "if (0)")
        self.assertNotEqual(mut, src)
        with tempfile.TemporaryDirectory() as tmp:
            r = build_and_run(mut, tmp)
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_mutation_double_ownership_accepted_fails(self):
        src = PARSER.read_text()
        mut = src.replace(
            "if (power_claims != RODIN_CONNSYS_OWNER_NONE &&\n"
            "\t    power_claims != RODIN_CONNSYS_OWNER_COMBO)",
            "if (0)")
        self.assertNotEqual(mut, src)
        with tempfile.TemporaryDirectory() as tmp:
            r = build_and_run(mut, tmp)
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_no_transport_power_or_firmware_surface(self):
        for path in (PARSER, HEADER):
            text = path.read_text()
            for token in BANNED:
                self.assertNotIn(token, text, f"{token} em {path.name}")

    def test_config_pinned_off_outside_gnss_family(self):
        frag = FRAG.read_text()
        self.assertIn("# CONFIG_RODIN_CONNSYS_NMEA is not set", frag)
        self.assertNotIn("CONFIG_GNSS", frag)
        kconfig = (GNSS / "Kconfig.rodin-connsys-nmea").read_text()
        self.assertIn("config RODIN_CONNSYS_NMEA", kconfig)
        self.assertNotIn("default y", kconfig)
        self.assertNotIn("default m", kconfig)


if __name__ == "__main__":
    unittest.main()
