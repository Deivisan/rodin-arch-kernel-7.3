#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Mutantes em memoria do gate pcie-disabled: cada um tem que reprovar.

NAO-FLASHABLE, HW=0/190. Sem escrita em disco: muta o texto do
fragmento real e chama check_text() direto.
"""
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DTS = ROOT / "arch/arm64/boot/dts/mediatek"
spec = importlib.util.spec_from_file_location(
    "check_pcie", ROOT / "scripts/check-rodin-pcie-disabled.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

PCIE = (DTS / "mt6899-pcie.dtsi").read_text()
RODIN = (DTS / "mt6899-rodin.dts").read_text()
SOC = (DTS / "mt6899.dtsi").read_text()

MUTANTS = [
    ("flip pcie0 okay",
     PCIE.replace('status = "disabled";', 'status = "okay";', 1), RODIN, SOC),
    ("flip phy1 okay (ultimo status)",
     PCIE.rsplit('status = "disabled";', 1)[0] + 'status = "okay";\n};\n',
     RODIN, SOC),
    ("phys cruzado pcie0->phy1",
     PCIE.replace("phys = <&pciephy0>;", "phys = <&pciephy1>;"), RODIN, SOC),
    ("domain duplicado",
     PCIE.replace("linux,pci-domain = <1>;", "linux,pci-domain = <0>;"),
     RODIN, SOC),
    ("ranges overlap pcie1",
     PCIE.replace("0x58000000", "0x54000000"), RODIN, SOC),
    ("provider pendurado clocks",
     PCIE.replace('status = "disabled";',
                  'clocks = <&pextp 0>;\n\tstatus = "disabled";', 1),
     RODIN, SOC),
    ("eint com interrupts IRQ145",
     PCIE.replace('compatible = "mediatek,pcie-eint-wake";',
                  'compatible = "mediatek,pcie-eint-wake";\n'
                  '\t\tinterrupts = <145 IRQ_TYPE_EDGE_FALLING>;'),
     RODIN, SOC),
    ("pcie2 inventado",
     PCIE + '\npcie2: pcie@16970000 {\n\tcompatible = '
     '"mediatek,mt6991-pcie";\n\tstatus = "disabled";\n};\n', RODIN, SOC),
    ("host sem fallback mt8196-pcie (binding upstream exige)",
     PCIE.replace(', "mediatek,mt8196-pcie"', "", 1), RODIN, SOC),
    ("num-lanes phy0 trocado",
     PCIE.replace("num-lanes = <1>;", "num-lanes = <2>;"), RODIN, SOC),
    ("override &pcie0 no board",
     PCIE, RODIN + '\n&pcie0 {\n\tstatus = "okay";\n};\n', SOC),
    ("include duplicado no soc",
     PCIE, RODIN, SOC + '\n#include "mt6899-pcie.dtsi"\n'),
    ("max-link-speed no pcie1",
     PCIE.replace("linux,pci-domain = <1>;",
                  "linux,pci-domain = <1>;\n\tmax-link-speed = <3>;"),
     RODIN, SOC),
    ("interrupt-map-mask zerada",
     PCIE.replace("interrupt-map-mask = <0 0 0 7>;",
                  "interrupt-map-mask = <0 0 0 0>;"), RODIN, SOC),
    ("device_type trocado",
     PCIE.replace('device_type = "pci";', 'device_type = "pcie";'),
     RODIN, SOC),
    ("bus-range zerado",
     PCIE.replace("bus-range = <0x00 0xff>;",
                  "bus-range = <0x00 0x00>;"), RODIN, SOC),
    ("intc sem interrupt-controller bare",
     PCIE.replace("\t\tinterrupt-controller;\n", "", 1), RODIN, SOC),
    ("clocks na mesma linha do status (ancora de linha)",
     PCIE.replace('status = "disabled";',
                  'status = "disabled"; clocks = <&pextp 0>;', 1),
     RODIN, SOC),
    ("delete-property status no pcie0 (sem status = okay)",
     PCIE.replace('status = "disabled";',
                  'status = "disabled";\n\t/delete-property/ status;', 1),
     RODIN, SOC),
    ("override por path no board (sem &pcie)",
     PCIE, RODIN + '\n/ { soc { pcie@16910000 { status = "okay"; }; }; };\n',
     SOC),
    ("override &pcie0 no soc",
     PCIE, RODIN, SOC + '\n&pcie0 { status = "okay"; };\n'),
    ("ranges celula alta cpu != 0",
     PCIE.replace("0x0 0x50000000 0 0x8000000",
                  "0x1 0x50000000 0 0x8000000"), RODIN, SOC),
    ("interrupt-map entrada extra fora do formato de pino",
     PCIE.replace("<0 0 0 4 &pcie_intc0 3>;",
                  "<0 0 0 4 &pcie_intc0 3>, <0 0 1 1 &pcie_intc0 4>;"),
     RODIN, SOC),
    ("pinctrl-1 (so pinctrl-0 era proibido)",
     PCIE.replace('status = "disabled";',
                  'pinctrl-1 = <&pcie_pins>;\n\tstatus = "disabled";', 1),
     RODIN, SOC),
    ("flag suspend-mode-l12 na mesma linha no pcie1",
     PCIE.replace("linux,pci-domain = <1>;\n\tmediatek,peri-reset-dis;\n"
                  "\tmediatek,dvfs-req-dis;",
                  "linux,pci-domain = <1>;\n\tmediatek,peri-reset-dis;\n"
                  "\tmediatek,dvfs-req-dis; mediatek,suspend-mode-l12;"),
     RODIN, SOC),
    ("no pcie@ extra sem label e sem status (okay implicito)",
     PCIE + '\npcie@16970000 {\n\tcompatible = "mediatek,mt6991-pcie", '
     '"mediatek,mt8196-pcie";\n};\n', RODIN, SOC),
]


def main():
    errs = mod.check_text(PCIE, RODIN, SOC)
    if errs:
        print(f"FAIL: fragmento real reprovou: {errs}", file=sys.stderr)
        return 1
    print("PASS: fragmento real + board + soc")
    bad = 0
    for name, pcie, rodin, soc in MUTANTS:
        if (pcie, rodin, soc) == (PCIE, RODIN, SOC):
            print(f"FAIL: mutante nao mutou: {name}", file=sys.stderr)
            bad = 1
        elif not mod.check_text(pcie, rodin, soc):
            print(f"FAIL: mutante passou: {name}", file=sys.stderr)
            bad = 1
        else:
            print(f"PASS: mutante reprovado: {name}")
    return bad


if __name__ == "__main__":
    sys.exit(main())
