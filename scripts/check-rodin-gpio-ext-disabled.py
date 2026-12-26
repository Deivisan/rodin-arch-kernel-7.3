#!/usr/bin/env python3
# GPIO/pinctrl estrangeiro fail-closed (lane1829) - NAO-FLASHABLE, HW=0.
# Furo (main 0a52ed093fb8): rodin_defconfig ligava 18 expanders/SoCs
# estrangeiros (=y/=m, ex. PL061/XGENE/PCA953X) sem nenhum no DT no
# rodin (unico gpio-controller e o pio MT6899 0x10005000, 235 linhas).
# =y estrangeiro linka no Image e registra driver sem hardware; =m
# vira .ko orfao. mini-build so provava que o simbolo resolvia.
# Regra: cada estrangeiro explicito "# CONFIG_X is not set" exatamente
# 1x (ausente/duplicado/=y/=m = FAIL), PINCTRL_MT6899=y 1x, e nenhum
# compatible estrangeiro nos mt6899*.dts* (no novo exige reabrir aqui).
import argparse
import pathlib
import re
import sys

ESTRANGEIROS = (
    "PINCTRL_MCP23S08", "PINCTRL_SINGLE", "PINCTRL_SX150X",
    "GPIO_ALTERA", "GPIO_CADENCE", "GPIO_DWAPB",
    "GPIO_GENERIC_PLATFORM", "GPIO_MB86S7X", "GPIO_PL061",
    "GPIO_SYSCON", "GPIO_XGENE", "GPIO_XILINX", "GPIO_MAX732X",
    "GPIO_PCA953X", "GPIO_PCA953X_IRQ", "GPIO_PCF857X",
    "GPIO_TPIC2810", "GPIO_AGGREGATOR",
)
# compatibles DT dos estrangeiros acima (prefixos upstream)
COMPAT_ESTRANGEIROS = (
    "microchip,mcp23", "ti,pinctrl-single", "semtech,sx150",
    "altr,pio", "cdns,gpio", "snps,dw-apb-gpio", "generic-platform-gpio",
    "fujitsu,mb86s7x", "arm,pl061", "apm,xgene-gpio", "xlnx,xps-gpio",
    "maxim,max732", "nxp,pca953", "nxp,pca955", "nxp,pcf857",
    "ti,tpic2810", "gpio-aggregator",
)


def check_defconfig(texto):
    erros = []
    linhas = texto.splitlines()
    for sym in ESTRANGEIROS:
        off = [l for l in linhas if l == f"# CONFIG_{sym} is not set"]
        on = [l for l in linhas
              if re.fullmatch(rf"CONFIG_{sym}=[ym]", l)]
        if on:
            erros.append(f"{sym} ligado estrangeiro: {on}")
        if len(off) != 1:
            erros.append(f"{sym}: esperado 1x not-set, veio {len(off)}")
    if linhas.count("CONFIG_PINCTRL_MT6899=y") != 1:
        erros.append("PINCTRL_MT6899=y tem que ser exatamente 1x")
    return erros


def check_dts(textos):
    erros = []
    if not textos:
        return ["nenhum mt6899*.dts* conferido (ran=0)"]
    for nome, texto in textos.items():
        for compat in COMPAT_ESTRANGEIROS:
            if compat in texto:
                erros.append(f"{nome}: compatible estrangeiro {compat}")
    return erros


def check(root):
    root = pathlib.Path(root)
    defconfig = root / "arch/arm64/configs/rodin_defconfig"
    if not defconfig.is_file():
        return [f"defconfig ausente: {defconfig}"]
    erros = check_defconfig(defconfig.read_text(errors="strict"))
    dts_dir = root / "arch/arm64/boot/dts/mediatek"
    textos = {p.name: p.read_text(errors="strict")
              for p in sorted(dts_dir.glob("mt6899*.dts*"))}
    erros += check_dts(textos)
    mini = root / "scripts/ci/mini-build.sh"
    if not mini.is_file() or \
            "check-rodin-gpio-ext-disabled.py" not in \
            mini.read_text(errors="strict"):
        erros.append("mini-build.sh sem chamar este checker (fail-open)")
    return erros


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    args = ap.parse_args()
    erros = check(args.root)
    for erro in erros:
        print(f"FAIL gpio-ext: {erro}", file=sys.stderr)
    if erros:
        return 1
    print(f"gpio-ext OK: {len(ESTRANGEIROS)} estrangeiros off, "
          "PINCTRL_MT6899=y, zero compatible estrangeiro")
    return 0


if __name__ == "__main__":
    sys.exit(main())
