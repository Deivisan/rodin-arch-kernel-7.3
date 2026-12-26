#!/usr/bin/env python3
"""apply-check da serie: prova sintetica + mutacoes fail-closed.

Monta uma base git minima e uma serie format-patch real de 2 patches
(o 2o depende do 1o: prova aplicacao cumulativa, nao so contra a base)
e roda scripts/ci/apply-check-series.sh de verdade sobre ela.

Mutacoes que TEM que reprovar (rc != 0):
  - contexto do patch 2 quebrado (sha atualizado: so o apply pega);
  - sha256 divergente do SHA256SUMS;
  - patch orfao no diretorio, fora do series;
  - TREE pre-existente sem marcador (nunca destroi trabalho alheio).
E o aborto tem que ser seguro: sem .git/rebase-apply pendurado e com
a arvore limpa no ultimo patch bom.
NAO-FLASHABLE, HW=0.
"""
import hashlib
import os
import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "ci" / "apply-check-series.sh"
ENV_GIT = {
    **os.environ,
    "GIT_AUTHOR_NAME": "rodin test",
    "GIT_AUTHOR_EMAIL": "test@rodin.invalid",
    "GIT_COMMITTER_NAME": "rodin test",
    "GIT_COMMITTER_EMAIL": "test@rodin.invalid",
    "GIT_CONFIG_NOSYSTEM": "1",
    "HOME": tempfile.gettempdir(),
}


def git(cwd, *args):
    subprocess.run(["git", "-C", str(cwd), "-c", "core.hooksPath=/dev/null",
                    *args], check=True, env=ENV_GIT,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def git_out(cwd, *args):
    return subprocess.run(
        ["git", "-C", str(cwd), *args], check=True, env=ENV_GIT,
        capture_output=True, text=True).stdout.strip()


class ApplyCheckSeriesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="apply-check-"))
        self.base = self.tmp / "base"
        self.base.mkdir()
        git(self.base, "init", "-q")
        (self.base / "a.txt").write_text("linha1\nlinha2\nlinha3\n")
        git(self.base, "add", "a.txt")
        git(self.base, "commit", "-q", "-m", "base")
        self.pin = git_out(self.base, "rev-parse", "HEAD")

        # serie real: 2 commits, o 2o edita o que o 1o criou
        work = self.tmp / "work"
        subprocess.run(["git", "clone", "-q", str(self.base), str(work)],
                       check=True, env=ENV_GIT)
        (work / "b.txt").write_text("criado pelo patch 1\n")
        git(work, "add", "b.txt")
        git(work, "commit", "-q", "-m", "patch um")
        (work / "b.txt").write_text("criado pelo patch 1\neditado pelo patch 2\n")
        git(work, "commit", "-q", "-am", "patch dois")
        self.series = self.tmp / "series"
        self.series.mkdir()
        git(work, "format-patch", "-q", "-o", str(self.series),
            f"{self.pin}..HEAD")
        self.names = sorted(p.name for p in self.series.glob("*.patch"))
        self.assertEqual(len(self.names), 2)
        self.write_series_files()

    def write_series_files(self):
        (self.series / "series").write_text("\n".join(self.names) + "\n")
        lines = []
        for name in self.names:
            digest = hashlib.sha256(
                (self.series / name).read_bytes()).hexdigest()
            lines.append(f"{digest}  {name}")
        (self.series / "SHA256SUMS").write_text("\n".join(lines) + "\n")

    def run_check(self, tree=None):
        tree = tree or (self.tmp / "tree")
        env = {
            **ENV_GIT,
            "APPLY_CHECK_PIN": self.pin,
            "APPLY_CHECK_KERNEL_URL": str(self.base),
            "APPLY_CHECK_SERIES_DIR": str(self.series),
            "APPLY_CHECK_TREE": str(tree),
            "APPLY_CHECK_ROOT": str(self.tmp),
        }
        proc = subprocess.run(["bash", str(SCRIPT)], env=env,
                              capture_output=True, text=True, timeout=120)
        return proc, tree

    def test_serie_boa_aplica_cumulativo(self):
        proc, tree = self.run_check()
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("APPLY_CHECK_OK n=2", proc.stdout)
        self.assertIn(f"base={self.pin}", proc.stdout)
        self.assertEqual(
            (tree / "b.txt").read_text(),
            "criado pelo patch 1\neditado pelo patch 2\n")
        self.assertEqual(git_out(tree, "status", "--porcelain"), "")
        # idempotente: rodar de novo sobre o mesmo scratch volta a base
        proc2, _ = self.run_check(tree)
        self.assertEqual(proc2.returncode, 0, proc2.stdout + proc2.stderr)
        self.assertIn("APPLY_CHECK_OK n=2", proc2.stdout)

    def test_mutacao_contexto_quebrado_reprova_e_aborta_limpo(self):
        p2 = self.series / self.names[1]
        p2.write_text(p2.read_text().replace(
            " criado pelo patch 1", " contexto que nao existe"))
        self.write_series_files()  # sha confere: quem pega e o apply
        proc, tree = self.run_check()
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("FAIL apply-check", proc.stderr)
        self.assertIn(self.names[1], proc.stderr)
        # aborto seguro: sem am pendurado, arvore limpa, patch 1 entrou
        self.assertFalse((tree / ".git" / "rebase-apply").exists())
        self.assertEqual(git_out(tree, "status", "--porcelain"), "")
        self.assertEqual(
            git_out(tree, "rev-list", "--count", f"{self.pin}..HEAD"), "1")

    def test_mutacao_sha_divergente_reprova(self):
        p1 = self.series / self.names[0]
        p1.write_text(p1.read_text() + "\n# adulterado\n")
        proc, _ = self.run_check()
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("sha256", proc.stderr)

    def test_mutacao_patch_orfao_reprova(self):
        (self.series / "9999-orfao.patch").write_text(
            "diff --git a/x b/x\n")
        proc, _ = self.run_check()
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("FAIL apply-check", proc.stderr)

    def test_tree_alheio_sem_marcador_nao_e_destruido(self):
        tree = self.tmp / "alheio"
        tree.mkdir()
        (tree / "trabalho.txt").write_text("nao apagar\n")
        proc, _ = self.run_check(tree)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("sem marcador", proc.stderr)
        self.assertEqual((tree / "trabalho.txt").read_text(), "nao apagar\n")


if __name__ == "__main__":
    unittest.main()
