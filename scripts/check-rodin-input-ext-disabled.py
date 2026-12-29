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
import argparse
import re
import sys
from pathlib import Path

OFF = ("KEYBOARD_CROS_EC", "MOUSE_ELAN_I2C", "INPUT_JOYSTICK",
       "JOYSTICK_XPAD", "SERIO_AMBAKMI",
       "KEYBOARD_ATKBD", "INPUT_LEDS", "INPUT_MOUSEDEV",
       "INPUT_JOYDEV", "INPUT_TABLET", "GAMEPORT")
ALLOW = {"CONFIG_KEYBOARD_GPIO=y", "CONFIG_KEYBOARD_GPIO_POLLED=m"}
FAMILY = re.compile(r"^CONFIG_(KEYBOARD|MOUSE|JOYSTICK)_[A-Z0-9_]+=[ym]$")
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
        if any(re.match(rf"^CONFIG_{sym}=", ln) for ln in lines):
            return fail(f"CONFIG_{sym} ligado apesar do pin")
    for ln in lines:
        if FAMILY.match(ln) and ln not in ALLOW:
            return fail(f"familia estrangeira ligada: {ln}")
        if ln.startswith("CONFIG_SERIO_AMBAKMI="):
            return fail(f"AMBA KMI ligado: {ln}")
    seen = [ln.split("=")[0] for ln in lines
            if re.match(r"^CONFIG_[A-Z0-9_]+=", ln)]
    dup = {s for s in seen if seen.count(s) > 1}
    if dup:
        return fail(f"simbolo duplicado: {sorted(dup)}")
    text = re.sub(r"/\*.*?\*/", " ", dts.read_text(errors="strict"),
                  flags=re.S)
    text = re.sub(r"//[^\n]*", " ", text).lower()
    for tok in DTS_TOKENS:
        if tok in text:
            return fail(f"token estrangeiro no DTS rodin: {tok}")
    print("input-ext OK: CROS_EC/ELAN_I2C/JOYSTICK/XPAD/AMBAKMI + "
          "ATKBD/LEDS/MOUSEDEV/JOYDEV/TABLET/GAMEPORT off, "
          "familia fechada (excecao gpio-keys), DTS sem no estrangeiro")
    return 0


if __name__ == "__main__":
    sys.exit(main())
