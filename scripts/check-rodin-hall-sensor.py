#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Guarda fail-closed hall-sensor (flip cover) do rodin, NAO-FLASHABLE.

HW=0/190: nenhum GPIO/IRQ de hall foi extraido de registro vendor
autorizado, logo nenhum no hall pode existir ainda. O mecanismo
upstream seria filho de gpio-keys (linux,input-type=EV_SW,
linux,code=SW_LID, gpios, wakeup-source) -- e KEYBOARD_GPIO=y ja
esta armado, entao um filho avulso/inventado sondaria no probe se o
pai um dia ligar p/ volume/power. Este checker reprova, nas fontes:
  - qualquer token hall/lid/flip-cover/SW_LID/EV_SW/linux,code
    fora de comentario nos fragmentos DTS do tema;
  - gpio-keys sem status="disabled" no fragmento ou sem o
    re-disable redundante na placa, ou gpios= inventado;
  - binding local *hall*/*gpio-keys* (upstream ja descreve
    gpio-keys; copia local duplicaria/inventaria hardware);
  - config: KEYBOARD_GPIO=y/POLLED=m/INPUT_MISC=y divergente
    entre defconfig/seed/fragmento, qualquer CONFIG_*HALL*=y/m,
    ou magnetometro IIO ligado (hall != magnetometro QMC6308,
    que vive atras do SCP/sensorhub nao portado).
Uso: check-rodin-hall-sensor.py [raiz-da-arvore]  (default ".")
"""
import glob
import os
import re
import sys

DTS = ["arch/arm64/boot/dts/mediatek/mt6899-input-haptics.dtsi",
       "arch/arm64/boot/dts/mediatek/mt6899-sensors.dtsi",
       "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts"]
CONFIGS = ["arch/arm64/configs/rodin_defconfig",
           "arch/arm64/configs/seed-off.config",
           "arch/arm64/configs/rodin-73-input-haptics.config",
           "arch/arm64/configs/rodin-73-hall-sensor.config"]
PINS = {"CONFIG_KEYBOARD_GPIO": "y",
        "CONFIG_KEYBOARD_GPIO_POLLED": "m",
        "CONFIG_INPUT_MISC": "y"}
PROIBIDO = re.compile(r"hall|flip[-_ ]?cover|SW_LID|EV_SW|"
                      r"linux,code|linux,input-type", re.I)


def ler(raiz, rel):
    with open(os.path.join(raiz, rel)) as f:
        return f.read()


def sem_comentarios(txt):
    txt = re.sub(r"/\*.*?\*/", "", txt, flags=re.S)
    return re.sub(r"//[^\n]*", "", txt)


def main():
    raiz = sys.argv[1] if len(sys.argv) > 1 else "."
    erros = []

    for rel in DTS:
        corpo = sem_comentarios(ler(raiz, rel))
        m = PROIBIDO.search(corpo)
        if m:
            erros.append(f"{rel}: token proibido {m.group(0)!r} "
                         f"(hall sem registro vendor = hardware inventado)")
    frag = sem_comentarios(ler(raiz, DTS[0]))
    if not re.search(r'compatible\s*=\s*"gpio-keys";\s*'
                     r'status\s*=\s*"disabled";', frag):
        erros.append("fragmento: gpio-keys ausente ou nao disabled")
    if "gpios" in frag:
        erros.append("fragmento: gpios= inventado (sem registro vendor)")
    placa = sem_comentarios(ler(raiz, DTS[2]))
    if not re.search(r'&rodin_gpio_keys\s*\{\s*status\s*=\s*"disabled";',
                     placa):
        erros.append("placa: re-disable &rodin_gpio_keys ausente")

    for padrao in ("Documentation/devicetree/bindings/input/*hall*",
                   "Documentation/devicetree/bindings/input/*gpio-keys*",
                   "Documentation/devicetree/bindings/input/*lid*"):
        for achado in glob.glob(os.path.join(raiz, padrao)):
            erros.append(f"binding local proibido: {achado}")

    for rel in CONFIGS:
        txt = ler(raiz, rel)
        for simbolo, valor in PINS.items():
            if rel.endswith("rodin-73-input-haptics.config") \
                    and simbolo == "CONFIG_INPUT_MISC":
                continue  # fragmento espelha so keys/haptics
            if not re.search(rf"^{simbolo}={valor}$", txt, re.M):
                erros.append(f"{rel}: {simbolo}={valor} ausente/divergente")
        # _HALL_/_HALL fim/CONFIG_HALL: MATCHALL nao e hall sensor
        for m in re.finditer(r"^(CONFIG_(?:\w+_)?HALL(?:_\w+)?)=([ym])$",
                             txt, re.M):
            erros.append(f"{rel}: {m.group(1)}={m.group(2)} "
                         f"(sem driver hall provado p/ rodin)")
    if not re.search(r"^# CONFIG_IIO_ST_MAGN_3AXIS is not set$",
                     ler(raiz, CONFIGS[0]), re.M):
        erros.append("defconfig: IIO_ST_MAGN_3AXIS nao pinado OFF "
                     "(magnetometro e do sensorhub, nao hall AP)")

    if erros:
        for e in erros:
            print(f"FAIL hall-sensor: {e}", file=sys.stderr)
        return 1
    print("hall-sensor OK: sem no/binding/config hall, gpio-keys "
          "disabled+re-disable, pins identicos (NAO-FLASHABLE, HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
