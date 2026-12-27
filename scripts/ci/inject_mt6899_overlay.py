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


def inject_kconfig(root, tree, frag_rel, target_rel, symbol,
                   terminator="endmenu"):
    """terminator=endmenu|endif: injeta antes do fechamento final.
    terminator=None: append EOF (Kconfig sem menu), fail-closed se
    houver if/menu aberto herdando condicao alheia."""
    frag = (root / frag_rel).read_text()
    body = frag[frag.index("config " + symbol):]
    target = tree / target_rel
    text = target.read_text()
    if ("config " + symbol) in text:
        if body.strip() not in text:
            sys.exit(f"FAIL Kconfig: {symbol} ja existe diferente "
                     f"em {target_rel}")
        return
    stripped = text.rstrip()
    if terminator is None:
        opens = sum(1 for ln in text.splitlines()
                    if ln.startswith(("if ", "menu ")))
        closes = sum(1 for ln in text.splitlines()
                     if ln.strip().split("#")[0].strip()
                     in ("endif", "endmenu"))
        if opens > closes:
            sys.exit(f"FAIL Kconfig: {target_rel} sem endmenu e com "
                     f"if/menu aberto ({opens} aberturas, {closes} fechos)")
        target.write_text(stripped + "\n\n" + body.rstrip() + "\n")
        return
    real = next((t for t in (terminator, "endif", "endmenu")
                 if stripped.endswith(t)), None)
    if real is None:
        sys.exit(f"FAIL Kconfig: {target_rel} nao termina em "
                 f"{terminator}")
    head = stripped[: -len(real)].rstrip() + "\n\n"
    target.write_text(head + body.rstrip() + "\n\n" + real + "\n")


def inject_kconfig_before_endmenu(root, tree, frag_rel, target_rel, symbol):
    """drivers/leds/Kconfig fecha com endmenu+endif: inserir antes do
    ultimo endmenu (dentro do menu/if), fail-closed se ausente."""
    frag = (root / frag_rel).read_text()
    body = frag[frag.index("config " + symbol):].strip()
    target = tree / target_rel
    text = target.read_text()
    if ("config " + symbol) in text:
        if body not in text:
            sys.exit(f"FAIL Kconfig: {symbol} ja existe diferente "
                     f"em {target_rel}")
        return
    marker = "\nendmenu\n"
    if marker not in text:
        sys.exit(f"FAIL Kconfig: {target_rel} sem endmenu")
    head, _, tail = text.rpartition(marker)
    target.write_text(head + "\n\n" + body + "\n" + marker + tail)


def inject_makefile(root, tree, frag_rel, target_rel):
    # Alem de obj-: parte de objeto composto ("<obj>-y :=") tambem
    # tem que viajar, senao o .o composto linka vazio em silencio
    # (camera: rodin-mt6899-camera-y := rodin_camera.o).
    import re
    lines = [ln for ln in (root / frag_rel).read_text().splitlines()
             if ln.startswith("obj-")
             or re.match(r"[A-Za-z0-9_-]+-(y|objs)\s*[:+]?=", ln)]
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
    inject_kconfig_before_endmenu(root, tree,
                                  "drivers/mfd/Kconfig.mt6375-rodin",
                                  "drivers/mfd/Kconfig",
                                  "MFD_MT6375_RODIN")
    inject_makefile(root, tree, "drivers/clk/mediatek/Makefile.mt6899",
                    "drivers/clk/mediatek/Makefile")
    inject_makefile(root, tree, "drivers/pinctrl/mediatek/Makefile.mt6899",
                    "drivers/pinctrl/mediatek/Makefile")
    # Touch spi1 CS0 dual-source: sem isto o FT3683G local nunca
    # entra no Kconfig/Makefile da pinada e o mini-build verde nao
    # compila nenhum driver de touch (no DTS segue disabled).
    inject_kconfig(root, tree,
                   "drivers/input/touchscreen/Kconfig.ft3683g",
                   "drivers/input/touchscreen/Kconfig",
                   "TOUCHSCREEN_FOCALTECH_FT3683G", terminator="endif")
    inject_makefile(root, tree,
                    "drivers/input/touchscreen/Makefile.ft3683g",
                    "drivers/input/touchscreen/Makefile")
    print("overlay clk/pinctrl/touch MT6899 OK")
    # DSI skeleton: injeta p/ o mini-build provar compilacao do
    # objeto e o pin not-set do defconfig resolver. Simbolo segue
    # off e o no DTS disabled; nada aqui liga display.
    inject_kconfig(root, tree,
                   "drivers/gpu/drm/mediatek/Kconfig.mt6899-dsi",
                   "drivers/gpu/drm/mediatek/Kconfig",
                   "DRM_MEDIATEK_DSI_MT6899", terminator=None)
    inject_makefile(root, tree,
                    "drivers/gpu/drm/mediatek/Makefile.mt6899-dsi",
                    "drivers/gpu/drm/mediatek/Makefile")
    print("overlay clk/pinctrl/dsi MT6899 OK")
    # PHY MIPI D-PHY: sem isto o fragmento Kconfig/Makefile da lane
    # PHY nunca entrava na arvore pinada e o simbolo do fragmento
    # display-touch era descartado em silencio. Simbolo segue OFF
    # (pin no rodin_defconfig, nos DTS disabled, probe -ENODEV).
    inject_kconfig(root, tree,
                   "drivers/phy/mediatek/Kconfig.mt6899-mipi-dphy",
                   "drivers/phy/mediatek/Kconfig",
                   "PHY_MTK_MIPI_DPHY_MT6899", terminator=None)
    inject_makefile(root, tree,
                    "drivers/phy/mediatek/Makefile.mt6899-mipi-dphy",
                    "drivers/phy/mediatek/Makefile")
    print("overlay clk/pinctrl/phy-mipi-dphy MT6899 OK")
    inject_kconfig(root, tree, "drivers/leds/Kconfig.aw21024",
                   "drivers/leds/Kconfig", "LEDS_AW21024",
                   terminator=None)
    inject_makefile(root, tree, "drivers/leds/Makefile.aw21024",
                    "drivers/leds/Makefile")
    print("overlay clk/pinctrl MT6899 + leds AW21024 OK")
    # Thermal LVTS fail-closed: sem injetar, o simbolo nao existe na
    # arvore pinada, o pin "not set" do defconfig passa por ausencia
    # e mt6899-lvts.c nunca compila nem passa checkpatch (codigo morto
    # fingindo claim do compatible). Injetar nao liga nada: simbolo
    # segue "not set", no DTS disabled, zero cooling-maps.
    inject_kconfig(root, tree, "drivers/thermal/Kconfig.mt6899-lvts",
                   "drivers/thermal/Kconfig", "MTK_MT6899_LVTS_THERMAL",
                   terminator="endif")
    inject_makefile(root, tree, "drivers/thermal/Makefile.mt6899-lvts",
                    "drivers/thermal/Makefile")
    print("overlay clk/pinctrl/thermal-lvts MT6899 OK")
    # SCP/sensorhub: fragmento injetado p/ o simbolo existir e o
    # pin "not set" do defconfig ser conferivel; sem isto o =m do
    # fragmento antigo era simbolo morto e o .c nunca compilava.
    inject_kconfig(root, tree, "drivers/remoteproc/Kconfig.mt6899-scp",
                   "drivers/remoteproc/Kconfig", "MTK_SCP_MT6899")
    inject_makefile(root, tree, "drivers/remoteproc/Makefile.mt6899-scp",
                    "drivers/remoteproc/Makefile")
    print("overlay clk/pinctrl/scp MT6899 OK")
    inject_makefile(root, tree, "drivers/mfd/Makefile.mt6375-rodin",
                    "drivers/mfd/Makefile")
    # MT6363 SPMI/regulator skeleton: sem injetar, o simbolo nao
    # existe na pinada e o .c nunca compila; segue off/disabled.
    inject_kconfig_before_endmenu(root, tree,
                                  "drivers/mfd/Kconfig.mt6363-rodin",
                                  "drivers/mfd/Kconfig",
                                  "MFD_MT6363_RODIN")
    inject_makefile(root, tree, "drivers/mfd/Makefile.mt6363-rodin",
                    "drivers/mfd/Makefile")
    print("overlay clk/pinctrl/mt6375 MT6899 OK")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
