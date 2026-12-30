#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Fail-closed: media rc/cec (IR/LIRC/CEC) OFF no rodin 7.3.

NAO-FLASHABLE, HW=0. Nao duplica camera (MEDIA_*/VIDEO_* sao de
check-rodin-camera-disabled.py) nem vcodec.

Furo que isto fecha (main 0a52ed093fb8): o seed arm64 generico
deixou RC_CORE/LIRC/BPF_LIRC_MODE2/RC_DECODERS/RC_DEVICES=y e
IR_GPIO_CIR=m no rodin_defconfig, e CEC sem nenhuma linha
CONFIG_CEC_* -- o mini-build so valida linha presente no
defconfig, entao um select (bridge HDMI/DRM) ligando CEC_CORE
passava silencioso. Rodin (POCO X7 Pro) nao tem receptor IR nem
HDMI/CEC; o emissor irtx-pwm existe no DTS mt6899 mas
disabled-only (gate check-rodin-ir-blaster-disabled.py) e nao ha
driver media/rc/cec neste repo: nada pode bindar nem expor
/dev/lirc*.

FAIL (exit 2) se: off explicito ausente/duplicado no defconfig ou
no fragmento, qualquer CONFIG_(RC_|LIRC|BPF_LIRC|IR_|CEC_) ligado
ou malformado em defconfig/fragmentos (incl. '=y # comentario',
'=y#x' e '= y' acrescentados mantendo o pin off: a regex antiga
'=[ym]$' deixava passar), ou no/compatible cec/ir no DTS mt6899*.
Arquivo ausente/ilegivel tambem e FAIL (fail-closed).
Uso: check-rodin-media-rc-cec-disabled.py [--root DIR]
"""
import pathlib
import re
import sys

OFF = ["RC_CORE", "BPF_LIRC_MODE2", "LIRC", "RC_MAP", "RC_DECODERS",
       "RC_DEVICES", "IR_GPIO_CIR"]  # CEC_CORE=m implicito select DRM_MEDIATEK
DEFCONFIG = "arch/arm64/configs/rodin_defconfig"
FRAGMENT = "arch/arm64/configs/rodin-73-media-rc-cec.config"
FAMILY = r"(?:RC_|LIRC|BPF_LIRC|IR_|CEC_)[A-Z0-9_]*"
# Qualquer atribuicao da familia que nao seja '=n' exato e ligado/
# malformado (fail-closed): '=y # comentario' nao escapa.
ENABLED = re.compile(rf"^CONFIG_{FAMILY}\s*=.*$")
OFF_LINE = re.compile(rf"^# CONFIG_{FAMILY} is not set$")
FAMILY_LINE = re.compile(rf"^#?\s*CONFIG_{FAMILY}")
DTS_BAD = re.compile(
    r"(compatible\s*=\s*\"[^\"]*(cec|gpio-ir|ir-receiver|infrared)[^\"]*\""
    r"|^\s*(cec|ir|infrared)[@:\s{])", re.M)


def read(root, rel, errs):
    try:
        return (root / rel).read_text(errors="strict")
    except Exception as e:  # ausente/ilegivel = fail-closed
        errs.append(f"{rel}: ilegivel/ausente ({e})")
        return ""


def main():
    root = pathlib.Path(".")
    args = sys.argv[1:]
    if args[:1] == ["--root"] and len(args) == 2:
        root = pathlib.Path(args[1])
    elif len(args) == 1:
        root = pathlib.Path(args[0])
    elif args:
        print("FAIL uso: [--root DIR]", file=sys.stderr)
        return 2
    errs = []
    for rel in (DEFCONFIG, FRAGMENT):
        text = read(root, rel, errs)
        for sym in OFF:
            n = text.count(f"# CONFIG_{sym} is not set\n")
            if n != 1:
                errs.append(f"{rel}: '# CONFIG_{sym} is not set' x{n} != 1")
    cfgdir = root / "arch/arm64/configs"
    configs = sorted(cfgdir.glob("*.config")) + [root / DEFCONFIG]
    if not configs:
        errs.append("arch/arm64/configs: nenhum fragmento")
    for path in configs:
        try:
            lines = path.read_text(errors="strict").splitlines()
        except Exception as e:
            errs.append(f"{path}: ilegivel ({e})")
            continue
        for line in lines:
            s = line.strip()
            if ENABLED.match(s) and not s.endswith("=n"):
                errs.append(f"{path.relative_to(root)}: ligado: {s}")
            elif FAMILY_LINE.match(s) and not OFF_LINE.match(s):
                errs.append(f"{path.relative_to(root)}: linha de "
                            f"familia malformada: {s}")
    dtsdir = root / "arch/arm64/boot/dts/mediatek"
    dts = sorted(dtsdir.glob("mt6899*.dts")) + sorted(dtsdir.glob("mt6899*.dtsi"))
    if not dts:
        errs.append("dts/mediatek: nenhum mt6899*.dts(i)")
    for path in dts:
        try:
            text = path.read_text(errors="strict")
        except Exception as e:
            errs.append(f"{path}: ilegivel ({e})")
            continue
        m = DTS_BAD.search(text)
        if m:
            errs.append(f"{path.relative_to(root)}: no/compatible cec/ir: {m.group(0)!r}")
    if errs:
        for e in errs:
            print(f"FAIL media-rc-cec: {e}", file=sys.stderr)
        return 2
    print(f"media-rc-cec OFF OK: {len(OFF)} simbolos, {len(configs)} configs, {len(dts)} dts")
    return 0


if __name__ == "__main__":
    sys.exit(main())
