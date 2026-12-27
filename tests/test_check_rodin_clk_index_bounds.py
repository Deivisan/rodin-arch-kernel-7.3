#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Mutantes do check-rodin-clk-index-bounds (em memoria)."""
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location(
    "clk_bounds", ROOT / "scripts/check-rodin-clk-index-bounds.py")
chk = importlib.util.module_from_spec(spec)
spec.loader.exec_module(chk)

HDR = {
    "mt6899-clk.h": """
#define CLK_TOP_UART_SEL 26
#define CLK_TOP_NR_CLK 245
#define CLK_APMIXED_MAINPLL 6
#define CLK_APMIXED_TVDPLL 10
#define CLK_APMIXED_NR_CLK 11
""",
    "mt6899-mmsys-clk.h": """
#define CLK_MMSYS0_DISP_MUTEX 3
#define CLK_MMSYS1_DISP_DSC 21
#define CLK_MMSYS1_DSI_DIGITAL 53
#define CLK_OVLSYS_DISP_OVL 9
""",
}
BASE = """
/ { soc {
  topckgen_clk: clock-controller@10000000 {
    #clock-cells = <1>; status = "disabled"; };
  apmixedsys_clk: clock-controller@1000c000 {
    #clock-cells = <1>; status = "disabled";
    clock-output-names = "a","b","c","d","e","f","g","h","i","j","k"; };
  dispsys_config_clk: syscon@14000000 {
    #clock-cells = <1>; status = "disabled"; };
  dispsys1_config_clk: syscon@14200000 {
    #clock-cells = <1>; status = "disabled"; };
  ovlsys_config_clk: syscon@14400000 {
    #clock-cells = <1>; status = "disabled"; };
  imp_iic_wrap_n_clk: syscon@11f02000 {
    #clock-cells = <1>; status = "disabled"; };
  pericfg_ao_clk: clock-controller@11036000 {
    #clock-cells = <1>; status = "disabled"; };
  clk26m: clk26m { #clock-cells = <0>;
    clock-frequency = <26000000>; };
  consumer: consumer@0 {
    clocks = <&clk26m>, <&dispsys1_config_clk 21>,
             <&imp_iic_wrap_n_clk 3>, <&pericfg_ao_clk 38>,
             <&topckgen_clk CLK_TOP_UART_SEL>;
    status = "disabled"; };
}; };
"""


def run(dts):
    return chk.check({"mt6899-test.dtsi": dts}, HDR)[0]


def main():
    fails = []
    if run(BASE):
        fails.append(f"base devia passar: {run(BASE)}")
    mutants = {
        "apmixed == NR_CLK": ("<&topckgen_clk CLK_TOP_UART_SEL>",
                              "<&apmixedsys_clk 11>"),
        "mmsys1 acima do maximo": ("<&dispsys1_config_clk 21>",
                                   "<&dispsys1_config_clk 54>"),
        "mmsys1 buraco nao definido": ("<&dispsys1_config_clk 21>",
                                       "<&dispsys1_config_clk 22>"),
        "top buraco < NR": ("<&topckgen_clk CLK_TOP_UART_SEL>",
                            "<&topckgen_clk 100>"),
        "macro de outro namespace": ("<&dispsys1_config_clk 21>",
                                     "<&dispsys1_config_clk "
                                     "CLK_APMIXED_MAINPLL>"),
        "pin imp_iic novo indice": ("<&imp_iic_wrap_n_clk 3>",
                                    "<&imp_iic_wrap_n_clk 4>"),
        "pin pericfg novo indice": ("<&pericfg_ao_clk 38>",
                                    "<&pericfg_ao_clk 39>"),
        "cells=0 com indice": ("<&clk26m>", "<&clk26m 1>"),
        "provider inexistente": ("<&clk26m>", "<&fantasma_clk 1>"),
        "macro desconhecida": ("<&topckgen_clk CLK_TOP_UART_SEL>",
                               "<&topckgen_clk CLK_TOP_INVENTADO>"),
    }
    for name, (old, new) in mutants.items():
        assert old in BASE, name
        if not run(BASE.replace(old, new)):
            fails.append(f"mutante passou: {name}")
    if fails:
        for f in fails:
            print(f"FAIL: {f}")
        return 1
    print(f"PASS: base ok, {len(mutants)} mutantes reprovados")
    return 0


if __name__ == "__main__":
    sys.exit(main())
