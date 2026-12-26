#!/usr/bin/env python3
# LED/backlight estrangeiro fora do rodin: fail-closed. NAO-FLASHABLE.
# O rodin (MT6899) so tem o AW21024 (no disabled; lane 1773 cuida
# dele, este checker NAO o exige nem o proibe). Os chips abaixo nao
# tem no no DT rodin: ligados =m no defconfig, compilavam e podiam
# bindar num overlay errado, e o mini-build so conferia que o
# simbolo resolvia no Kconfig. Pin explicito "is not set" e
# obrigatorio: apagar a linha tambem reprova (regressao silenciosa
# via olddefconfig/savedefconfig nao passa).
# Uso: check-rodin-led-estrangeiro-disabled.py [rodin_defconfig]
import pathlib
import re
import sys

ESTRANGEIROS = (
    "CONFIG_LEDS_LM3692X",        # TI flash LED
    "CONFIG_LEDS_PCA9532",        # NXP I2C LED
    "CONFIG_LEDS_PWM_MULTICOLOR", # sem no pwm-leds multicolor rodin
    "CONFIG_SEG_LED_GPIO",        # display 7 segmentos
    "CONFIG_BACKLIGHT_QCOM_WLED", # Qualcomm WLED
    "CONFIG_BACKLIGHT_LP855X",    # TI backlight
    "CONFIG_CROS_KBD_LED_BACKLIGHT",  # Chromebook EC
)


def check_text(text):
    fails = []
    for sym in ESTRANGEIROS:
        pins = len(re.findall(rf"^# {sym} is not set$", text, re.M))
        ligados = re.findall(rf"^{sym}=.*$", text, re.M)
        if ligados:
            fails.append(f"{sym} ligado estrangeiro: {ligados}")
        if pins != 1:
            fails.append(f"{sym}: pin 'is not set' x{pins}, esperado x1")
        # linha malformada/comentada nao conta como pin nem como off
        for line in text.splitlines():
            if sym in line and line not in (
                    f"# {sym} is not set",) and not re.match(
                    rf"^{sym}=[ym]$", line):
                fails.append(f"{sym}: linha malformada: {line!r}")
    return fails


def main():
    here = pathlib.Path(__file__).resolve()
    cfg = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else (
        here.parent.parent / "arch/arm64/configs/rodin_defconfig")
    if not cfg.is_file():
        print(f"FAIL: defconfig ausente: {cfg}")
        return 1
    fails = check_text(cfg.read_text())
    for f in fails:
        print(f"FAIL led-estrangeiro: {f}", file=sys.stderr)
    if fails:
        return 1
    print(f"led-estrangeiro OK: {len(ESTRANGEIROS)} pins off, "
          "AW21024 fora do escopo (1773)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
