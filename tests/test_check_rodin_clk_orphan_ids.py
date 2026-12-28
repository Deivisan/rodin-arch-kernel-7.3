#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Mutantes do check-rodin-clk-orphan-ids (em memoria)."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location(
    "clk_orphan", ROOT / "scripts/check-rodin-clk-orphan-ids.py")
chk = importlib.util.module_from_spec(spec)
spec.loader.exec_module(chk)

HDR = {"h.h": """
#define CLK_TOP_UART_SEL 26
#define CLK_TOP_NR_CLK 245
#define CLK_APMIXED_MAINPLL 6
#define CLK_APMIXED_NR_CLK 11
#define CLK_MMSYS0_DISP_MUTEX 3
#define CLK_MMSYS1_DISP_DSC 21
#define CLK_OVLSYS_DISP_OVL 9
#define CLK_PERAOP_DMA_B_I2C 38
#define CLK_IMP_IIC_WRAP_C_MAIN 1
#define CLK_IMP_IIC_WRAP_S_MAIN 1
#define CLK_IMP_IIC_WRAP_W_MAIN 1
#define CLK_IMP_IIC_WRAP_N_MAIN 3
"""}
NODES = []
for label, (compat, cells, _p, estado) in chk.PROVIDERS.items():
    status = "" if estado == "fixed" else \
        'status = "disabled";'
    NODES.append(f'{label}: node@0 {{ compatible = "{compat}"; '
                 f"#clock-cells = <{cells}>; {status} }};")
BASE = "/ { soc { " + "\n".join(NODES) + """
  i2c0: i2c@0 { clocks = <&imp_iic_wrap_s_clk 1>,
                         <&pericfg_ao_clk 38>;
                 status = "disabled"; };
  dsi0: dsi@0 { clocks = <&dispsys1_config_clk 21>;
                status = "disabled"; };
  uart0: serial@0 { clocks = <&clk26m>; status = "okay"; };
}; };
"""
BIND = {"b.yaml": "\n".join(c for c, _n, _p, _e
                             in chk.PROVIDERS.values())}
DRV = {"d.c": "\n".join(f'{{ .compatible = "{c}" }},'
                        for c, _n, _p, e in chk.PROVIDERS.values()
                        if e in ("driver", "defer"))}
DEFCONFIG = "CONFIG_COMMON_CLK_MT6899=y\n"
MAKEFILE = ("obj-$(CONFIG_COMMON_CLK_MT6899) += clk-mt6899.o "
            "clk-mt6899-apmixedsys.o clk-mt6899-mmsys.o\n")


def run(dts=BASE, hdr=HDR, bind=BIND, drv=DRV,
        defconfig=DEFCONFIG, makefile=MAKEFILE):
    return chk.check({"mt6899-test.dtsi": dts}, hdr, bind, drv,
                     defconfig, makefile)[0]


def main():
    fails = []
    if run():
        fails.append(f"base devia passar: {run()}")
    mutants = {
        "pericfg orfao 39": dict(
            dts=BASE.replace("<&pericfg_ao_clk 38>",
                             "<&pericfg_ao_clk 39>")),
        "imp orfao 4": dict(
            dts=BASE.replace("<&imp_iic_wrap_s_clk 1>",
                             "<&imp_iic_wrap_s_clk 4>")),
        "mmsys buraco 22": dict(
            dts=BASE.replace("<&dispsys1_config_clk 21>",
                             "<&dispsys1_config_clk 22>")),
        "consumidor okay de provider disabled": dict(
            dts=BASE.replace(
                'clocks = <&dispsys1_config_clk 21>;\n'
                '                status = "disabled";',
                'clocks = <&dispsys1_config_clk 21>;\n'
                '                status = "okay";')),
        "provider okay": dict(
            dts=BASE.replace(
                'pericfg_ao_clk: node@0 { compatible = '
                '"mediatek,mt6899-pericfg_ao"; '
                '#clock-cells = <1>; status = "disabled"; };',
                'pericfg_ao_clk: node@0 { compatible = '
                '"mediatek,mt6899-pericfg_ao"; '
                '#clock-cells = <1>; status = "okay"; };')),
        "compatible divergente": dict(
            dts=BASE.replace('"mediatek,mt6899-pericfg_ao"',
                             '"mediatek,mt6899-pericfg"')),
        "cells divergente": dict(
            dts=BASE.replace(
                'topckgen_clk: node@0 { compatible = '
                '"mediatek,mt6899-topckgen"; #clock-cells = <1>;',
                'topckgen_clk: node@0 { compatible = '
                '"mediatek,mt6899-topckgen"; #clock-cells = <0>;')),
        "provider desconhecido": dict(
            dts=BASE + '\n/ { soc { fantasma_clk: node@0 { '
            'compatible = "mediatek,mt6899-fantasma"; '
            '#clock-cells = <1>; status = "disabled"; }; }; };'),
        "consumo de esqueleto sem ids": dict(
            dts=BASE.replace("<&dispsys1_config_clk 21>",
                             "<&ufscfg_ao_clk 0>")),
        "id renumerado no header": dict(
            hdr={"h.h": HDR["h.h"].replace(
                "CLK_PERAOP_DMA_B_I2C 38",
                "CLK_PERAOP_DMA_B_I2C 39")}),
        "binding some": dict(
            bind={"b.yaml": BIND["b.yaml"].replace(
                "mediatek,mt6899-pericfg_ao", "x")}),
        "of_match some": dict(
            drv={"d.c": DRV["d.c"].replace(
                "mediatek,mt6899-topckgen", "x")}),
        "esqueleto ganha of_match": dict(
            drv={"d.c": DRV["d.c"] +
                 '\n{ .compatible = '
                 '"mediatek,mt6899-pericfg_ao" },'}),
        "defconfig desligado": dict(
            defconfig="# CONFIG_COMMON_CLK_MT6899 is not set\n"),
        "objeto some do Makefile": dict(
            makefile=MAKEFILE.replace("clk-mt6899-mmsys.o", "")),
    }
    for name, kw in mutants.items():
        if not run(**kw):
            fails.append(f"mutante passou: {name}")
    if fails:
        for f in fails:
            print(f"FAIL: {f}")
        return 1
    print(f"PASS: base ok, {len(mutants)} mutantes reprovados")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
