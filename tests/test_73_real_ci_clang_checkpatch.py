# SPDX-License-Identifier: GPL-2.0-only
"""Lane 06: CI clang/lld pinado fail-closed + checkpatch DTS na raiz.

NAO-FLASHABLE, HW=0. Roda nos shards ci-testes-a/b (glob
test_73_real_*.py do run-lane-tests.sh); workflow de build e o
ci-build.yml pos-split.
Negativos executam o mini-build.sh real ate o preflight (FAIL antes de
fetch/build) e mutam copias em memoria p/ as guardas de texto.
"""
import os
import pathlib
import re
import subprocess
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
WF = ROOT / ".github/workflows/ci-build.yml"
LANE = ROOT / "scripts/ci/run-lane-tests.sh"
MB = ROOT / "scripts/ci/mini-build.sh"
DTS_DIR = ROOT / "arch/arm64/boot/dts/mediatek"


def workflow_problems(text, lane_text=""):
    p = []
    if "ubuntu-latest" in text:
        p.append("runner flutuante")
    if text.count("runs-on: ubuntu-24.04") < 1 or text.count("runs-on:") != text.count("runs-on: ubuntu-24.04"):
        p.append("runner nao pinado em todos os jobs")
    if "clang-18 lld-18 llvm-18" not in text:
        p.append("clang/lld/llvm sem major pinado")
    if re.search(r"apt-get install.*\s(clang|lld|llvm)(\s|$)", text, re.M):
        p.append("pacote toolchain sem versao")
    if not re.search(r"LLVM_SUFFIX=-18 EXPECTED_LLVM_MAJOR=18 JOBS=", text):
        p.append("suffix/major nao passados ao mini-build")
    # ran=0 mora no run-lane-tests.sh (shards ci-testes-a/b), nao
    # mais no workflow unico deletado no split.
    if 'if [ "$ran" -eq 0 ]' not in lane_text or "exit 1" not in lane_text:
        p.append("ran=0 nao e FAIL")
    if re.search(r"\|\|\s*true|continue-on-error:\s*true", text):
        p.append("mascaramento de rc")
    if not re.search(r"actions/checkout@[0-9a-f]{40}", text):
        p.append("checkout nao pinado por SHA")
    return p


def dts_problems(text):
    p = []
    if re.search(r"^\s*\* .*\S \*/$", text, re.M):
        p.append("fechamento de bloco na linha do texto")
    if "\n\n\n" in text:
        p.append("multiplas linhas em branco")
    if any(len(ln.expandtabs(8)) > 100 for ln in text.splitlines()):
        p.append("linha >100 colunas")
    return p


class TestCiClangCheckpatch(unittest.TestCase):
    def test_workflow_pinado_fail_closed(self):
        self.assertEqual(
            workflow_problems(WF.read_text(), LANE.read_text()), [])

    def test_workflow_negativos(self):
        base = WF.read_text()
        lane = LANE.read_text()
        for mut, mut_lane in (
            (base.replace("ubuntu-24.04", "ubuntu-latest"), lane),
            (base.replace("clang-18 lld-18 llvm-18", "clang lld llvm"),
             lane),
            (base.replace("LLVM_SUFFIX=-18 EXPECTED",
                          "LLVM_SUFFIX=-17 EXPECTED"), lane),
            (base, lane.replace('if [ "$ran" -eq 0 ]',
                                'if [ "$ran" -lt 0 ]')),
            (base + "\n# x || true\n", lane),
        ):
            self.assertNotEqual(workflow_problems(mut, mut_lane), [],
                                mut[-120:])

    def test_mini_build_llvm_e_cfi_scs(self):
        t = MB.read_text()
        for needle in (
            "LLVM_SUFFIX", "EXPECTED_LLVM_MAJOR", "FAIL toolchain",
            '"LLVM=${LLVM_SUFFIX:-1}"', "CONFIG_CFI=y",
            "CONFIG_SHADOW_CALL_STACK=y",
            "CONFIG_UNWIND_PATCH_PAC_INTO_SCS=y",
            "mt6899*.dts*", 'if [ "$ran" -eq 0 ]',
            "--no-tree --strict",
        ):
            self.assertIn(needle, t)
        self.assertNotRegex(t, r"\|\|\s*true|set \+e")

    def test_mini_build_preflight_negativos(self):
        # FAIL tem que vir do preflight, antes de fetch/build: rc != 0
        # e mensagem FAIL, sem MINI_BUILD_OK.
        for env in (
            {"LLVM_SUFFIX": "evil"},
            {"LLVM_SUFFIX": "-18", "EXPECTED_LLVM_MAJOR": "17"},
            {"EXPECTED_LLVM_MAJOR": "abc"},
            {"EXPECTED_LLVM_MAJOR": "999"},
            {"LLVM_SUFFIX": "-99"},
        ):
            r = subprocess.run(
                ["bash", str(MB)], cwd=ROOT, timeout=60,
                env={**os.environ, **env, "JOBS": "1"},
                capture_output=True, text=True)
            self.assertNotEqual(r.returncode, 0, env)
            self.assertIn("FAIL", r.stderr + r.stdout, env)
            self.assertNotIn("MINI_BUILD_OK", r.stdout, env)

    def test_dts_checkpatch_raiz(self):
        files = sorted(DTS_DIR.glob("mt6899*.dts*"))
        self.assertGreaterEqual(len(files), 20)  # ran=0 nunca verde
        for f in files:
            self.assertEqual(dts_problems(f.read_text()), [], f.name)

    def test_dts_negativos(self):
        self.assertNotEqual(dts_problems("/* a\n * b. */\n"), [])
        self.assertNotEqual(dts_problems("a;\n\n\nb;\n"), [])
        self.assertNotEqual(dts_problems("x" * 101 + "\n"), [])


if __name__ == "__main__":
    unittest.main()
