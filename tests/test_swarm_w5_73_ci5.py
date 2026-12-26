"""Testes w5-73-ci5: CI executavel no orcamento, fail-closed."""
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab" / "swarm" / "w5-73-ci5"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, LANE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ci5_check = _load("ci5_check")
ci5_run_shard = _load("ci5_run_shard")
MANIFEST = json.loads((LANE / "ci5_manifest.json").read_text())
WORKFLOW = (LANE / "proposed-mini-build.yml").read_text()


class TestManifesto(unittest.TestCase):
    def test_canonico_pass_e_nao_flashable(self):
        self.assertEqual(ci5_check.validate(MANIFEST), [])
        self.assertEqual(MANIFEST["claimed_verdict"], "NAO-FLASHABLE")
        self.assertIs(MANIFEST["flashable"], False)
        self.assertEqual(MANIFEST["score"]["hw_percent"], 0)

    def test_fixtures_em_quantidade_e_veredito(self):
        fixtures = sorted((LANE / "fixtures").glob("*.json"))
        self.assertGreaterEqual(len(fixtures), 12)
        negativos = 0
        for path in fixtures:
            errs = ci5_check.validate(json.loads(path.read_text()))
            if path.name.startswith("pass_"):
                self.assertEqual(errs, [], path.name)
            else:
                negativos += 1
                self.assertTrue(errs, path.name)
        self.assertGreaterEqual(negativos, 12)

    def test_medicao_consistente_com_vetores(self):
        meas = MANIFEST["measured"]
        self.assertEqual(meas["testcase_files"]
                         + meas["pytest_style_files"],
                         meas["test_files"])
        self.assertGreater(meas["loader_errors"], 0)
        self.assertGreater(meas["pytest_style_files"], 0)

    def test_residuos_abertos_na_proposta(self):
        abertos = {v["id"] for v in MANIFEST["vectors"]
                   if v["proposed"] == "open"}
        self.assertTrue(ci5_check.RESIDUAL_OPEN <= abertos)
        self.assertIn("unpinned-action", abertos)

    def test_json_estrito_duplicata_e_nan(self):
        for texto in ('{"a": 1, "a": 2}', '{"a": NaN}'):
            with self.assertRaises(ValueError):
                ci5_check._load_strict(texto)


class TestWorkflow(unittest.TestCase):
    def test_proposta_passa_no_template(self):
        self.assertEqual(ci5_check.validate_workflow_text(WORKFLOW), [])

    def test_pin_sha40_tambem_passa(self):
        pinned = WORKFLOW.replace("actions/checkout@v4",
                                  "actions/checkout@" + "b" * 40)
        self.assertEqual(ci5_check.validate_workflow_text(pinned), [])

    def test_mutacoes_reprovam(self):
        mutacoes = [
            WORKFLOW.replace("ci5_run_shard.py 0 4",
                             "ci5_run_shard.py 0 4 || true"),
            WORKFLOW.replace("cancel-in-progress: false",
                             "cancel-in-progress: true"),
            WORKFLOW.replace("python-3, ", ""),
            WORKFLOW.replace("timeout-minutes: 5", "timeout-minutes: 30"),
            WORKFLOW.replace("ubuntu-24.04", "ubuntu-latest"),
            WORKFLOW.replace("persist-credentials: false",
                             "persist-credentials: true"),
            WORKFLOW.replace("contents: read", "contents: write"),
            WORKFLOW.replace("pull_request", "pull_request_target"),
            WORKFLOW.replace("ci5_check.py .github/workflows/mini-build.yml"
                             " lab/swarm/w5-73-ci5/ci5_manifest.json",
                             "echo self-audit-ok"),
            WORKFLOW.replace("python3 -B lab/swarm/w5-73-ci5/ci5_run_shard.py 1 4",
                             "python3 -B -m unittest discover -s tests"),
            WORKFLOW + "      - uses: actions/cache@v4\n",
            WORKFLOW.replace("name: mini-build",
                             "name: mini-build # comentario inline"),
            WORKFLOW.replace("check: [python-0", "check: [python-0, python-0"),
        ]
        self.assertGreaterEqual(len(mutacoes), 12)
        for i, mut in enumerate(mutacoes):
            self.assertTrue(ci5_check.validate_workflow_text(mut),
                            f"mutacao {i} passou")


class TestShardRunner(unittest.TestCase):
    def _tree(self, files):
        tmp = tempfile.TemporaryDirectory()
        root = Path(tmp.name)
        (root / "tests").mkdir()
        for name, body in files.items():
            (root / "tests" / name).write_text(body)
        return tmp, root

    def test_unittest_e_pytest_style_executam(self):
        tmp, root = self._tree({
            "test_a.py": "import unittest\n"
                         "class T(unittest.TestCase):\n"
                         "    def test_ok(self): self.assertTrue(True)\n",
            "test_b.py": "def test_plain():\n    assert 1 + 1 == 2\n"
                         "def test_tmp(tmp_path):\n"
                         "    (tmp_path / 'x').write_text('ok')\n",
        })
        with tmp:
            self.assertEqual(ci5_run_shard.run_shard(0, 1, root), [])

    def test_zero_testes_reprova(self):
        tmp, root = self._tree({"test_vazio.py": "X = 1\n"})
        with tmp:
            self.assertTrue(ci5_run_shard.run_shard(0, 1, root))

    def test_falha_e_erro_de_import_reprovam(self):
        for body in ("def test_ruim():\n    assert False\n",
                     "raise RuntimeError('boom')\n"):
            tmp, root = self._tree({"test_x.py": body})
            with tmp:
                self.assertTrue(ci5_run_shard.run_shard(0, 1, root))

    def test_shard_vazio_e_invalido_reprovam(self):
        tmp, root = self._tree(
            {"test_a.py": "def test_ok():\n    assert True\n"})
        with tmp:
            self.assertTrue(ci5_run_shard.run_shard(3, 4, root))
            self.assertTrue(ci5_run_shard.run_shard(0, 0, root))
            self.assertTrue(ci5_run_shard.run_shard(0, 9, root))

    def test_uniao_dos_shards_completa_sem_repetir(self):
        files = [Path(f"test_{i:02d}.py") for i in range(13)]
        shards = [ci5_run_shard.shard_files(files, i, 4) for i in range(4)]
        uniao = [f for s in shards for f in s]
        self.assertEqual(sorted(uniao), files)
        self.assertEqual(len(uniao), len(set(uniao)))
        self.assertTrue(all(shards))

    def test_sintaxe_quebrada_reprova(self):
        tmp, root = self._tree({
            "test_a.py": "def test_ok():\n    assert True\n",
            "test_b.py": "def quebrado(:\n",
        })
        with tmp:
            self.assertTrue(ci5_run_shard.run_shard(0, 1, root))

    def test_timeout_por_arquivo_reprova(self):
        tmp, root = self._tree({
            "test_lento.py": "import time\n"
                             "def test_lento():\n    time.sleep(5)\n"})
        with tmp:
            errs = ci5_run_shard.run_shard(0, 1, root, per_file_timeout=1)
            self.assertTrue(any("timeout" in e for e in errs))

    def test_cli_rc(self):
        proc = subprocess.run(
            [sys.executable, "-B", str(LANE / "ci5_check.py"),
             str(LANE / "ci5_manifest.json"),
             str(LANE / "proposed-mini-build.yml")],
            capture_output=True, text=True, timeout=60)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        proc = subprocess.run(
            [sys.executable, "-B", str(LANE / "ci5_check.py")],
            capture_output=True, text=True, timeout=60)
        self.assertEqual(proc.returncode, 2)


if __name__ == "__main__":
    unittest.main()
