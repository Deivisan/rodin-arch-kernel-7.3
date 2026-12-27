#!/usr/bin/env python3
"""Coerencia disabled/okay (noite-0556 lane04): base real passa,
toda incoerencia mutante reprova. NAO-FLASHABLE, HW=0.

Mutacoes sobre copia temp do conjunto DTS real: filho okay sob pai
disabled, consumidor okay/implicito -> provider disabled via
clocks/resets/power-domains, provider disabled so por ancestral,
phandle pendurado, /delete-property/, status duplicado/invalido,
include ausente. Controles inertes (consumidor disabled -> provider
disabled, filho implicito sob pai disabled) devem PASSAR: e o
estado normal da arvore, reprovar seria overreach.
"""
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
DTS = ROOT / "arch/arm64/boot/dts/mediatek"
CHECKER = ROOT / "scripts/check-rodin-dts-disabled-coerente.py"
BOARD = "mt6899-rodin.dts"
UART0 = '&uart0 {\n\tstatus = "okay";\n};'
UART1 = '&uart1 {\n\tstatus = "disabled";\n};'


def run(mutate=None):
    with tempfile.TemporaryDirectory() as td:
        dst = pathlib.Path(td) / "mediatek"
        shutil.copytree(DTS, dst)
        if mutate:
            mutate(dst)
        return subprocess.run(
            [sys.executable, str(CHECKER), "--dts-dir", str(dst)],
            capture_output=True, text=True)


def edit(dst, old, new, name=BOARD):
    path = dst / name
    text = path.read_text()
    assert old in text, f"{name}: anchor missing: {old!r}"
    path.write_text(text.replace(old, new, 1))


class DisabledCoerente(unittest.TestCase):
    def assertFails(self, mutate, needle):
        proc = run(mutate)
        self.assertNotEqual(proc.returncode, 0, proc.stdout)
        self.assertIn(needle, proc.stderr)

    def assertPasses(self, mutate=None):
        proc = run(mutate)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("dts-disabled-coerente OK", proc.stdout)

    def test_base_real_tree_passes(self):
        self.assertPasses()

    def test_filho_okay_sob_pai_disabled(self):
        # R1: filho armado dentro do override do uart1 desligado.
        self.assertFails(
            lambda d: edit(d, UART1,
                           '&uart1 {\n\tstatus = "disabled";\n'
                           '\tprobe-child {\n'
                           '\t\tstatus = "okay";\n\t};\n};'),
            "R1")

    def test_uart0_clocks_provider_disabled(self):
        # R2: unico okay apontando p/ pericfg_ao_clk (disabled).
        self.assertFails(
            lambda d: edit(d, UART0,
                           '&uart0 {\n\tstatus = "okay";\n'
                           '\tclocks = <&pericfg_ao_clk 1>;\n};'),
            "R2")

    def test_uart0_resets_provider_disabled(self):
        self.assertFails(
            lambda d: edit(d, UART0,
                           '&uart0 {\n\tstatus = "okay";\n'
                           '\tresets = <&pericfg_ao_clk 1>;\n};'),
            "R2")

    def test_uart0_power_domains_provider_disabled(self):
        self.assertFails(
            lambda d: edit(d, UART0,
                           '&uart0 {\n\tstatus = "okay";\n'
                           '\tpower-domains = <&pericfg_ao_clk 1>;\n};'),
            "R2")

    def test_provider_disabled_so_por_ancestral(self):
        # uart0_pins nao tem status proprio; o pai pio e disabled
        # no board DTS. Provider efetivamente disabled reprova.
        self.assertFails(
            lambda d: edit(d, UART0,
                           '&uart0 {\n\tstatus = "okay";\n'
                           '\tclocks = <&uart0_pins>;\n};'),
            "R2")

    def test_consumidor_implicito_provider_disabled(self):
        # Sem status = okay implicito em DT: no novo na raiz
        # consumindo clock disabled reprova igual ao explicito.
        self.assertFails(
            lambda d: edit(d, "\tchosen {",
                           "\tfake-consumer {\n"
                           "\t\tclocks = <&pericfg_ao_clk 1>;\n"
                           "\t};\n\n\tchosen {"),
            "R2")

    def test_phandle_pendurado(self):
        self.assertFails(
            lambda d: edit(d, UART0,
                           '&uart0 {\n\tstatus = "okay";\n'
                           '\tclocks = <&provider_que_nao_existe>;\n};'),
            "pendurado")

    def test_delete_property_esconde_status(self):
        self.assertFails(
            lambda d: edit(d, UART1,
                           "&uart1 {\n\t/delete-property/ status;\n};"),
            "esconderia")

    def test_status_duplicado_mesmo_bloco(self):
        self.assertFails(
            lambda d: edit(d, UART0,
                           '&uart0 {\n\tstatus = "disabled";\n'
                           '\tstatus = "okay";\n};'),
            "duplicado")

    def test_status_invalido(self):
        self.assertFails(
            lambda d: edit(d, UART0,
                           '&uart0 {\n\tstatus = "okayy";\n};'),
            "invalido")

    def test_include_ausente(self):
        self.assertFails(
            lambda d: (d / "mt6899-clocks.dtsi").unlink(),
            "include ausente")

    def test_consumidor_disabled_provider_disabled_passa(self):
        # Controle inerte: uart1 off consumindo clock off e o
        # estado normal da arvore, nao incoerencia.
        self.assertPasses(
            lambda d: edit(d, UART1,
                           '&uart1 {\n\tstatus = "disabled";\n'
                           '\tclocks = <&pericfg_ao_clk 1>;\n};'))

    def test_filho_implicito_sob_pai_disabled_passa(self):
        # Controle inerte: pin groups/regulators vivem assim.
        self.assertPasses(
            lambda d: edit(d, UART1,
                           '&uart1 {\n\tstatus = "disabled";\n'
                           '\tpin-group {\n\t\tpins = <1>;\n\t};\n};'))


if __name__ == "__main__":
    unittest.main()
