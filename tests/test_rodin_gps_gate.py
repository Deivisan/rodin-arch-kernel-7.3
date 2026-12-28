#!/usr/bin/env python3
"""RED/GREEN + mutantes do gate GPS connsys (rodin 7.3, HW=0).

GREEN: checker passa na arvore real e o harness host (parser com
limites + fuzz leve deterministico) compila e passa.
RED: cada mutante abaixo tem que ser morto pelo checker.
"""
import importlib.util
import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "check_rodin_gps_gate", ROOT / "scripts/check-rodin-gps-gate.py")
checker = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(checker)


def real_texts():
    return {rel: (ROOT / rel).read_text() for rel in checker.FILES}


class GpsGateTest(unittest.TestCase):
    def test_green_checker(self):
        self.assertEqual(checker.check_texts(real_texts()), [])

    def test_green_host_harness_fuzz(self):
        with tempfile.TemporaryDirectory() as td:
            exe = pathlib.Path(td) / "host_test_rodin_gps_gate"
            build = subprocess.run(
                ["cc", "-std=c11", "-Wall", "-Wextra", "-Werror",
                 "-o", str(exe),
                 str(ROOT / "drivers/gnss/rodin-gps-gate.c"),
                 str(ROOT / "tests/host_test_rodin_gps_gate.c")],
                capture_output=True, text=True, timeout=60)
            self.assertEqual(build.returncode, 0, build.stderr)
            run = subprocess.run([str(exe)], capture_output=True,
                                 text=True, timeout=60)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            self.assertIn("RODIN_GPS_GATE_TEST_OK", run.stdout)
            self.assertIn("fuzz accepted=", run.stdout)

    def assert_mutant_dead(self, rel, old, new):
        txt = real_texts()
        self.assertIn(old, txt[rel], f"mutante sem alvo em {rel}")
        txt[rel] = txt[rel].replace(old, new, 1)
        self.assertNotEqual(checker.check_texts(txt), [],
                            f"mutante sobreviveu: {rel} {old!r}->{new!r}")

    def test_mutants(self):
        h, c, drv = checker.GATE_H, checker.GATE_C, checker.DRIVER_C
        # 1: flip de constante do gate (HW medido sem prova)
        self.assert_mutant_dead(
            h, "#define RODIN_GPS_HW_MEASURED\t\t0",
            "#define RODIN_GPS_HW_MEASURED\t\t1")
        # 2: probe deixa de chamar o gate
        self.assert_mutant_dead(
            drv, "rc = rodin_gps_gate_check(&st);", "rc = 0;")
        # 3: probe ganha caminho de sucesso
        self.assert_mutant_dead(
            drv, "return -EPERM;\n}\n\nstatic void rodin_gps_remove",
            "return 0;\n}\n\nstatic void rodin_gps_remove")
        # 4: actuacao devolve sucesso em vez do gate
        self.assert_mutant_dead(
            c, "return rodin_gps_gate_check(&st);", "return 0;")
        # 5: teto do parser afrouxado
        self.assert_mutant_dead(
            h, "#define RODIN_GPS_MSG_MAX_LEN\t\t64",
            "#define RODIN_GPS_MSG_MAX_LEN\t\t4096")
        # 6: compatible inventado / bind no DTS
        self.assert_mutant_dead(
            drv, '.name = "rodin-gps",',
            '.name = "rodin-gps", .of_match_table = NULL,')
        # 7: chamada proibida (firmware) no driver
        self.assert_mutant_dead(
            drv, "rc = rodin_gps_gate_check(&st);",
            "rc = request_firmware(NULL, NULL, NULL);")
        # 8: config habilitada no fragmento
        self.assert_mutant_dead(
            checker.FRAG, "# CONFIG_RODIN_GPS_GATE is not set",
            "CONFIG_RODIN_GPS_GATE=y")
        # 9: Kconfig com default y
        self.assert_mutant_dead(
            checker.KCONFIG, "\tdepends on ARCH_MEDIATEK || COMPILE_TEST",
            "\tdepends on ARCH_MEDIATEK || COMPILE_TEST\n\tdefault y")
        # 10: Makefile desliga o objeto do gate
        self.assert_mutant_dead(
            checker.MAKEFILE,
            "obj-$(CONFIG_RODIN_GPS_GATE) += rodin-gps-gate.o "
            "rodin-gps-driver.o",
            "obj-$(CONFIG_RODIN_GPS_GATE) += rodin-gps-driver.o")


if __name__ == "__main__":
    unittest.main()
