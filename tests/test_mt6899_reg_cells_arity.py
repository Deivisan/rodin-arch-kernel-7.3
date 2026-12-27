#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Aridade reg/reg-names/ranges/dma-ranges/interrupts (fail-closed).

Mutantes que o checker aceitava (so conferia o 1o endereco do reg
contra o unit-address): reg truncado fora do stride do pai,
reg-names sem par, ranges/dma-ranges truncados e interrupts sem
#interrupt-cells resolvivel ou fora do multiplo.  ranges; vazio
(identity) e interrupts com macro (1 token = 1 celula) seguem
validos.  NAO-FLASHABLE, HW=0: so fixtures em tmp.
"""
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts" / "check-mt6899-labels-unitaddr.py"

GOOD = """
/dts-v1/;
/ {
	#address-cells = <2>;
	#size-cells = <1>;
	gic: interrupt-controller@1000000 {
		interrupt-controller;
		#interrupt-cells = <3>;
		reg = <0 0x1000000 0x10000>;
		status = "disabled";
	};
	soc {
		#address-cells = <2>;
		#size-cells = <1>;
		ranges = <0 0x10000000 0 0x10000000 0x1000000>;
		interrupt-parent = <&gic>;
		dev@10000000 {
			reg = <0 0x10000000 0x1000 0 0x10002000 0x800>;
			reg-names = "a", "b";
			interrupts = <GIC_SPI 1 IRQ_TYPE_LEVEL_HIGH>;
			status = "disabled";
		};
		bus@20000000 {
			#address-cells = <1>;
			#size-cells = <1>;
			dma-ranges = <0 0 0x20000000 0x1000000>;
			ranges;
			reg = <0 0x20000000 0x1000>;
			status = "disabled";
		};
	};
};
"""

# (nome, troca no GOOD, trecho esperado no ERROR)
MUTANTS = [
    ("reg truncado (5 celulas, stride 3)",
     "reg = <0 0x10000000 0x1000 0 0x10002000 0x800>;",
     "reg = <0 0x10000000 0x1000 0 0x10002000>;", "reg arity"),
    ("reg vazio",
     "reg = <0 0x10000000 0x1000 0 0x10002000 0x800>;",
     "reg = <>;", "reg arity"),
    ("reg-names a mais",
     'reg-names = "a", "b";', 'reg-names = "a", "b", "c";',
     "reg-names=3 != reg entries 2"),
    ("ranges truncado (3 de 5)",
     "ranges = <0 0x10000000 0 0x10000000 0x1000000>;",
     "ranges = <0 0x10000000 0>;", "ranges arity"),
    ("dma-ranges truncado (3 de 4)",
     "dma-ranges = <0 0 0x20000000 0x1000000>;",
     "dma-ranges = <0 0 0x20000000>;", "dma-ranges arity"),
    ("interrupts truncado (4, #interrupt-cells=3)",
     "interrupts = <GIC_SPI 1 IRQ_TYPE_LEVEL_HIGH>;",
     "interrupts = <0 1 4 5>;", "interrupts arity"),
    ("interrupts sem interrupt-parent",
     "interrupt-parent = <&gic>;", "",
     "without resolvable #interrupt-cells"),
]


def run(dts):
    with tempfile.TemporaryDirectory() as td:
        pathlib.Path(td, "mt6899-rodin.dts").write_text(dts)
        r = subprocess.run([sys.executable, str(CHECKER), td],
                           capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def test_good_passes():
    rc, out = run(GOOD)
    assert rc == 0 and "PASS" in out, out


def test_mutants_fail_closed():
    for name, old, new, needle in MUTANTS:
        assert old in GOOD, name
        rc, out = run(GOOD.replace(old, new))
        assert rc == 1 and needle in out, (name, rc, out)


def test_reg_names_without_reg():
    dts = GOOD.replace('reg-names = "a", "b";',
                       'reg-names = "a", "b";\n\t\t};\n'
                       '\t\torphan@30000000 {\n'
                       '\t\t\treg-names = "x";\n'
                       '\t\t\tstatus = "disabled";')
    rc, out = run(dts)
    assert rc == 1 and "reg-names without reg" in out, out


class RegCellsArity(unittest.TestCase):
    # run-lane-tests usa unittest discover: script-style rodava 0
    # testes e o gate skip-silencioso (caca5-06) reprova Ran 0.
    def test_good(self):
        test_good_passes()

    def test_mutants(self):
        test_mutants_fail_closed()

    def test_reg_names_orfao(self):
        test_reg_names_without_reg()


if __name__ == "__main__":
    unittest.main()
