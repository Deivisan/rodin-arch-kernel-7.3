#!/usr/bin/env python3
# Fail-closed: nenhum hwmon/sensor/fan estrangeiro nem residual
# default/select no rodin (MT6899). NAO-FLASHABLE, HW=0, 85,26% @04c4667 (162/190 @04c4667).
#
# Superset lane1898 sobre a 1820 (nunca integrada; ela so guardava
# HWMON/THERMAL_HWMON/SENSORS_* no mini-build). Furos NOVOS aqui:
#  - HWMON_*: a regex da 1820, ^CONFIG_(HWMON|THERMAL_HWMON|
#    SENSORS_...)=[ym]$, NAO casa CONFIG_HWMON_VID=y nem
#    CONFIG_HWMON_DEBUG_CHIP=y (o "_" quebra a alternativa HWMON).
#    HWMON_VID e tristate sem prompt, selecionado por dezenas de
#    SENSORS_* upstream (ADM1025/IT87/LM85/...); HWMON_DEBUG_CHIP
#    e bool dentro do menu HWMON. Idem I8K/MAX31827, simbolos do
#    drivers/hwmon/Kconfig sem prefixo SENSORS_.
#  - default/select: HWMON default y, THERMAL_HWMON default y
#    (THERMAL=y), SENSORS_CROS_EC default MFD_CROS_EC_DEV,
#    SENSORS_IBMPOWERNV default y, SENSORS_SPD5118_DETECT
#    default (!DMI || !X86) = y em arm64 se o pai ligar.
#  - pin sem espelho: defconfig, seed-off E fragmento
#    rodin-73-hwmon-ext.config tem o MESMO conjunto de 23 pins
#    off, 1x cada (HWMON e SENSORS_ISL29018 ja existiam nos dois
#    primeiros; o fragmento e o terceiro espelho).
#  - checker orfao: exige a propria linha de wiring 1x em
#    mini-build.sh e build-rodin-dtb.sh e a guarda de familia no
#    .config resolvido do mini-build; remover = FAIL.
#  - substring: parse ancorado linha inteira. Pin de HWMON_VID nao
#    satisfaz HWMON, comentario com o texto do pin nao conta, e
#    FANOTIFY=y (fsnotify) nao e fan. Censo fechado: todo simbolo
#    *HWMON*/SENSORS_*/*_FAN*/I8K/MAX31827 citado em config ou
#    fragmento vizinho tem de estar na lista como pin off (ou na
#    allowlist exata abaixo); simbolo novo = FAIL.
#  - DTS: compatible parseado fora de comentario, nao substring,
#    e TODAS as strings da lista sao auditadas: compatible =
#    "mediatek,...", "nxp,pwm-fan" escondia o fan estrangeiro na
#    2a string, pois a regex antiga so capturava a 1a. Lista
#    multilinha idem; maiuscula nao escapa (lower). Atribuicao
#    sem string nenhuma = FAIL (nunca skip).
# Arquivo ausente/vazio = FAIL, nunca skip (anti-Skipped).
#
# Usage: check-rodin-hwmon-estrangeiro.py [--root <repo-root>]
import argparse
import re
import sys
from pathlib import Path

PINS = (
    # core + HWMON_* que a regex da 1820 nao casava
    "HWMON", "HWMON_VID", "HWMON_DEBUG_CHIP", "THERMAL_HWMON",
    # hwmon/Kconfig sem prefixo SENSORS_
    "I8K", "MAX31827",
    # default y / default <pai> / default arm64
    "SENSORS_CROS_EC", "SENSORS_IBMPOWERNV",
    "SENSORS_SPD5118", "SENSORS_SPD5118_DETECT",
    "SENSORS_W83795", "SENSORS_W83795_FANCTRL",
    # ponte IIO -> hwmon
    "SENSORS_IIO_HWMON",
    # fan estrangeiro (rodin nao tem fan nem no DTS)
    "SENSORS_GPIO_FAN", "SENSORS_PWM_FAN", "SENSORS_AXI_FAN_CONTROL",
    "SENSORS_SURFACE_FAN", "SENSORS_YOGAFAN", "SENSORS_MLXREG_FAN",
    "SENSORS_GXP_FAN_CTRL", "SENSORS_ARCTIC_FAN_CONTROLLER",
    "KHADAS_MCU_FAN_THERMAL",
    # ja pinado no defconfig/seed (cascata IIO), entra no espelho
    "SENSORS_ISL29018",
)
# Substring legitima, fora da familia: FANOTIFY e fsnotify (on);
# os demais tem de seguir off se citados.
ALLOW_ANY = frozenset({"FANOTIFY", "FANOTIFY_ACCESS_PERMISSIONS"})
ALLOW_OFF = frozenset({
    "REGULATOR_FAN53555", "IIO_CROS_EC_SENSORS",
    "IIO_CROS_EC_SENSORS_CORE",
})
WIRING_MINI = 'python3 "$ROOT/scripts/check-rodin-hwmon-estrangeiro.py" --root "$ROOT"'
WIRING_DTB = 'python3 "$root/scripts/check-rodin-hwmon-estrangeiro.py" --root "$root"'
GUARD_MARKER = "CONFIG_([A-Z0-9_]*HWMON[A-Z0-9_]*|SENSORS_"
LINE_ON = re.compile(r"^CONFIG_([A-Z0-9_]+)=(.*)$")
LINE_OFF = re.compile(r"^# CONFIG_([A-Z0-9_]+) is not set$")


def parse_config(texto):
    """simbolo -> [valores], ancorado linha inteira (sem substring)."""
    out = {}
    for linha in texto.splitlines():
        m = LINE_ON.match(linha)
        if m:
            out.setdefault(m.group(1), []).append(m.group(2))
            continue
        m = LINE_OFF.match(linha)
        if m:
            out.setdefault(m.group(1), []).append("n")
    return out


def eh_familia(sym):
    return ("HWMON" in sym or sym.startswith("SENSORS_")
            or "_FAN" in sym or sym.startswith("FAN_")
            or sym in ("I8K", "MAX31827"))


def _censo(nome, cfg, erros):
    for sym, vals in sorted(cfg.items()):
        if not eh_familia(sym) or sym in ALLOW_ANY:
            continue
        if sym in ALLOW_OFF:
            if vals != ["n"]:
                erros.append(f"{nome}: {sym}={vals} (allowlist off)")
        elif sym not in PINS:
            erros.append(f"{nome}: simbolo hwmon fora do censo: {sym}={vals}")
        elif vals != ["n"]:
            erros.append(f"{nome}: pin {sym}={vals} (esperado off 1x)")


def check_texts(defconfig, seed, fragmento, fragmentos, mini, dtb_sh, dts):
    """fragmentos: dict nome->texto (vizinhos); dts: dict nome->texto."""
    erros = []
    for nome, texto in (("defconfig", defconfig), ("seed-off", seed),
                        ("rodin-73-hwmon-ext.config", fragmento)):
        if not texto.strip():
            erros.append(f"{nome}: ausente/vazio")
            continue
        cfg = parse_config(texto)
        for pin in PINS:
            if cfg.get(pin) != ["n"]:
                erros.append(
                    f"{nome}: pin {pin}={cfg.get(pin)} (esperado off 1x)")
        _censo(nome, cfg, erros)
    for nome in ("defconfig", "seed-off"):
        cfg = parse_config(defconfig if nome == "defconfig" else seed)
        arch_on = sorted(s for s, v in cfg.items()
                         if s.startswith("ARCH_") and v == ["y"])
        if arch_on != ["ARCH_MEDIATEK"]:
            erros.append(f"{nome}: ARCH_*=y {arch_on} != [ARCH_MEDIATEK]")
    if not fragmentos:
        erros.append("fragmentos vizinhos: nenhum (censo vazio)")
    for nome, texto in sorted(fragmentos.items()):
        if not texto.strip():
            erros.append(f"{nome}: ausente/vazio")
            continue
        _censo(nome, parse_config(texto), erros)
    if mini.splitlines().count(WIRING_MINI) != 1:
        erros.append("mini-build.sh: wiring do checker != 1x (orfao)")
    if GUARD_MARKER not in mini:
        erros.append("mini-build.sh: guarda HWMON_* no .config ausente")
    if dtb_sh.splitlines().count(WIRING_DTB) != 1:
        erros.append("build-rodin-dtb.sh: wiring do checker != 1x (orfao)")
    if not dts:
        erros.append("DTS: nenhum mt6899*.dts* (censo vazio)")
    for nome, texto in sorted(dts.items()):
        sem_comentario = re.sub(r"/\*.*?\*/", "", texto, flags=re.S)
        sem_comentario = re.sub(r"//[^\n]*", "", sem_comentario)
        # Audita TODAS as strings de cada compatible (a 1a so nao
        # basta: "mediatek,x", "nxp,pwm-fan" passava). [^;]+ cobre
        # lista multilinha; sem string = forma nao auditavel, FAIL.
        for lista in re.findall(r"(?<![\w,-])compatible\s*=\s*([^;]+);",
                                sem_comentario):
            compats = re.findall(r'"([^"]*)"', lista)
            if not compats:
                erros.append(f"{nome}: compatible sem string: "
                             f"{lista.strip()!r}")
            for compat in compats:
                if "hwmon" in compat.lower() or "fan" in compat.lower():
                    erros.append(f"{nome}: compatible hwmon/fan: {compat}")
    return erros


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    root = Path(ap.parse_args().root)
    configs = root / "arch/arm64/configs"
    dtsdir = root / "arch/arm64/boot/dts/mediatek"

    def ler(path):
        try:
            texto = path.read_text()
        except OSError:
            return ""
        return texto if texto.strip() else ""

    fragmentos = {p.name: ler(p)
                  for p in sorted(configs.glob("rodin-73-*.config"))
                  if p.name != "rodin-73-hwmon-ext.config"}
    dts = {p.name: ler(p) for p in sorted(dtsdir.glob("mt6899*.dts*"))}
    erros = check_texts(
        ler(configs / "rodin_defconfig"), ler(configs / "seed-off.config"),
        ler(configs / "rodin-73-hwmon-ext.config"), fragmentos,
        ler(root / "scripts/ci/mini-build.sh"),
        ler(root / "scripts/build-rodin-dtb.sh"), dts)
    if erros:
        for e in erros:
            print(f"FAIL hwmon-estrangeiro: {e}", file=sys.stderr)
        return 1
    print(f"hwmon-estrangeiro OK: {len(PINS)} pins off x3 espelhos, "
          "censo fechado, wiring 1x+1x, DTS sem hwmon/fan")
    return 0


if __name__ == "__main__":
    sys.exit(main())
