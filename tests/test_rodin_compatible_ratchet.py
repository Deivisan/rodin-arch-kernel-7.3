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
UPSTREAM = ROOT / "scripts/ci/rodin-compatible-upstream-schema.tsv"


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
        self.up = self.tmp / "scripts/ci/up.tsv"
        self.up.write_text("# compatible\tcaminho\tfechamento\n")

    def run_checker(self):
        return subprocess.run(
            [sys.executable, str(CHECKER), "--root", str(self.tmp),
             "--baseline", "scripts/ci/base.tsv",
             "--upstream", "scripts/ci/up.tsv"],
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

    def test_upstream_forte_fecha_e_sobe_piso(self):
        self.base.write_text("# cobertura-minima-casados: 2\n")
        self.up.write_text(
            "xiaomi,rodin\tarm/xiaomi,rodin.yaml\t"
            "unevaluatedProperties:false\n")
        r = self.run_checker()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("upstream=1", r.stdout)

    def test_mutante_upstream_fraco_falha(self):
        self.up.write_text(
            "xiaomi,rodin\tarm/xiaomi,rodin.yaml\t"
            "additionalProperties:true\n")
        r = self.run_checker()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("fraco", r.stderr)

    def test_mutante_upstream_duplicado_local_falha(self):
        self.up.write_text(
            "mediatek,mt6899-i2c\ti2c/mediatek,i2c.yaml\t"
            "additionalProperties:false\n")
        r = self.run_checker()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("duplicado local", r.stderr)

    def test_mutante_upstream_na_baseline_e_obsoleto_falha(self):
        self.up.write_text(
            "xiaomi,rodin\tarm/xiaomi,rodin.yaml\t"
            "additionalProperties:false\n"
            "acme,sumiu\tx/acme.yaml\tadditionalProperties:false\n")
        r = self.run_checker()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("tambem na baseline", r.stderr)
        self.assertIn("obsoleto", r.stderr)

    def test_mutante_upstream_ausente_falha(self):
        self.up.unlink()
        r = self.run_checker()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("ausente", r.stderr)

    def test_baseline_real_categorias(self):
        cats = [ln.split("\t")[1] for ln in BASELINE.read_text().splitlines()
                if ln and not ln.startswith("#")]
        self.assertEqual(len(cats), 2)  # lane4-1156: 13 fechados via upstream
        self.assertEqual(cats.count("upstream"), 0)
        self.assertEqual(cats.count("generico"), 2)
        self.assertEqual(cats.count("rodin-novo"), 0)
        ups = [ln for ln in UPSTREAM.read_text().splitlines()
               if ln and not ln.startswith("#")]
        self.assertEqual(len(ups), 12)  # mt6985-uart-dma virou binding local (manifesto39)


if __name__ == "__main__":
    unittest.main()
