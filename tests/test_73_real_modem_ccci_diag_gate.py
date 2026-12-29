#!/usr/bin/env python3
"""Modem CCCI diag gate fail-closed (7.3, NAO-FLASHABLE).

Anti-orfa: nome casa o glob do CI (tests/test_73_real_*.py).
GREEN = arvore real via collect() + host C compilado e
executado (gate/parser/-EPERM de verdade, nao so texto).
RED = mutantes, um por superficie: cada um tem que derrubar
o checker.  HW=0, nenhum flip okay, sem compatible novo.
"""
import importlib.util
import pathlib
import shutil
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "chk_ccci_diag",
    ROOT / "scripts/check-rodin-modem-ccci-diag-gate.py")
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)


def fixture():
    return chk.collect(ROOT)


class TestModemCcciDiagGate(unittest.TestCase):
    def test_arvore_real_passa(self):
        self.assertEqual(chk.audit_texts(fixture()), [])

    def test_host_c_gate_parser_eperm(self):
        cc = shutil.which("cc") or shutil.which("clang") or \
            shutil.which("gcc")
        self.assertIsNotNone(cc, "sem compilador host no CI")
        with tempfile.TemporaryDirectory() as td:
            exe = str(pathlib.Path(td) / "diag_gate")
            build = subprocess.run(
                [cc, "-std=c11", "-Wall", "-Wextra", "-Werror",
                 str(ROOT / "tests/host_test_mtk_ccci_diag_gate.c"),
                 "-o", exe],
                capture_output=True, text=True, timeout=60)
            self.assertEqual(build.returncode, 0, build.stderr)
            run = subprocess.run([exe], capture_output=True,
                                 text=True, timeout=30)
            self.assertEqual(run.returncode, 0, run.stdout)
            self.assertIn("PASS host_test_mtk_ccci_diag_gate",
                          run.stdout)

    def _mutant(self, rel, old, new):
        txt = fixture()
        self.assertIn(old, txt[rel], f"mutante sem alvo {rel}")
        txt[rel] = txt[rel].replace(old, new, 1)
        self.assertTrue(chk.audit_texts(txt),
                        f"mutante vivo: {rel} {old!r}")

    def test_mutante_boot_retorna_zero(self):
        self._mutant(chk.HEADER,
                     "mtk_ccci_diag_boot(void)\n{\n\treturn -EPERM;",
                     "mtk_ccci_diag_boot(void)\n{\n\treturn 0;")

    def test_mutante_write_aceita(self):
        self._mutant(chk.HEADER, "\t(void)len;\n\treturn -EPERM;",
                     "\treturn (int)len;")

    def test_mutante_parser_sem_limite(self):
        self._mutant(chk.HEADER,
                     "#define MTK_CCCI_DIAG_MAX_INPUT\t\t64U",
                     "#define MTK_CCCI_DIAG_MAX_INPUT\t\t4096U")

    def test_mutante_probe_sem_gate(self):
        self._mutant(chk.DRIVER,
                     "mtk_ccci_gate_providers(&pdev->dev)",
                     "0")

    def test_mutante_bind_apos_gate(self):
        self._mutant(chk.DRIVER, "\treturn -ENODEV;\n}\n\n/*\n"
                     " * Canonical order",
                     "\treturn 0;\n}\n\n/*\n * Canonical order")

    def test_mutante_no_okay(self):
        self._mutant(chk.RODIN,
                     '&ccifdriver {\n\tstatus = "disabled";',
                     '&ccifdriver {\n\tstatus = "okay";')

    def test_mutante_fragmento_liga_simbolo(self):
        self._mutant(chk.FRAGMENT,
                     "# CONFIG_MTK_CCCI_MT6899 is not set",
                     "CONFIG_MTK_CCCI_MT6899=y")

    def test_mutante_binding_clocks(self):
        self._mutant(chk.BINDING, "  status:\n    const: disabled",
                     "  clocks:\n    maxItems: 1\n\n"
                     "  status:\n    const: disabled")

    def test_mutante_dpmaif_tamanho_inventado(self):
        self._mutant(chk.DTSI, "reg = <0 0x10014000 0 0>;",
                     "reg = <0 0x10014000 0 0x1000>;")

    def test_mutante_irq_ppi_edge_no_dtsi(self):
        self._mutant(chk.DTSI,
                     "<GIC_SPI 878 IRQ_TYPE_LEVEL_HIGH>",
                     "<GIC_PPI 878 IRQ_TYPE_EDGE_RISING>")

    def test_mutante_header_sem_pin_trigger(self):
        self._mutant(chk.HEADER,
                     "#define MTK_CCCI_DIAG_IRQ_LEVEL_HIGH\t4U",
                     "#define MTK_CCCI_DIAG_IRQ_LEVEL_HIGH\t1U")

    def test_mutante_compatible_inventado(self):
        self._mutant(chk.DRIVER,
                     '{ .compatible = "mediatek,dpmaif",',
                     '{ .compatible = "mediatek,mt6899-ccci",')


if __name__ == "__main__":
    unittest.main()
