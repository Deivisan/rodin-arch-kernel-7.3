#!/usr/bin/env python3
# Fail-closed: keyboard/mouse/joystick estrangeiros off no rodin.
# NAO-FLASHABLE, HW=0. Sem no DTS no mt6899-rodin.dts para ChromeOS
# EC, touchpad Elan I2C, Xbox pad ou AMBA KMI; ligados, so incham o
# Image/.ko e um bind futuro vira superficie sem provider provado.
# Distinto de HID (lane 1810), touch SPI1 (1757) e gpio-keys (1785):
# KEYBOARD_GPIO/POLLED pre-existentes sao a unica excecao da familia.
# Usage: check-rodin-input-ext-disabled.py [--root <repo-root>]
# Pin ausente/duplicado, pin so em comentario, qualquer outro
# CONFIG_KEYBOARD_*/MOUSE_*/JOYSTICK_* =y/=m, ou token estrangeiro
# no DTS (fora de comentario) = FAIL, nunca skip.
# Residuais do fragmento rodin-73-input-ext.config tambem pinados
# aqui: KEYBOARD_ATKBD/INPUT_LEDS sao default-on no Kconfig vanilla
# (mini-build so os via no .config resolvido, tarde demais p/ gate
# de fonte) e INPUT_MOUSEDEV/JOYDEV/TABLET/GAMEPORT nao casam a
# regex de familia -- sem pin exato, apagar o pin ou religar =y
# apos o pin passava neste checker (fail-open).
# Censo (lote0452): so o rodin_defconfig e o mt6899-rodin.dts eram
# lidos, entao CONFIG estrangeiro em qualquer fragmento
# arch/arm64/configs/*.config (merge_config funde todos, inclusive
# subdiretorio) e token estrangeiro em .dtsi/.inc incluido passavam
# sem reprovar; idem familia com comentario trailing (regex
# ancorada no fim da linha). Agora todo arquivo sob configs/ e sob
# dts/mediatek/ (recursivo, qualquer sufixo) e censado; censo vazio
# e FAIL, nunca skip. Pin exato segue exigido no rodin_defconfig.
import argparse
import re
import sys
from pathlib import Path

OFF = ("KEYBOARD_CROS_EC", "MOUSE_ELAN_I2C", "INPUT_JOYSTICK",
       "JOYSTICK_XPAD", "SERIO_AMBAKMI",
       "KEYBOARD_ATKBD", "INPUT_LEDS", "INPUT_MOUSEDEV",
       "INPUT_JOYDEV", "INPUT_TABLET", "GAMEPORT")
ALLOW = {"CONFIG_KEYBOARD_GPIO=y", "CONFIG_KEYBOARD_GPIO_POLLED=m"}
FAMILY = re.compile(
    r"^CONFIG_(KEYBOARD|MOUSE|JOYSTICK)_[A-Z0-9_]+=[ym](?:\s|#|$)")
DTS_TOKENS = ("cros-ec", "elan", "xpad", "ambakmi", "joystick")


def fail(msg):
    print(f"FAIL input-ext: {msg}", file=sys.stderr)
    return 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    root = Path(ap.parse_args().root)
    defconfig = root / "arch/arm64/configs/rodin_defconfig"
    dts = root / "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts"
    for path in (defconfig, dts):
        if not path.is_file() or not path.stat().st_size:
            return fail(f"ausente/vazio: {path}")
    lines = defconfig.read_text(errors="strict").splitlines()
    for sym in OFF:
        pin = f"# CONFIG_{sym} is not set"
        if lines.count(pin) != 1:
            return fail(f"pin exato x{lines.count(pin)} (esperado 1): {pin}")
    # Censo de configs: fragmento fundido depois do defconfig religa
    # o simbolo mesmo com pin exato presente (last-wins do merge).
    cfgdir = root / "arch/arm64/configs"
    configs = sorted(p for p in cfgdir.rglob("*") if p.is_file())
    if not configs:
        return fail("censo vazio: nenhum config em arch/arm64/configs")
    for cfg in configs:
        rel = cfg.relative_to(root).as_posix()
        for ln in cfg.read_text(errors="strict").splitlines():
            for sym in OFF:
                if re.match(rf"^CONFIG_{sym}=", ln):
                    return fail(f"CONFIG_{sym} ligado em {rel}: {ln}")
            if FAMILY.match(ln) and ln not in ALLOW:
                return fail(f"familia estrangeira ligada em {rel}: {ln}")
            if ln.startswith("CONFIG_SERIO_AMBAKMI="):
                return fail(f"AMBA KMI ligado em {rel}: {ln}")
    seen = [ln.split("=")[0] for ln in lines
            if re.match(r"^CONFIG_[A-Z0-9_]+=", ln)]
    dup = {s for s in seen if seen.count(s) > 1}
    if dup:
        return fail(f"simbolo duplicado: {sorted(dup)}")
    # Censo DTS: token em qualquer arquivo sob dts/mediatek (dtsi
    # incluido, .inc, subdiretorio), fora de comentario, reprova.
    dtsdir = root / "arch/arm64/boot/dts/mediatek"
    dtsfiles = sorted(p for p in dtsdir.rglob("*") if p.is_file())
    if not dtsfiles:
        return fail("censo vazio: nenhum arquivo em dts/mediatek")
    for dtsfile in dtsfiles:
        text = re.sub(r"/\*.*?\*/", " ",
                      dtsfile.read_text(errors="strict"), flags=re.S)
        text = re.sub(r"//[^\n]*", " ", text).lower()
        for tok in DTS_TOKENS:
            if tok in text:
                rel = dtsfile.relative_to(root).as_posix()
                return fail(f"token estrangeiro em {rel}: {tok}")
    print("input-ext OK: CROS_EC/ELAN_I2C/JOYSTICK/XPAD/AMBAKMI + "
          "ATKBD/LEDS/MOUSEDEV/JOYDEV/TABLET/GAMEPORT off, "
          "familia fechada (excecao gpio-keys), DTS sem no estrangeiro")
    return 0


if __name__ == "__main__":
    sys.exit(main())
