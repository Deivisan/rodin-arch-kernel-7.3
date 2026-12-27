#!/usr/bin/env python3
"""Mutantes do ratchet de compatibles: cada um obrigado a falhar."""
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts/ci/check-rodin-compatible-ratchet.py"
BASELINE = ROOT / "scripts/ci/rodin-compatible-sem-schema.tsv"


class RatchetTest(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        for rel in ("arch/arm64/boot/dts/mediatek",
                    "Documentation/devicetree/bindings/x",
                    "scripts/ci"):
            (self.tmp / rel).mkdir(parents=True)
        dts = self.tmp / "arch/arm64/boot/dts/mediatek"
        (dts / "mt6899-rodin.dts").write_text(
            '/ { compatible = "xiaomi,rodin"; };\n')
        (dts / "mt6899-x.dtsi").write_text(
            'a { compatible = "mediatek,mt6899-i2c";\n'
            '    regulator-compatible = "VA12_1"; };\n')
        (self.tmp / "Documentation/devicetree/bindings/x/i2c.yaml").write_text(
            "properties:\n  compatible:\n    const: mediatek,mt6899-i2c\n")
        self.base = self.tmp / "scripts/ci/base.tsv"
        self.base.write_text(
            "# cobertura-minima-casados: 1\n"
            "xiaomi,rodin\trodin-novo\tboard\n")

    def run_checker(self):
        return subprocess.run(
            [sys.executable, str(CHECKER), "--root", str(self.tmp),
             "--baseline", "scripts/ci/base.tsv"],
            capture_output=True, text=True)

    def test_limpo_passa_e_regulator_nao_conta(self):
        r = self.run_checker()
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_novo_sem_schema_falha(self):
        p = self.tmp / "arch/arm64/boot/dts/mediatek/mt6899-x.dtsi"
        p.write_text(p.read_text() + 'b { compatible = "acme,novo"; };\n')
        r = self.run_checker()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("acme,novo", r.stderr)

    def test_baseline_obsoleta_falha(self):
        self.base.write_text(self.base.read_text() +
                             "acme,sumiu\trodin-novo\tboard\n")
        r = self.run_checker()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("obsoleta", r.stderr)

    def test_cobrir_sem_apagar_linha_falha(self):
        (self.tmp / "Documentation/devicetree/bindings/x/board.yaml").write_text(
            "properties:\n  compatible:\n    const: xiaomi,rodin\n")
        r = self.run_checker()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("xiaomi,rodin", r.stderr)

    def test_piso_errado_falha(self):
        self.base.write_text(self.base.read_text().replace(": 1", ": 0"))
        self.assertNotEqual(self.run_checker().returncode, 0)

    def test_baseline_real_categorias(self):
        cats = [ln.split("\t")[1] for ln in BASELINE.read_text().splitlines()
                if ln and not ln.startswith("#")]
        self.assertEqual(len(cats), 15)  # +mt6363-auxadc upstream noite-0932  # noite-0012 lane04: -14 rodin-novo cobertos
        self.assertEqual(cats.count("upstream"), 10)
        self.assertEqual(cats.count("generico"), 5)
        self.assertEqual(cats.count("rodin-novo"), 0)


if __name__ == "__main__":
    unittest.main()
