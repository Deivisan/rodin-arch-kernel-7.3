#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Sensores/termica/charger compile-only no mini-build (lane10 noite-0621).

NAO-FLASHABLE, HW=0, sem flip: nenhum simbolo liga, nenhum no sai de
disabled. O que esta guarda prova e so presenca no build: os objetos
compile-only da familia (LVTS termica, SCP/sensorhub, charger MT6363,
sensores IIO rodin, gauge BQ27XXX=m e os MFD MT6363/MT6375) tem que
estar em OBJECTS do mini-build (senao nunca compilam e o CI verde nao
prova nada), as fontes tem que ser copiadas no overlay, os fragmentos
Kconfig/Makefile tem que ser injetados na arvore pinada (senao o pin
"not set" passa por ausencia) e os pins do defconfig tem que seguir
exatos. Remover qualquer peca = FAIL antes do fetch/build.

check(texts) e puro (dict de textos) p/ o teste mutante rodar em
memoria; a CLI le os arquivos reais de --root.
"""
import argparse
import pathlib
import sys

# Objetos que o mini-build tem que compilar e assertar (test -s +
# readelf AArch64 no loop generico de OBJECTS).
OBJECTS = [
    "drivers/thermal/mt6899-lvts.o",
    "drivers/remoteproc/mtk_scp_mt6899.o",
    "drivers/power/supply/mt6363-charger-rodin.o",
    "drivers/power/supply/bq27xxx_battery.o",
    "drivers/power/supply/bq27xxx_battery_i2c.o",
    "drivers/iio/sensors/rodin-mt6899-sensors.o",
    "drivers/mfd/mt6363-rodin.o",
    "drivers/mfd/mt6375-rodin.o",
]

# Fontes locais copiadas p/ a arvore pinada no overlay do mini-build.
OVERLAY_SOURCES = [
    "drivers/thermal/mt6899-lvts.c",
    "drivers/remoteproc/mtk_scp_mt6899.c",
    "drivers/power/supply/mt6363-charger-rodin.c",
    "drivers/power/supply/mt6363-charger-gate.h",
    "drivers/iio/sensors/rodin-mt6899-sensors.c",
    "include/rodin/failclosed_probe.h",
    "drivers/mfd/mt6363-rodin.c",
    "drivers/mfd/mt6375-rodin.c",
]

# Fragmentos injetados na arvore pinada (simbolo existe => pin
# "not set" e conferivel; sem injecao o simbolo e morto).
INJECT_FRAGMENTS = [
    "drivers/thermal/Kconfig.mt6899-lvts",
    "drivers/remoteproc/Kconfig.mt6899-scp",
    "drivers/power/supply/Kconfig.mt6363-charger-rodin",
    "drivers/power/supply/Makefile.mt6363-charger-rodin",
    "drivers/iio/sensors/Kconfig.fragment",
    "drivers/iio/sensors/Makefile.fragment",
    "drivers/mfd/Kconfig.mt6363-rodin",
    "drivers/mfd/Kconfig.mt6375-rodin",
]

# Pins exatos do rodin_defconfig: compile-only nao e flip.
DEFCONFIG_PINS = [
    "# CONFIG_MTK_MT6899_LVTS_THERMAL is not set",
    "# CONFIG_MTK_SCP_MT6899 is not set",
    "# CONFIG_CHARGER_MT6363_RODIN is not set",
    "# CONFIG_RODIN_MT6899_SENSORS is not set",
    "# CONFIG_MFD_MT6363_RODIN is not set",
    "# CONFIG_IIO is not set",
    "# CONFIG_HWMON is not set",
    "CONFIG_POWER_SUPPLY=y",
    "CONFIG_BATTERY_BQ27XXX=m",
    "CONFIG_BATTERY_BQ27XXX_I2C=m",
    "CONFIG_MFD_MT6375_RODIN=m",
    "CONFIG_THERMAL=y",
    "CONFIG_THERMAL_OF=y",
]

# Pos-Image: objeto compile-only nao linka no Image nem vira .ko.
NOT_LINKED_PROBES = [
    "mt6899_lvts_probe",
    "mt6899_scp_probe",
    "mt6363_charger_probe",
    "rodin_sensors_probe",
    "mt6363_probe",
    "mt6375_probe",
]
NOT_LINKED_KOS = [
    "mt6899-lvts.ko",
    "mtk_scp_mt6899.ko",
    "mt6363-charger-rodin.ko",
    "rodin-mt6899-sensors.ko",
    "mt6363-rodin.ko",
    "mt6375-rodin.ko",
]

# checkpatch --strict tambem nas fontes novas da familia.
CHECKPATCH_SOURCES = [
    "drivers/thermal/mt6899-lvts.c",
    "drivers/remoteproc/mtk_scp_mt6899.c",
    "drivers/power/supply/mt6363-charger-rodin.c",
    "drivers/iio/sensors/rodin-mt6899-sensors.c",
]


def check(texts):
    """texts: dict mini/inject/defconfig/mkfrag_sensors/mkfrag_charger.
    Retorna lista de erros (vazia = PASS)."""
    errs = []
    mini = texts.get("mini", "")
    inject = texts.get("inject", "")
    defconfig = texts.get("defconfig", "")
    mini_lines = [ln.strip() for ln in mini.splitlines()]
    def_lines = [ln.strip() for ln in defconfig.splitlines()]

    for obj in OBJECTS:
        if obj not in mini_lines:
            errs.append(f"mini-build OBJECTS sem {obj} "
                        "(objeto nunca compila, CI verde sem prova)")
    for src in OVERLAY_SOURCES:
        if src not in mini:
            errs.append(f"mini-build overlay sem cp de {src}")
    for frag in INJECT_FRAGMENTS:
        if frag not in inject:
            errs.append(f"inject_mt6899_overlay sem {frag} "
                        "(simbolo morto, pin passa por ausencia)")
    for pin in DEFCONFIG_PINS:
        if pin not in def_lines:
            errs.append(f"defconfig sem pin exato: {pin} (flip/remocao)")
    # LVTS tem grep literal; a familia usa loop `grep -q " $probe\$"`.
    if 'grep -q " $probe\\$"' not in mini:
        errs.append("mini-build sem loop assert not-linked ($probe)")
    for probe in NOT_LINKED_PROBES:
        if probe not in mini:
            errs.append(f"mini-build sem assert not-linked de {probe}")
    for ko in NOT_LINKED_KOS:
        if ko not in mini:
            errs.append(f"mini-build sem assert de ausencia de {ko}")
    # checkpatch: fonte tem que aparecer alem do overlay/OBJECTS,
    # na lista do checkpatch.pl (linha com $ROOT/<fonte>).
    for src in CHECKPATCH_SOURCES:
        if f'"$ROOT/{src}"' not in mini and not (
                '"${latent_all[@]}"' in mini and src in mini):
            errs.append(f"mini-build checkpatch sem {src}")
    # Fragmentos Makefile: obj- casa com o objeto assertado.
    if "obj-$(CONFIG_CHARGER_MT6363_RODIN)" not in \
            texts.get("mkfrag_charger", "") or \
            "mt6363-charger-rodin.o" not in texts.get("mkfrag_charger", ""):
        errs.append("Makefile.mt6363-charger-rodin sem obj- do charger")
    if "obj-$(CONFIG_RODIN_MT6899_SENSORS)" not in \
            texts.get("mkfrag_sensors", "") or \
            "sensors/rodin-mt6899-sensors.o" not in \
            texts.get("mkfrag_sensors", ""):
        errs.append("Makefile.fragment sensores sem "
                    "obj- sensors/rodin-mt6899-sensors.o "
                    "(injecao e em drivers/iio/Makefile)")
    # A propria guarda tem que ser chamada no mini-build (anti-orfao).
    if "check-rodin-sens-term-chg-build.py" not in mini:
        errs.append("mini-build nao chama check-rodin-sens-term-chg-build.py")
    return errs


def load(root):
    root = pathlib.Path(root)
    files = {
        "mini": "scripts/ci/mini-build.sh",
        "inject": "scripts/ci/inject_mt6899_overlay.py",
        "defconfig": "arch/arm64/configs/rodin_defconfig",
        "mkfrag_sensors": "drivers/iio/sensors/Makefile.fragment",
        "mkfrag_charger": "drivers/power/supply/Makefile.mt6363-charger-rodin",
    }
    texts = {}
    for key, rel in files.items():
        path = root / rel
        if not path.is_file() or path.stat().st_size == 0:
            sys.exit(f"FAIL sens-term-chg: ausente/vazio: {rel}")
        texts[key] = path.read_text()
    for src in OVERLAY_SOURCES:
        path = root / src
        if not path.is_file() or path.stat().st_size == 0:
            sys.exit(f"FAIL sens-term-chg: fonte ausente/vazia: {src}")
    return texts


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    args = ap.parse_args(argv)
    errs = check(load(args.root))
    if errs:
        for err in errs:
            print(f"FAIL sens-term-chg: {err}", file=sys.stderr)
        return 1
    print("sens-term-chg OK: objetos compile-only presentes, pins off, "
          "zero flip (NAO-FLASHABLE, HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
