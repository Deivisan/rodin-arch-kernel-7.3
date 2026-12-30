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


def blocos(txt, inicio):
    """Corpos {..} de cada bloco iniciado por regex (conta chaves)."""
    corpos = []
    for m in re.finditer(inicio, txt):
        i = txt.index("{", m.start())
        prof = 0
        for j in range(i, len(txt)):
            prof += (txt[j] == "{") - (txt[j] == "}")
            if prof == 0:
                corpos.append(txt[i + 1:j])
                break
    return corpos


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
    # Fail-closed: existir um re-disable nao basta -- um 2o bloco
    # &rodin_gpio_keys{status="okay";key{gpios=...}} (sem token
    # proibido) ou /delete-property/ status no bloco unico
    # rearmaria KEYBOARD_GPIO=y por cima do disabled.
    # A contagem cobre TODOS os DTS e as duas formas: um
    # &rodin_gpio_keys{status="okay";lid{gpios=...}} no
    # mt6899-sensors.dtsi (ou no fragmento) rearmava o no sem
    # token proibido, pois so fragmento-def/placa-ref eram
    # contados. Idem um 2o no compatible="gpio-keys" avulso.
    esperado = {(0, "def"): 1, (2, "ref"): 1}
    for idx, rel in enumerate(DTS):
        texto = sem_comentarios(ler(raiz, rel))
        ncomp = len(re.findall(r'compatible\s*=\s*"gpio-keys"\s*;',
                               texto))
        if ncomp != (1 if idx == 0 else 0):
            erros.append(f"{rel}: {ncomp} compatible gpio-keys "
                         f"(esperado {1 if idx == 0 else 0})")
        for forma, padrao in (
                ("def", r"rodin_gpio_keys\s*:\s*gpio-keys\s*\{"),
                ("ref", r"&rodin_gpio_keys\s*\{")):
            corpos = blocos(texto, padrao)
            if len(corpos) != esperado.get((idx, forma), 0):
                erros.append(f"{rel}: {len(corpos)} blocos gpio-keys "
                             f"({forma}, esperado "
                             f"{esperado.get((idx, forma), 0)})")
            for corpo in corpos:
                if re.search(r'status\s*=\s*"okay"|/delete-property/'
                             r'|\bgpios\b', corpo):
                    erros.append(f"{rel}: gpio-keys com status okay, "
                                 f"/delete-property/ ou gpios inventado")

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
