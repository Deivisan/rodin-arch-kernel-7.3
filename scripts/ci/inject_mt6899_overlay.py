#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Injeta fragmentos Kconfig/Makefile MT6899 na arvore pinada.

NAO-FLASHABLE, HW=0. Fail-closed e idempotente: marcador ausente,
simbolo duplicado/divergente, fragmento sem linha obj- ou com linha
obj- duplicada derruba o mini-build em vez de linkar pela metade.

Um fragmento pode ter varias linhas obj- (pinctrl: pinctrl-mt6899.o
built-in + mtk-eint-mt6899.o data-only, simbolo desligado no
defconfig); todas sao injetadas, nenhuma e descartada em silencio.
"""
import pathlib
import sys


def inject_kconfig(root, tree, frag_rel, target_rel, symbol):
    frag = (root / frag_rel).read_text()
    # Fragmento tem cabecalho explicativo; o config comeca no simbolo.
    body = frag[frag.index("config " + symbol):]
    target = tree / target_rel
    text = target.read_text()
    if ("config " + symbol) in text:
        if body.strip() not in text:
            sys.exit(f"FAIL Kconfig: {symbol} ja existe diferente "
                     f"em {target_rel}")
        return
    if not text.rstrip().endswith("endmenu"):
        sys.exit(f"FAIL Kconfig: {target_rel} nao termina em endmenu")
    head = text.rstrip()[: -len("endmenu")].rstrip() + "\n\n"
    target.write_text(head + body.rstrip() + "\n\nendmenu\n")


def inject_makefile(root, tree, frag_rel, target_rel):
    lines = [ln for ln in (root / frag_rel).read_text().splitlines()
             if ln.startswith("obj-")]
    if not lines:
        sys.exit(f"FAIL Makefile: {frag_rel} sem linha obj-")
    if len(lines) != len(set(lines)):
        sys.exit(f"FAIL Makefile: {frag_rel} com linha obj- duplicada")
    target = tree / target_rel
    existing = target.read_text().splitlines()
    missing = [ln for ln in lines if ln not in existing]
    if missing:
        target.write_text(target.read_text().rstrip() + "\n"
                          + "\n".join(missing) + "\n")


def main(argv):
    if len(argv) != 3:
        sys.exit("uso: inject_mt6899_overlay.py ROOT TREE")
    root, tree = pathlib.Path(argv[1]), pathlib.Path(argv[2])
    inject_kconfig(root, tree, "drivers/clk/mediatek/Kconfig.mt6899",
                   "drivers/clk/mediatek/Kconfig", "COMMON_CLK_MT6899")
    inject_kconfig(root, tree, "drivers/pinctrl/mediatek/Kconfig.mt6899",
                   "drivers/pinctrl/mediatek/Kconfig", "PINCTRL_MT6899")
    inject_makefile(root, tree, "drivers/clk/mediatek/Makefile.mt6899",
                    "drivers/clk/mediatek/Makefile")
    inject_makefile(root, tree, "drivers/pinctrl/mediatek/Makefile.mt6899",
                    "drivers/pinctrl/mediatek/Makefile")
    print("overlay clk/pinctrl MT6899 OK")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
