#!/usr/bin/env python3
"""Mutantes do checker arch-timer-ppi (reposicao-1412 lane03).

NAO-FLASHABLE, HW=0/190. Mutacao em memoria sobre o mt6899.dtsi
real da arvore: cada mutante tem de reprovar, o original passar.
Sem escrita em disco.
"""
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location(
    "checker", ROOT / "scripts/check-rodin-arch-timer-ppi.py")
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)

DTSI = ROOT / "arch/arm64/boot/dts/mediatek/mt6899.dtsi"
text = DTSI.read_text() if DTSI.is_file() else ""

MUTANTS = {
    # conjunto igual, ordem errada: virt(11) <-> hyp(10)
    "troca-virt-hyp": text.replace(
        "<GIC_PPI 11 IRQ_TYPE_LEVEL_HIGH>,\n"
        "\t\t\t     <GIC_PPI 10 IRQ_TYPE_LEVEL_HIGH>",
        "<GIC_PPI 10 IRQ_TYPE_LEVEL_HIGH>,\n"
        "\t\t\t     <GIC_PPI 11 IRQ_TYPE_LEVEL_HIGH>"),
    "ppi-duplicado": text.replace("<GIC_PPI 10 ", "<GIC_PPI 11 "),
    "trigger-low": text.replace(
        "<GIC_PPI 14 IRQ_TYPE_LEVEL_HIGH>",
        "<GIC_PPI 14 IRQ_TYPE_LEVEL_LOW>"),
    "freq-clk26m": text.replace(
        "clock-frequency = <13000000>;\n\t};\n\n\tclk26m",
        "clock-frequency = <26000000>;\n\t};\n\n\tclk26m"),
    "status-flip": text.replace(
        '\t\tcompatible = "arm,armv8-timer";',
        '\t\tcompatible = "arm,armv8-timer";\n\t\tstatus = "okay";'),
    "sem-interrupt-parent": text.replace(
        "\t\tinterrupt-parent = <&gic>;\n", "", 1),
    "vazio": "",
}

fails = []
if checker.check_text(text):
    fails.append(f"original reprovou: {checker.check_text(text)}")
for name, mutant in MUTANTS.items():
    if mutant == text:
        fails.append(f"mutante {name} nao mutou (ancora sumiu?)")
    elif not checker.check_text(mutant):
        fails.append(f"mutante {name} PASSOU (checker cego)")

for f in fails:
    print(f"FAIL: {f}")
print("FAIL test-arch-timer-ppi" if fails else
      f"PASS test-arch-timer-ppi ({len(MUTANTS)} mutantes reprovam)")
sys.exit(1 if fails else 0)
