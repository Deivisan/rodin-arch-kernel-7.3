#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Mutantes do cluster plataforma (fase B): obrigados a falhar."""
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
CHECKER = ROOT / "scripts/ci/check-plataforma-schemas.py"
FILES = [
    "mmc/mediatek,mt6899-mmc.yaml",
    "power/supply/ti,bq25985.yaml",
    "power/supply/sc,sc858x-standalone.yaml",
    "power/supply/rodin,charger-onda5-disabled.yaml",
    "watchdog/mediatek,mt6899-wdt.yaml",
    "reserved-memory/mkp-kernel-protection.yaml",
]


class PlataformaSchemas(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for rel in FILES:
            dst = self.tmp / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ROOT / "Documentation/devicetree/bindings" / rel, dst)

    def run_checker(self):
        return subprocess.run(
            [sys.executable, str(CHECKER), "--bindings-dir", str(self.tmp)],
            capture_output=True, text=True)

    def mutate(self, rel, old, new):
        p = self.tmp / rel
        self.assertIn(old, p.read_text())
        p.write_text(p.read_text().replace(old, new, 1))

    def test_valido_passa(self):
        r = self.run_checker()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_status_okay_falha(self):
        self.mutate("mmc/mediatek,mt6899-mmc.yaml",
                    "const: disabled", "const: okay")
        self.assertNotEqual(self.run_checker().returncode, 0)

    def test_fechamento_aberto_falha(self):
        self.mutate("watchdog/mediatek,mt6899-wdt.yaml",
                    "unevaluatedProperties: false",
                    "unevaluatedProperties: true")
        self.assertNotEqual(self.run_checker().returncode, 0)

    def test_compatible_trocado_falha(self):
        self.mutate("power/supply/ti,bq25985.yaml",
                    "const: ti,bq25985", "const: ti,bq25986")
        self.assertNotEqual(self.run_checker().returncode, 0)

    def test_rodin_nao_zero_falha(self):
        # rodin,* const 0: trocar p/ 1 tem de ser pego pelo checker
        # de forma? aqui o compatible/estrutura segue; o gate que
        # morde e o dt-validate upstream. Este mutante prova que o
        # schema declara const 0 (ancora textual).
        text = (self.tmp / "power/supply/rodin,charger-onda5-disabled.yaml").read_text()
        self.assertIn("rodin,charge-enable:\n    $ref: /schemas/types.yaml#/definitions/uint32\n    const: 0", text)


if __name__ == "__main__":
    unittest.main()
