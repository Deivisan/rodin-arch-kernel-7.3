#!/usr/bin/env python3
# Testes do gate de ranges MT6363 (step>0 + alinhamento).
# Fixture sintetica com o censo real: 35 rails com faixa
# alinhada a 1250 uV + mt6363_isink_load sem faixa.
import importlib.util
import pathlib
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts/check-rodin-mt6363-regulator-ranges.py"
spec = importlib.util.spec_from_file_location("ranges", CHECKER)
ranges = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ranges)


def fixture(mutate=None):
    nodes = []
    for i in range(35):
        lo, hi = 300000, 1193750
        if mutate:
            lo, hi = mutate(i, lo, hi)
        nodes.append(
            f'\t\t\tmt6363_r{i}: r{i} {{\n'
            f'\t\t\t\tregulator-name = "mt6363_r{i}";\n'
            f'\t\t\t\tregulator-min-microvolt = <{lo}>;\n'
            f'\t\t\t\tregulator-max-microvolt = <{hi}>;\n'
            f'\t\t\t}};')
    nodes.append(
        '\t\t\tmt6363_isink_load: isink-load {\n'
        '\t\t\t\tregulator-name = "mt6363_isink_load";\n'
        '\t\t\t};')
    return "regulators@30 {\n" + "\n".join(nodes) + "\n};\n"


def run_cli(text):
    return subprocess.run([sys.executable, "-B", str(CHECKER), "-"],
                          input=text, capture_output=True, text=True)


class RangesTest(unittest.TestCase):
    def test_fixture_alinhada_passa(self):
        proc = run_cli(fixture())
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertIn("PASS", proc.stdout)

    def test_mutante_min_maior_max_reprova(self):
        proc = run_cli(fixture(
            lambda i, lo, hi: (1700000, 1600000) if i == 0
            else (lo, hi)))
        self.assertEqual(proc.returncode, 1)
        self.assertIn("min 1700000 > max 1600000", proc.stdout)

    def test_mutante_desalinhado_reprova(self):
        proc = run_cli(fixture(
            lambda i, lo, hi: (lo, 1193751) if i == 0
            else (lo, hi)))
        self.assertEqual(proc.returncode, 1)
        self.assertIn("nao alinhado", proc.stdout)

    def test_step_zero_ou_negativo_reprova(self):
        rails = ranges.parse_rails(fixture())
        for step in (0, -1250):
            self.assertTrue(ranges.validate_ranges(rails, step))

    def test_min_sem_max_reprova(self):
        text = fixture().replace(
            "\t\t\t\tregulator-max-microvolt = <1193750>;\n",
            "", 1)
        proc = run_cli(text)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("desemparelhados", proc.stdout)

    def test_min_duplicado_reprova(self):
        # 2a ocorrencia invertida/desalinhada: first-match a
        # escondia e o gate passava rc=0.
        text = fixture().replace(
            "regulator-min-microvolt = <300000>;",
            "regulator-min-microvolt = <300000>;\n"
            "\t\t\t\tregulator-min-microvolt = <1700001>;", 1)
        proc = run_cli(text)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("prop duplicada regulator-min-microvolt",
                      proc.stdout)

    def test_min_comentado_nao_conta(self):
        text = fixture().replace(
            "regulator-min-microvolt = <300000>;",
            "// regulator-min-microvolt = <300000>;", 1)
        proc = run_cli(text)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("desemparelhados", proc.stdout)

    def test_rail_extra_label_diferente_reprova(self):
        # NODE so casa label mt6363_*: rail extra com outro
        # label e faixa invertida era invisivel, censo de 36
        # seguia PASS rc=0 (fail-open).
        text = fixture() + (
            'extra_rail: vextra {\n'
            '\tregulator-name = "mt6363_vextra";\n'
            '\tregulator-min-microvolt = <2000000>;\n'
            '\tregulator-max-microvolt = <1000000>;\n'
            '};\n')
        proc = run_cli(text)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("fora de rail mt6363_*", proc.stdout)

    def test_isink_com_faixa_inventada_reprova(self):
        text = fixture().replace(
            'regulator-name = "mt6363_isink_load";',
            'regulator-name = "mt6363_isink_load";\n'
            '\t\t\t\tregulator-min-microvolt = <300000>;\n'
            '\t\t\t\tregulator-max-microvolt = <1600000>;')
        proc = run_cli(text)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("faixa inventada", proc.stdout)


if __name__ == "__main__":
    unittest.main()
