#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Mutantes da guarda sens-term-chg (lane10 noite-0621, NAO-FLASHABLE).

Cada mutante remove/flipa uma peca (objeto, overlay, injecao, pin,
assert not-linked, chamada da guarda) e tem que reprovar; o estado
real do repo tem que passar. Mutacao em memoria: check() e puro.
"""
import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "check_sens_term_chg",
    ROOT / "scripts" / "check-rodin-sens-term-chg-build.py")
checker = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(checker)


class SensTermChgBuildTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.texts = checker.load(ROOT)

    def mutant(self, key, old, new=""):
        texts = dict(self.texts)
        self.assertIn(old, texts[key], f"mutante sem alvo: {old!r}")
        texts[key] = texts[key].replace(old, new, 1)
        return texts

    def test_real_passa(self):
        self.assertEqual(checker.check(self.texts), [])

    def test_mutante_remove_objeto(self):
        for obj in checker.OBJECTS:
            with self.subTest(obj=obj):
                texts = self.mutant("mini", f"\t{obj}\n")
                self.assertTrue(checker.check(texts))

    def test_mutante_remove_overlay(self):
        for src in ("drivers/power/supply/mt6363-charger-rodin.c",
                    "drivers/iio/sensors/rodin-mt6899-sensors.c",
                    "include/rodin/failclosed_probe.h"):
            with self.subTest(src=src):
                # apaga todas as mencoes: cp/checkpatch somem juntos
                texts = dict(self.texts)
                texts["mini"] = texts["mini"].replace(src, "removido.c")
                self.assertTrue(checker.check(texts))

    def test_mutante_remove_injecao(self):
        for frag in checker.INJECT_FRAGMENTS:
            with self.subTest(frag=frag):
                texts = dict(self.texts)
                texts["inject"] = texts["inject"].replace(frag, "x")
                self.assertTrue(checker.check(texts))

    def test_mutante_flip_pin(self):
        for pin in checker.DEFCONFIG_PINS:
            with self.subTest(pin=pin):
                if "is not set" in pin:
                    flipped = pin.replace("# CONFIG_", "CONFIG_") \
                                 .replace(" is not set", "=y")
                else:
                    flipped = "# " + pin.split("=")[0] + " is not set"
                texts = self.mutant("defconfig", pin, flipped)
                self.assertTrue(checker.check(texts))

    def test_mutante_remove_assert_not_linked(self):
        for probe in checker.NOT_LINKED_PROBES:
            with self.subTest(probe=probe):
                texts = dict(self.texts)
                texts["mini"] = texts["mini"].replace(probe, "removido")
                self.assertTrue(checker.check(texts))

    def test_mutante_guarda_orfa(self):
        texts = dict(self.texts)
        texts["mini"] = texts["mini"].replace(
            "check-rodin-sens-term-chg-build.py", "removido.py")
        self.assertTrue(checker.check(texts))

    def test_mutante_makefile_fragmento(self):
        texts = self.mutant("mkfrag_sensors",
                            "sensors/rodin-mt6899-sensors.o",
                            "rodin-mt6899-sensors.o")
        self.assertTrue(checker.check(texts))


if __name__ == "__main__":
    unittest.main()
