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
# Lote0302: mencao ancorada unica por simbolo (duplicata que sobrescreve
# no kconfig, "=y " com espaco e " =y" escapavam), varredura de TODOS
# os *.dts* do diretorio (include rodin-*.dtsi escapava do glob mt6899*),
# variantes de compatible do pca953x/syscon, e invocacao ativa no
# mini-build (comentada ou "|| true" passava por substring).
# Lote0450: "|| echo ..." tambem mascara o rc (echo retorna 0 e o
# set -e nao dispara); qualquer "||" na invocacao reprova.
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
    "ti,tpic2810", "gpio-aggregator", "syscon-gpio",
    "ti,tca953", "ti,tca64", "nxp,pca957", "nxp,pca9698",
    "maxim,max731",
)


def check_defconfig(texto):
    # Mencao ancorada unica: qualquer linha CONFIG_<sym> alem da canonica
    # (duplicata =m/not-set que sobrescreve no kconfig, "=y " com espaco
    # final, " =y") reprova, nao so o "=y"/"=m" exato.
    erros = []
    linhas = texto.splitlines()
    for sym in ESTRANGEIROS + ("PINCTRL_MT6899",):
        esperado = ("CONFIG_PINCTRL_MT6899=y" if sym == "PINCTRL_MT6899"
                    else f"# CONFIG_{sym} is not set")
        mencoes = [l for l in linhas
                   if re.match(rf"#?\s*CONFIG_{sym}(?![A-Z0-9_])", l)]
        if mencoes != [esperado]:
            erros.append(f"{sym}: esperado exatamente [{esperado!r}], "
                         f"veio {mencoes}")
    return erros


def check_dts(textos):
    erros = []
    if not textos or not any(pathlib.Path(n).name.startswith("mt6899")
                             for n in textos):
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
    # Todos os *.dts* (recursivo): include com outro prefixo
    # (ex. rodin-expander.dtsi) tambem entra no dtb.
    textos = {str(p.relative_to(dts_dir)): p.read_text(errors="strict")
              for p in sorted(dts_dir.rglob("*.dts*")) if p.is_file()}
    erros += check_dts(textos)
    mini = root / "scripts/ci/mini-build.sh"
    invoc = []
    if mini.is_file():
        # Invocacao ativa: linha nao-comentario comecando em python3 e
        # sem mascarar rc: qualquer "||" ("|| true", "|| echo ...")
        # transforma FAIL em rc 0; substring sozinha passava com a
        # chamada comentada.
        invoc = [l.strip() for l in
                 mini.read_text(errors="strict").splitlines()
                 if re.match(r"python3\s", l.strip())
                 and "check-rodin-gpio-ext-disabled.py" in l]
    if not invoc or any("||" in l for l in invoc):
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
