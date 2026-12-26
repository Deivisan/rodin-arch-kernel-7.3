"""Testes ci13 (NAO-FLASHABLE, HW=0): proposta executavel pos-ci8.

Negativos >=12: fixtures de manifesto, mutacoes de workflow e verdes
vacuos do runner (async/skip/os._exit/forge/timeout/deadline).
"""
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab" / "swarm" / "w13-73-ci13"
CHECK = LANE / "ci13_check.py"
SHARD = LANE / "ci13_run_shard.py"
MANIFEST = LANE / "ci13_manifest.json"
PROPOSED = LANE / "proposed"


def run_cli(*args):
    return subprocess.run([sys.executable, "-B", *map(str, args)],
                          capture_output=True, text=True, timeout=60)


class Ci13ManifestWorkflowTest(unittest.TestCase):
    def test_manifesto_e_proposta_passam(self):
        r = run_cli(CHECK, MANIFEST, PROPOSED)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("NAO-FLASHABLE", r.stdout)
        self.assertIn("applied=false", r.stdout)

    def test_fixtures_negativas_reprovam(self):
        fixtures = sorted((LANE / "fixtures").glob("fail_*.json"))
        self.assertGreaterEqual(len(fixtures), 12)
        for fx in fixtures:
            with self.subTest(fixture=fx.name):
                r = run_cli(CHECK, fx, PROPOSED)
                self.assertNotEqual(r.returncode, 0, fx.name)

    def _workflows_mutados(self, mutate):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        wf = tmp / "workflows"
        shutil.copytree(PROPOSED, wf)
        mutate(wf)
        return run_cli(CHECK, MANIFEST, wf)

    def test_workflow_extra_orfao_reprova(self):
        def mut(wf):
            (wf / "extra.yml").write_text(
                "name: extra\n# NAO-FLASHABLE\non: [push]\n")
        self.assertNotEqual(self._workflows_mutados(mut).returncode, 0)

    def test_sem_qemu_tombstone_reprova(self):
        def mut(wf):
            (wf / "qemu-smoke.yml").unlink()
        self.assertNotEqual(self._workflows_mutados(mut).returncode, 0)

    def test_or_true_reprova(self):
        def mut(wf):
            p = wf / "mini-build.yml"
            p.write_text(p.read_text().replace(
                "ci13_run_shard.py 0 4 ;;", "ci13_run_shard.py 0 4 || true ;;"))
        self.assertNotEqual(self._workflows_mutados(mut).returncode, 0)

    def test_push_double_trigger_reprova(self):
        def mut(wf):
            p = wf / "mini-build.yml"
            p.write_text(p.read_text().replace(
                "  pull_request:\n", "  pull_request:\n  push:\n"))
        self.assertNotEqual(self._workflows_mutados(mut).returncode, 0)

    def test_permissions_write_reprova(self):
        def mut(wf):
            p = wf / "mini-build.yml"
            p.write_text(p.read_text().replace(
                "contents: read", "contents: write"))
        self.assertNotEqual(self._workflows_mutados(mut).returncode, 0)

    def test_qemu_fake_ok_reprova(self):
        def mut(wf):
            p = wf / "qemu-smoke.yml"
            p.write_text(p.read_text().replace("exit 1", "echo QEMU_SMOKE_OK"))
        self.assertNotEqual(self._workflows_mutados(mut).returncode, 0)

    def test_cancel_false_reprova(self):
        def mut(wf):
            p = wf / "mini-build.yml"
            p.write_text(p.read_text().replace(
                "cancel-in-progress: ${{ github.event_name == 'pull_request' }}",
                "cancel-in-progress: false"))
        self.assertNotEqual(self._workflows_mutados(mut).returncode, 0)

    def test_scan_docs_limpo_e_sujo(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        (tmp / "a.md").write_text("NAO-FLASHABLE HW=0\n")
        self.assertEqual(run_cli(CHECK, "--scan-docs", tmp).returncode, 0)
        (tmp / "b.md").write_text("host " + "192." + "168.0.10\n")
        self.assertNotEqual(run_cli(CHECK, "--scan-docs", tmp).returncode, 0)
        (tmp / "b.md").write_text("api" + "_key = abc123\n")
        self.assertNotEqual(run_cli(CHECK, "--scan-docs", tmp).returncode, 0)

    def test_scan_docs_vazio_reprova(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        self.assertNotEqual(run_cli(CHECK, "--scan-docs", tmp).returncode, 0)

    def test_shell_exec_bit(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        script = tmp / "run.sh"
        script.write_text("#!/usr/bin/env bash\ntrue\n")
        self.assertNotEqual(
            run_cli(CHECK, "--shell-exec-bit", tmp).returncode, 0)
        script.chmod(0o755)
        self.assertEqual(run_cli(CHECK, "--shell-exec-bit", tmp).returncode, 0)


class Ci13RunnerTest(unittest.TestCase):
    def _tree(self, files):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        (tmp / "tests").mkdir()
        for name, body in files.items():
            (tmp / "tests" / name).write_text(body)
        return tmp

    def _shard(self, root, idx=0, n=1, *extra):
        return run_cli(SHARD, idx, n, "--root", root, *extra)

    def test_unittest_plain_e_tmp_path_passam(self):
        root = self._tree({"test_a.py": (
            "import unittest\n"
            "class T(unittest.TestCase):\n"
            "    def test_ok(self): self.assertTrue(True)\n"
            "def test_plain(): assert 1 + 1 == 2\n"
            "def test_tmp(tmp_path): assert tmp_path.is_dir()\n")})
        r = self._shard(root)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("executed=3", r.stdout)

    def test_async_plain_reprova(self):
        root = self._tree({"test_a.py":
                           "async def test_x(): assert False\n"})
        self.assertNotEqual(self._shard(root).returncode, 0)

    def test_async_testcase_reprova(self):
        root = self._tree({"test_a.py": (
            "import unittest\n"
            "class T(unittest.IsolatedAsyncioTestCase):\n"
            "    async def test_x(self): self.assertTrue(True)\n")})
        # IsolatedAsyncioTestCase roda de verdade; metodo async em
        # TestCase comum e o vacuo ci8:
        root2 = self._tree({"test_a.py": (
            "import unittest\n"
            "class T(unittest.TestCase):\n"
            "    async def test_x(self): self.assertTrue(True)\n")})
        self.assertNotEqual(self._shard(root2).returncode, 0)
        self.assertNotEqual(self._shard(root).returncode, 0)

    def test_so_skip_reprova_e_skip_com_real_passa(self):
        root = self._tree({"test_a.py": (
            "import unittest\n"
            "class T(unittest.TestCase):\n"
            "    @unittest.skip('x')\n"
            "    def test_x(self): pass\n")})
        self.assertNotEqual(self._shard(root).returncode, 0)
        root2 = self._tree({"test_a.py": (
            "import unittest\n"
            "class T(unittest.TestCase):\n"
            "    @unittest.skip('x')\n"
            "    def test_x(self): pass\n"
            "    def test_y(self): self.assertTrue(True)\n")})
        r = self._shard(root2)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("skipped=1", r.stdout)

    def test_os_exit_no_import_reprova(self):
        root = self._tree({"test_a.py": "import os\nos._exit(0)\n"})
        self.assertNotEqual(self._shard(root).returncode, 0)

    def test_marcador_forjado_reprova(self):
        root = self._tree({"test_a.py": (
            "print('CI13_NONCE ' + '0'*32 + ' executed=9 skipped=0 failed=0')\n"
            "def test_x(): assert True\n")})
        self.assertNotEqual(self._shard(root).returncode, 0)

    def test_zero_testes_reprova(self):
        root = self._tree({"test_a.py": "X = 1\n"})
        self.assertNotEqual(self._shard(root).returncode, 0)

    def test_falha_e_import_quebrado_reprovam(self):
        root = self._tree({"test_a.py": "def test_x(): assert False\n"})
        self.assertNotEqual(self._shard(root).returncode, 0)
        root2 = self._tree({"test_a.py": "import modulo_que_nao_existe_ci13\n"})
        self.assertNotEqual(self._shard(root2).returncode, 0)

    def test_fixture_desconhecida_reprova_nao_skipa(self):
        root = self._tree({"test_a.py":
                           "def test_x(db): assert True\n"})
        self.assertNotEqual(self._shard(root).returncode, 0)

    def test_shard_vazio_reprova(self):
        root = self._tree({"test_a.py": "def test_x(): assert True\n"})
        self.assertNotEqual(self._shard(root, 1, 4).returncode, 0)

    def test_sintaxe_quebrada_fora_dos_testes_reprova(self):
        root = self._tree({"test_a.py": "def test_x(): assert True\n"})
        (root / "quebrado.py").write_text("def x(:\n")
        self.assertNotEqual(self._shard(root).returncode, 0)

    def test_tetos_de_orcamento_reprovam(self):
        root = self._tree({"test_a.py": "def test_x(): assert True\n"})
        self.assertNotEqual(
            self._shard(root, 0, 1, "--deadline", "241").returncode, 0)
        self.assertNotEqual(
            self._shard(root, 0, 1, "--per-file", "61").returncode, 0)

    def test_timeout_mata_process_group(self):
        root = self._tree({"test_a.py": (
            "import subprocess, sys, time\n"
            "subprocess.Popen([sys.executable, '-c',\n"
            "    'import time,pathlib; time.sleep(2);"
            " pathlib.Path(\"neto.txt\").write_text(\"vivo\")'])\n"
            "def test_lento(): time.sleep(30)\n")})
        r = self._shard(root, 0, 1, "--per-file", "1", "--deadline", "5")
        self.assertNotEqual(r.returncode, 0)
        time.sleep(2.5)
        self.assertFalse((root / "neto.txt").exists(),
                         "neto orfao sobreviveu ao timeout")

    def test_deadline_global_reprova_com_evidencia(self):
        body = "import time\ndef test_x(): time.sleep(0.8)\n"
        root = self._tree({"test_a.py": body, "test_b.py": body})
        r = self._shard(root, 0, 1, "--per-file", "10", "--deadline", "1")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("test_a.py", r.stdout)


if __name__ == "__main__":
    unittest.main()
