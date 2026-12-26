#!/usr/bin/env python3
"""Lane1874: pinctrl/GPIO estrangeiro off nos 3 espelhos. NAO-FLASHABLE, HW=0.

Furo: lane1829 fechava so o defconfig; seed-off.config (espelho de
regeneracao) mantinha os 18 estrangeiros =y/=m e nenhum guard da main
lia o seed (mini-build so DEFCONFIG; check_defconfig_perigoso so
KEXEC/MTD/... e nem e chamado no mini-build). Regen a partir do seed
reintroduzia tudo verde. Fragmento nenhum espelhava os pins.

Exige, com linha exata ancorada (comentario nao conta como pin):
  - nos 3 espelhos: 18 estrangeiros "# CONFIG_X is not set" exatamente 1x,
    zero CONFIG_X=y/=m/valor, CONFIG_PINCTRL_MT6899=y exatamente 1x;
  - mini-build.sh chama este checker (orfo = FAIL).
Exit 0=PASS, 1=FAIL, 2=uso/IO.
"""
import argparse, pathlib, sys

EXT = ["PINCTRL_MCP23S08", "PINCTRL_SINGLE", "PINCTRL_SX150X",
       "GPIO_ALTERA", "GPIO_CADENCE", "GPIO_DWAPB", "GPIO_GENERIC_PLATFORM",
       "GPIO_MB86S7X", "GPIO_PL061", "GPIO_SYSCON", "GPIO_XGENE",
       "GPIO_XILINX", "GPIO_MAX732X", "GPIO_PCA953X", "GPIO_PCA953X_IRQ",
       "GPIO_PCF857X", "GPIO_TPIC2810", "GPIO_AGGREGATOR"]
ESPELHOS = ["arch/arm64/configs/rodin_defconfig",
            "arch/arm64/configs/seed-off.config",
            "arch/arm64/configs/rodin-73-pinctrl-gpio.config"]

def check_text(nome, texto):
    linhas = texto.splitlines()
    errs = []
    for sym in EXT:
        off = f"# CONFIG_{sym} is not set"
        if linhas.count(off) != 1:
            errs.append(f"{nome}: {off!r} x{linhas.count(off)} (esperado 1)")
        for l in linhas:
            if l.startswith(f"CONFIG_{sym}="):
                errs.append(f"{nome}: estrangeiro ligado: {l!r}")
    if linhas.count("CONFIG_PINCTRL_MT6899=y") != 1:
        errs.append(f"{nome}: CONFIG_PINCTRL_MT6899=y "
                    f"x{linhas.count('CONFIG_PINCTRL_MT6899=y')} (esperado 1)")
    return errs

def check_root(root):
    root = pathlib.Path(root)
    errs = []
    for rel in ESPELHOS:
        p = root / rel
        if not p.is_file():
            errs.append(f"espelho ausente: {rel}")
            continue
        errs += check_text(rel, p.read_text())
    mini = root / "scripts/ci/mini-build.sh"
    if not mini.is_file() or \
            "check-rodin-pinctrl-gpio-espelhos.py" not in mini.read_text():
        errs.append("mini-build.sh nao chama o checker (orfo)")
    return errs

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(pathlib.Path(__file__).resolve().parent.parent))
    a = ap.parse_args()
    try:
        errs = check_root(a.root)
    except OSError as e:
        print(f"FAIL io: {e}")
        return 2
    for e in errs:
        print(f"FAIL {e}")
    if errs:
        return 1
    print("PASS pinctrl/gpio estrangeiro off nos 3 espelhos, MT6899=y, checker ligado")
    return 0

if __name__ == "__main__":
    sys.exit(main())
