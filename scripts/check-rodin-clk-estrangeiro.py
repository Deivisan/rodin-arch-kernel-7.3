#!/usr/bin/env python3
"""Fail-closed: providers de clock estrangeiros fora do rodin (MT6899).

NAO-FLASHABLE, HW=0. CS2000-CP/RS9_PCIE/VC3/VC5/XLNX_CLKWZRD sao
silicio de terceiros e COMMON_CLK_PWM nao tem no pwm-clock no DTS;
nenhum tem no/compatible no mt6899-rodin. Ligados =y/=m no defconfig
so viram superficie morta built-in (e o mini-build aceita qualquer
simbolo pedido que sobreviva ao Kconfig). Pin "# CONFIG_X is not set"
exato, uma vez, em rodin_defconfig E seed-off.config; nenhum
arquivo em arch/arm64/configs/ (qualquer extensao ou subdir:
merge_config aceita qualquer nome, *_defconfig e alvo do make)
pode religar. Linha ancorada:
comentario citando o pin nao conta. COMMON_CLK_MT6899=y segue exigido
e atribuicao extra dele (off/=m, pinado ou fragmento) falha: no
Kconfig a ultima vence e desligaria o provider com o =y presente.
Uso: check-rodin-clk-estrangeiro.py [--root <repo-root>]
"""
import argparse
import re
import sys
from pathlib import Path

BANNED = ("COMMON_CLK_SCMI", "COMMON_CLK_SCPI",
          "COMMON_CLK_CS2000_CP", "COMMON_CLK_PWM",
          "COMMON_CLK_RS9_PCIE", "COMMON_CLK_VC3",
          "COMMON_CLK_VC5", "COMMON_CLK_XLNX_CLKWZRD")
PINNED = ("arch/arm64/configs/rodin_defconfig",
          "arch/arm64/configs/seed-off.config",
          "arch/arm64/configs/rodin-73-clk-ext.config")


def lines_of(path):
    try:
        if not path.is_file() or path.stat().st_size == 0:
            return None
        return path.read_text(encoding="utf-8", errors="strict").splitlines()
    except (OSError, UnicodeDecodeError):
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    root = Path(ap.parse_args().root)
    fails = []
    cfgdir = root / "arch/arm64/configs"
    fragments = (sorted(p for p in cfgdir.rglob("*")
                         if not p.is_dir() or p.is_symlink())
                 if cfgdir.is_dir() else [])
    if not fragments:
        fails.append("arch/arm64/configs/ ausente/vazio")
    for rel in PINNED:
        lines = lines_of(root / rel)
        if lines is None:
            fails.append(f"{rel} ausente/vazio")
            continue
        mt = [ln for ln in lines if re.fullmatch(
            r"# CONFIG_COMMON_CLK_MT6899 is not set"
            r"|CONFIG_COMMON_CLK_MT6899=.*", ln)]
        if mt != ["CONFIG_COMMON_CLK_MT6899=y"]:
            fails.append(f"{rel}: COMMON_CLK_MT6899 != so =y 1x: {mt}")
        for sym in BANNED:
            if lines.count(f"# CONFIG_{sym} is not set") != 1:
                fails.append(f"{rel}: pin off de {sym} != 1x exato")
    for frag in fragments:
        lines = lines_of(frag)
        if lines is None:
            fails.append(f"{frag.relative_to(cfgdir).as_posix()} ausente/vazio")
            continue
        for sym in BANNED:
            bad = [ln for ln in lines
                   if re.fullmatch(rf"CONFIG_{sym}=[ym].*", ln)]
            if bad:
                fails.append(f"{frag.relative_to(cfgdir).as_posix()}: {sym} ligado {bad}")
        bad_mt = [ln for ln in lines if re.fullmatch(
            r"# CONFIG_COMMON_CLK_MT6899 is not set"
            r"|CONFIG_COMMON_CLK_MT6899=(?!y$).*", ln)]
        if bad_mt:
            fails.append(f"{frag.relative_to(cfgdir).as_posix()}: COMMON_CLK_MT6899 desligado {bad_mt}")
    # pinados conferidos a parte tambem (defesa em profundidade)
    for rel in PINNED:
        lines = lines_of(root / rel) or []
        for sym in BANNED:
            if any(re.fullmatch(rf"CONFIG_{sym}=[ym].*", ln) for ln in lines):
                fails.append(f"{rel}: {sym} ligado")
    for f in fails:
        print(f"FAIL clk-estrangeiro: {f}", file=sys.stderr)
    if fails:
        return 1
    print(f"clk-estrangeiro OK: {len(BANNED)} providers off "
          "pinados x3 espelhos, MT6899=y")
    return 0


if __name__ == "__main__":
    sys.exit(main())
