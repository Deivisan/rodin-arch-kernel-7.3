"""Ratchet de orfaos CI: arvore real PASS, mutante (checker novo
sem CI) FAIL, baseline obsoleta FAIL. NAO-FLASHABLE, HW=0."""
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts/ci/check-ci-orfaos.py"


def run(root):
    return subprocess.run([sys.executable, str(CHECKER), "--root", str(root)],
                          capture_output=True, text=True)


class TestCiOrfaos(unittest.TestCase):
    def fixture(self, baseline):
        tmp = pathlib.Path(tempfile.mkdtemp())
        (tmp / ".github/workflows").mkdir(parents=True)
        (tmp / "scripts/ci").mkdir(parents=True)
        (tmp / "tests").mkdir()
        (tmp / ".github/workflows/ci-teste.yml").write_text(
            "run: python3 scripts/check-ok.py\n")
        (tmp / "scripts/check-ok.py").write_text("print('ok')\n")
        (tmp / "scripts/ci/ci-orfaos-baseline.txt").write_text(baseline)
        return tmp

    def test_arvore_real_pass(self):
        r = run(ROOT)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("novos=0", r.stdout)

    def test_mutante_checker_novo_sem_ci_fail(self):
        tmp = self.fixture("")
        (tmp / "scripts/check-novo-orfa.py").write_text("print('x')\n")
        r = run(tmp)
        self.assertEqual(r.returncode, 1)
        self.assertIn("check-novo-orfa.py", r.stderr)

    def test_mutante_teste_novo_sem_ci_fail(self):
        tmp = self.fixture("")
        (tmp / "tests/test_novo_orfao.py").write_text("pass\n")
        r = run(tmp)
        self.assertEqual(r.returncode, 1)
        self.assertIn("test_novo_orfao.py", r.stderr)

    def test_mencao_em_docstring_nao_exercita_checker(self):
        # regressao noite-0400: check-scp-mt6899.sh so era citado na
        # docstring do teste do sucessor e contava como exercitado.
        tmp = self.fixture("")
        (tmp / "scripts/check-velho.py").write_text("print('x')\n")
        (tmp / "tests/test_sucessor.py").write_text(
            '"""Sucessor do check-velho.py."""\n')
        (tmp / ".github/workflows/ci-teste.yml").write_text(
            "run: python3 scripts/check-ok.py\n"
            "run: python3 tests/test_sucessor.py\n")
        r = run(tmp)
        self.assertEqual(r.returncode, 1)
        self.assertIn("check-velho.py", r.stderr)

    def test_baseline_obsoleta_fail(self):
        tmp = self.fixture("checker scripts/check-ok.py\n")
        r = run(tmp)
        self.assertEqual(r.returncode, 1)
        self.assertIn("obsoleta", r.stderr)

    def test_mutante_referencia_quebrada_workflow_fail(self):
        # workflow chamando script inexistente nao passa silencioso
        tmp = self.fixture("")
        (tmp / ".github/workflows/ci-teste.yml").write_text(
            "run: python3 scripts/check-ok.py\n"
            "run: python3 scripts/check-apagado.py\n")
        r = run(tmp)
        self.assertEqual(r.returncode, 1)
        self.assertIn("referencia quebrada", r.stderr)
        self.assertIn("check-apagado.py", r.stderr)

    def test_mutante_explicito_ausente_run_lane_fail(self):
        tmp = self.fixture("")
        (tmp / "scripts/ci/run-lane-tests.sh").write_text(
            "explicitos=(tests/test_sumiu.py)\n")
        r = run(tmp)
        self.assertEqual(r.returncode, 1)
        self.assertIn("test_sumiu.py", r.stderr)

    def test_mutante_teste_em_scripts_orfao_fail(self):
        # scripts/test_*.py fora dos explicitos era invisivel
        tmp = self.fixture("")
        (tmp / "scripts/test_novo_orfao.py").write_text("pass\n")
        r = run(tmp)
        self.assertEqual(r.returncode, 1)
        self.assertIn("scripts/test_novo_orfao.py", r.stderr)

    def test_mutante_teste_sh_orfao_fail(self):
        # tests/test_*.sh era invisivel (lane01 morto, removido)
        tmp = self.fixture("")
        (tmp / "tests/test_novo_orfao.sh").write_text("true\n")
        r = run(tmp)
        self.assertEqual(r.returncode, 1)
        self.assertIn("tests/test_novo_orfao.sh", r.stderr)

    def test_teste_scripts_via_script_referenciado_pass(self):
        # mini-build.sh -> scripts/test-check-*.py conta executado
        tmp = self.fixture("")
        (tmp / "scripts/test-check-x.py").write_text("pass\n")
        (tmp / "scripts/ci/mini.sh").write_text(
            "python3 scripts/test-check-x.py\n")
        (tmp / ".github/workflows/ci-teste.yml").write_text(
            "run: python3 scripts/check-ok.py\n"
            "run: bash scripts/ci/mini.sh\n")
        r = run(tmp)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_substring_de_nome_maior_nao_exercita_checker(self):
        # noite-0650 caca3 lane3: basename como substring de nome
        # maior (xcheck-velho.py.bak) mascarava o orfao; troca
        # 1-por-1 da referencia real por nome maior = FAIL.
        tmp = self.fixture("")
        (tmp / "scripts/check-velho.py").write_text("print('x')\n")
        (tmp / "tests/test_sucessor.py").write_text(
            'ARQUIVO = "xcheck-velho.py.bak"\n'
            'OUTRO = "check-velho.py.orig"\n')
        (tmp / ".github/workflows/ci-teste.yml").write_text(
            "run: python3 scripts/check-ok.py\n"
            "run: python3 tests/test_sucessor.py\n")
        r = run(tmp)
        self.assertEqual(r.returncode, 1)
        self.assertIn("check-velho.py", r.stderr)

    def test_basename_exato_entre_aspas_exercita_checker(self):
        # referencia legitima por basename exato continua contando
        tmp = self.fixture("")
        (tmp / "scripts/check-velho.py").write_text("print('x')\n")
        (tmp / "tests/test_sucessor.py").write_text(
            'import pathlib\n'
            'CHECKER = pathlib.Path("scripts") / "check-velho.py"\n')
        (tmp / ".github/workflows/ci-teste.yml").write_text(
            "run: python3 scripts/check-ok.py\n"
            "run: python3 tests/test_sucessor.py\n")
        r = run(tmp)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_baseline_duplicada_fail(self):
        tmp = self.fixture("checker scripts/check-x.py\n"
                           "checker scripts/check-x.py\n")
        (tmp / "scripts/check-x.py").write_text("print('x')\n")
        r = run(tmp)
        self.assertEqual(r.returncode, 1)
        self.assertIn("duplicada/malformada", r.stderr)


if __name__ == "__main__":
    unittest.main()
