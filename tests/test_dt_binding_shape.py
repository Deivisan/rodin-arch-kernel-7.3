"""Mutantes do gate dt-binding fase A: cada mutacao TEM que falhar
nomeando o binding. Fixture autoral minima (sem arvore kernel)."""
import os
import pathlib
import re
import shutil
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts/ci/check-binding-shape.py"

STRONG = """\
$id: http://devicetree.org/schemas/test/strong.yaml#
$schema: http://devicetree.org/meta-schemas/core.yaml#
title: fixture forte
maintainers: [Fixture <fixture@example.invalid>]
properties:
  compatible: {const: "test,strong"}
  reg: {maxItems: 1}
required: [compatible, reg]
unevaluatedProperties: false
examples:
  - |
    node@0 {
        compatible = "test,strong";
        reg = <0 0x1000>;
        status = "disabled";
    };
"""

WEAK = """\
$id: http://devicetree.org/schemas/test/weak.yaml#
$schema: http://devicetree.org/meta-schemas/core.yaml#
title: fixture fraca
maintainers: [Fixture <fixture@example.invalid>]
properties:
  compatible: {const: "test,weak"}
required: [compatible]
additionalProperties: false
examples:
  - |
    node { compatible = "test,weak"; status = "disabled"; };
"""


class DtBindingShapeTest(unittest.TestCase):
    _seq = 0

    def run_checker(self, files, exceptions="", today="2026-12-26"):
        type(self)._seq += 1
        base = ROOT / ".dtbs-out" / f"test-{os.getpid()}-{self._seq}"
        shutil.rmtree(base, ignore_errors=True)
        base.mkdir(parents=True)
        self.addCleanup(shutil.rmtree, base, ignore_errors=True)
        for rel, text in files.items():
            p = base / "bindings" / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text)
        (base / "expected.txt").write_text(
            "\n".join(sorted(files)) + "\n")
        (base / "exceptions.txt").write_text(exceptions)
        return subprocess.run(
            [sys.executable, "-B", str(CHECKER),
             "--bindings-dir", str(base / "bindings"),
             "--expected", str(base / "expected.txt"),
             "--exceptions", str(base / "exceptions.txt"),
             "--today", today],
            capture_output=True, text=True)

    def test_fixture_valida_passa(self):
        r = self.run_checker(
            {"test/strong.yaml": STRONG, "test/weak.yaml": WEAK},
            "test/weak.yaml\tfixture\texpira:2027-01-31\n")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_mutante_sem_examples_falha(self):
        mut = STRONG.split("examples:")[0]
        r = self.run_checker({"test/strong.yaml": mut})
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("test/strong.yaml", r.stderr)
        self.assertIn("sem examples", r.stderr)

    def test_mutante_fechamento_aberto_falha(self):
        mut = STRONG.replace("unevaluatedProperties: false",
                             "unevaluatedProperties: true")
        r = self.run_checker({"test/strong.yaml": mut})
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("fechamento aberto", r.stderr)

    def test_mutante_fraco_sem_excecao_falha(self):
        r = self.run_checker({"test/weak.yaml": WEAK})
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("sem excecao nomeada", r.stderr)

    def test_mutante_excecao_vencida_falha(self):
        r = self.run_checker(
            {"test/weak.yaml": WEAK},
            "test/weak.yaml\tfixture\texpira:2026-01-01\n")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("VENCIDA", r.stderr)

    def test_mutante_id_errado_falha(self):
        mut = STRONG.replace("test/strong.yaml", "test/outro.yaml")
        r = self.run_checker({"test/strong.yaml": mut})
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("$id != caminho", r.stderr)

    def test_mutante_example_okay_falha(self):
        mut = STRONG.replace('status = "disabled"', 'status = "okay"')
        r = self.run_checker({"test/strong.yaml": mut})
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("example com status okay", r.stderr)

    def test_mutante_example_okay_sem_espaco_falha(self):
        for status in ('status="okay"', 'status = "ok"'):
            mut = STRONG.replace('status = "disabled"', status)
            r = self.run_checker({"test/strong.yaml": mut})
            self.assertNotEqual(r.returncode, 0, status)
            self.assertIn("example com status okay", r.stderr)

    def test_mutante_required_sem_compatible_falha(self):
        mut = STRONG.replace("required: [compatible, reg]",
                             "required: [reg]")
        r = self.run_checker({"test/strong.yaml": mut})
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("required sem compatible", r.stderr)

    def test_mutante_compatible_primario_duplicado_falha(self):
        outro = STRONG.replace("test/strong.yaml", "test/outro.yaml")
        r = self.run_checker({"test/strong.yaml": STRONG,
                              "test/outro.yaml": outro})
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("compatible primario duplicado", r.stderr)
        self.assertIn("test/strong.yaml", r.stderr)

    def test_fallback_syscon_repetido_passa(self):
        def syscon(name):
            return (STRONG
                    .replace("test/strong.yaml", f"test/{name}.yaml")
                    .replace('compatible: {const: "test,strong"}',
                             'compatible: {items: [{const: "test,'
                             + name + '"}, {const: syscon}]}')
                    .replace('compatible = "test,strong";',
                             'compatible = "test,' + name
                             + '", "syscon";'))
        r = self.run_checker({"test/a.yaml": syscon("a"),
                              "test/b.yaml": syscon("b")})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_mutante_chave_yaml_duplicada_falha(self):
        # residuo real mt6368/mt6685: status 2x em properties.
        mut = STRONG.replace(
            "  reg: {maxItems: 1}\n",
            "  reg: {maxItems: 1}\n  status: {const: disabled}\n"
            "  status: {const: okay}\n")
        r = self.run_checker({"test/strong.yaml": mut})
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("chave YAML duplicada", r.stderr)

    def test_mutante_required_duplicado_falha(self):
        mut = STRONG.replace("required: [compatible, reg]",
                             "required: [compatible, reg, reg]")
        r = self.run_checker({"test/strong.yaml": mut})
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("required duplicado", r.stderr)

    def test_mutante_required_string_falha(self):
        mut = STRONG.replace("required: [compatible, reg]",
                             "required: compatible")
        r = self.run_checker({"test/strong.yaml": mut})
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("required nao e lista", r.stderr)

    def test_mutante_example_compatible_alheio_falha(self):
        mut = STRONG.replace('compatible = "test,strong";',
                             'compatible = "test,outro";')
        r = self.run_checker({"test/strong.yaml": mut})
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("example compatible fora do schema", r.stderr)

    def test_mutante_unevaluated_anulado_falha(self):
        mut = STRONG.replace(
            "unevaluatedProperties: false",
            "unevaluatedProperties: false\nadditionalProperties: true")
        r = self.run_checker({"test/strong.yaml": mut})
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("contraditorio", r.stderr)

    def test_mutante_pattern_aberto_falha(self):
        mut = STRONG.replace(
            "unevaluatedProperties: false",
            'patternProperties: {"^.*$": true}\n'
            "unevaluatedProperties: false")
        r = self.run_checker({"test/strong.yaml": mut})
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("patternProperties aberto", r.stderr)


class ContagemBindingsTest(unittest.TestCase):
    """Anti-drift #27: contagem de bindings citada no workflow/docs
    tem que igualar dt-binding-expected.txt (73 citado vs 80 reais
    fazia a cobertura parecer menor que a validada). Secao
    historica da fase B fica fora: numero de epoca nao e estado."""

    def test_contagem_citada_iguala_expected(self):
        expected = ROOT / "scripts/ci/dt-binding-expected.txt"
        n = sum(1 for ln in expected.read_text().splitlines()
                if ln.strip() and not ln.strip().startswith("#"))
        self.assertGreater(n, 0)
        fase_b = (ROOT / "scripts/ci/DT-BINDING-FASE-B.md").read_text()
        fase_b = fase_b.split("## Integracao fase B")[0]
        fontes = {
            ".github/workflows/ci-dtbs.yml":
                (ROOT / ".github/workflows/ci-dtbs.yml").read_text(),
            "scripts/ci/DT-BINDING-FASE-B.md": fase_b,
            "docs/CI-E-RELEASE.md":
                (ROOT / "docs/CI-E-RELEASE.md").read_text(),
        }
        padroes = [r"(?:dos|os) (\d+) bindings",
                   r"DT_SCHEMA_FILES=<?(\d+)",
                   r"nos (\d+):"]
        for rel, texto in fontes.items():
            citados = [int(m) for pat in padroes
                       for m in re.findall(pat, texto)]
            self.assertTrue(citados, f"{rel}: nenhuma contagem citada")
            self.assertEqual(
                sorted(set(citados)), [n],
                f"{rel}: cita {sorted(set(citados))}, expected tem {n}")


if __name__ == "__main__":
    unittest.main()
