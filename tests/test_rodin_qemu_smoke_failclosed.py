#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Testes do checker fail-closed do qemu-smoke, com mutantes negativos.

Cada mutante parte do workflow bom e quebra UMA garantia; todos tem de
reprovar. Se um mutante passar, o checker esta mascarando e o CI mente.
NAO-FLASHABLE, HW0: so texto de workflow, nenhum boot/hardware aqui.
"""

import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
CHECKER = RAIZ / "scripts" / "check-rodin-qemu-smoke-failclosed.py"

_spec = importlib.util.spec_from_file_location("checker_qemu", CHECKER)
checker = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(checker)

WORKFLOW_BOM = """\
name: qemu-smoke
on: [workflow_dispatch, pull_request]
permissions:
  contents: read
jobs:
  qemu:
    runs-on: ubuntu-24.04
    timeout-minutes: 10
    steps:
      - uses: actions/checkout@v4
      - name: boot qemu fail-closed
        run: |
          set -euo pipefail
          IMAGE=arch/arm64/boot/Image
          test -s "$IMAGE"
          rc=0
          timeout 120 qemu-system-aarch64 -machine virt -cpu cortex-a57 \\
            -m 1024 -nographic -kernel "$IMAGE" \\
            -initrd initramfs.cpio.gz -append "console=ttyAMA0" \\
            > /tmp/qemu.log 2>&1 || rc=$?
          if [ "$rc" -eq 124 ]; then
            echo "FAIL: timeout do qemu (124)" >&2
            exit 1
          fi
          grep -q "RODIN_INITRAMFS_OK" /tmp/qemu.log
"""


class TestQemuSmokeFailClosed(unittest.TestCase):
    def test_workflow_bom_passa(self):
        self.assertEqual(checker.validar(WORKFLOW_BOM), [])

    def test_mutante_sem_marcador_falha(self):
        mutante = WORKFLOW_BOM.replace(
            'grep -q "RODIN_INITRAMFS_OK" /tmp/qemu.log\n', ""
        )
        self.assertNotEqual(mutante, WORKFLOW_BOM)
        self.assertTrue(checker.validar(mutante))

    def test_mutante_marcador_so_ecoado_falha(self):
        mutante = WORKFLOW_BOM.replace(
            'grep -q "RODIN_INITRAMFS_OK" /tmp/qemu.log',
            'echo "RODIN_INITRAMFS_OK"',
        )
        self.assertTrue(checker.validar(mutante))

    def test_mutante_com_ou_true_falha(self):
        mutante = WORKFLOW_BOM.replace(
            'grep -q "RODIN_INITRAMFS_OK" /tmp/qemu.log',
            'grep -q "RODIN_INITRAMFS_OK" /tmp/qemu.log || true',
        )
        self.assertTrue(checker.validar(mutante))

    def test_mutante_timeout_mascarado_com_ou_true_falha(self):
        mutante = WORKFLOW_BOM.replace("> /tmp/qemu.log 2>&1 || rc=$?",
                                        "> /tmp/qemu.log 2>&1 || true")
        self.assertTrue(checker.validar(mutante))

    def test_mutante_sem_tratar_124_falha(self):
        mutante = WORKFLOW_BOM.replace(
            '          if [ "$rc" -eq 124 ]; then\n'
            '            echo "FAIL: timeout do qemu (124)" >&2\n'
            "            exit 1\n"
            "          fi\n",
            "",
        )
        self.assertNotEqual(mutante, WORKFLOW_BOM)
        self.assertTrue(checker.validar(mutante))

    def test_mutante_sem_conferir_image_falha(self):
        mutante = WORKFLOW_BOM.replace('test -s "$IMAGE"\n', "")
        self.assertNotEqual(mutante, WORKFLOW_BOM)
        self.assertTrue(checker.validar(mutante))

    def test_mutante_kernel_dev_null_falha(self):
        mutante = WORKFLOW_BOM.replace('-kernel "$IMAGE"', "-kernel /dev/null")
        self.assertTrue(checker.validar(mutante))

    def test_mutante_continue_on_error_falha(self):
        mutante = WORKFLOW_BOM.replace(
            "    timeout-minutes: 10\n",
            "    timeout-minutes: 10\n    continue-on-error: true\n",
        )
        self.assertTrue(checker.validar(mutante))

    def test_cli_bom_exit0_mutante_exit1_ausente_exit1(self):
        with tempfile.TemporaryDirectory() as tmp:
            bom = Path(tmp) / "qemu-smoke.yml"
            bom.write_text(WORKFLOW_BOM, encoding="utf-8")
            mutante = Path(tmp) / "mutante.yml"
            mutante.write_text(WORKFLOW_BOM + "          # nada\n          true || true\n",
                               encoding="utf-8")
            for caminho, esperado in [(bom, 0), (mutante, 1),
                                      (Path(tmp) / "ausente.yml", 1)]:
                proc = subprocess.run(
                    [sys.executable, str(CHECKER), str(caminho)],
                    capture_output=True, text=True, timeout=30,
                )
                self.assertEqual(proc.returncode, esperado, proc.stdout + proc.stderr)



WORKFLOW_DELEGADO = """\
name: qemu-smoke
jobs:
  qemu:
    runs-on: ubuntu-24.04
    steps:
      - name: boot delegado
        run: |
          set -euo pipefail
          IMAGE=.kernel-out/arch/arm64/boot/Image
          test -s "$IMAGE"
          QEMU_SMOKE_TIMEOUT=60 bash scripts/qemu-smoke-rodin.sh --virt "$IMAGE" initramfs.cpio.gz
          grep -aq "RODIN_INITRAMFS_OK" .kernel-out/qemu-virt.log
"""

SCRIPT_BOM = """\
QEMU_BIN="${QEMU_BIN:-qemu-system-aarch64}"
timeout --signal=TERM --kill-after=5 "${run_s}s" "$QEMU_BIN" -kernel "$image"
# rc != 0 (124=timeout/hang) reprova; exige Run /init + RODIN_INITRAMFS_OK, zero Kernel panic
"""


class TestDelegado(unittest.TestCase):
    def test_delegado_com_script_bom_passa(self):
        self.assertEqual(checker.validar(WORKFLOW_DELEGADO, SCRIPT_BOM), [])

    def test_delegado_sem_script_falha(self):
        self.assertTrue(checker.validar(WORKFLOW_DELEGADO))

    def test_delegado_script_sem_timeout_falha(self):
        mutante = SCRIPT_BOM.replace("timeout --signal=TERM --kill-after=5 ", "")
        self.assertTrue(checker.validar(WORKFLOW_DELEGADO, mutante))

if __name__ == "__main__":
    unittest.main()
