#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Fail-closed: IR blaster (emissor infravermelho) do rodin 7.3.

NAO-FLASHABLE, HW=0/190. Nao duplica check-rodin-pwm-disabled.py
(corpo exato do irtx_pwm + provedores PWM) nem
check-rodin-media-rc-cec-disabled.py (pins RC/LIRC/CEC): este gate
cruza o que nenhum dos dois ve.

Furo que isto fecha (main 0bf4d09): o binding
mediatek,irtx-pwm.yaml declarava pwm-ch/pwm-data-invert como
uint32 livre -- dt-schema aceitava pwm-ch=<99>/pwm-data-invert=<42>
e ate pwm-ch=<1> (valor do SoC mt6899, nao o 0 da placa rodin),
embora o DTS desta arvore so use pwm-ch=<0>/invert=<0>. E tres comentarios (fragmento
rodin-73-media-rc-cec.config, docstring do checker media-rc e
rodin_defconfig) afirmavam "sem IR (receptor/emissor)" / "sem no
cec/ir no DTS", falso desde que o irtx_pwm disabled-only entrou
em mt6899-sensors.dtsi: a proxima lane acreditaria que nao ha
emissor descrito e poderia remover o no ou ligar RC/LIRC achando
que nada existe. O checker media-rc nem ve o irtx (a regex dele
nao casa "irtx-pwm"), entao a incoerencia passava verde.

Regra: binding com const 0 nos dois campos (fail-closed, lane
02; enum [0,1] da lane 03 rejeitado por ainda aceitar o 1 do SoC), compatible/status
const, required exato e unevaluatedProperties false; DTS com
irtx_pwm 1x disabled (pwm-ch=<0>) + &irtx_pwm 1x disabled no
board e nenhum outro no/compatible IR (receptor/lirc); config
com RC/LIRC/IR_GPIO_CIR/CEC/PWM_MEDIATEK off explicito x1 nos
espelhos e nada ligado em fragmento (valor que comeca com y/m,
ex. "=y # comentario", liga no Kconfig e reprova; PWM_MEDIATEK
ligado em fragmento tambem, sem pin la); corpo do &irtx_pwm do
board exatamente status disabled e status unico no corpo do
sensors (duplicado last-wins nao passa); frase falsa ausente.
Arquivo ausente/ilegivel = FAIL. Uso: [--root DIR]
"""
import pathlib
import re
import sys

BINDING = "Documentation/devicetree/bindings/pwm/mediatek,irtx-pwm.yaml"
DEFCONFIG = "arch/arm64/configs/rodin_defconfig"
SEED = "arch/arm64/configs/seed-off.config"
FRAGMENT = "arch/arm64/configs/rodin-73-media-rc-cec.config"
MEDIA_CHECKER = "scripts/check-rodin-media-rc-cec-disabled.py"
OFF = ("RC_CORE", "BPF_LIRC_MODE2", "LIRC", "RC_MAP", "RC_DECODERS",
       "RC_DEVICES", "IR_GPIO_CIR", "CEC_CORE", "PWM_MEDIATEK")
# Sem ancora no fim: "CONFIG_RC_CORE=y # comentario" (ou =ym)
# passava e o Kconfig le o 1o char do valor e liga (mesma classe
# provada no checker pwm, lane2350). PWM_MEDIATEK entra porque o
# fragmento nao tem pin dele: "=y" la passava sem ser visto.
ENABLED = re.compile(
    r"^CONFIG_(RC_|LIRC|BPF_LIRC|IR_|CEC_|PWM_MEDIATEK)[A-Z0-9_]*=[ym]")
FRASE_FALSA = re.compile(
    r"sem IR \(receptor/emissor\)|sem no cec/ir|sem IR nem HDMI"
    r"|nao tem receptor/emissor IR|sem receptor/emissor")
IR_EXTRA = re.compile(
    r'compatible\s*=\s*"[^"]*(gpio-ir|ir-receiver|infrared|lirc)[^"]*"'
    r"|^\s*(ir-receiver|infrared|lirc)[@:\s{]", re.M)


def read(root, rel, errs):
    try:
        return (root / rel).read_text(errors="strict")
    except Exception as e:
        errs.append(f"{rel}: ilegivel/ausente ({e})")
        return ""


def check_binding(text, errs):
    for campo in ("pwm-ch", "pwm-data-invert"):
        m = re.search(rf"^  {re.escape(campo)}:\n((?:    .*\n)+)", text, re.M)
        bloco = m.group(1) if m else ""
        if not re.search(r"^    const: 0$", bloco, re.M) or \
                "$ref: /schemas/types.yaml#/definitions/uint32" \
                not in bloco or \
                re.search(r"enum:", bloco, re.M):
            errs.append(f"binding: {campo} sem const 0 fail-closed "
                        f"(enum/uint32 livre aceita valor fora do DTS)")
    for trecho in ("const: mediatek,irtx-pwm", "const: disabled"):
        if text.count(trecho) != 1:
            errs.append(f"binding: {trecho!r} x{text.count(trecho)} != 1")
    if len(re.findall(r"^unevaluatedProperties: false$", text, re.M)) != 1:
        errs.append("binding: unevaluatedProperties: false ausente/duplicado")
    m = re.search(r"^required:\n((?:  - .*\n)+)", text, re.M)
    req = re.findall(r"- (\S+)", m.group(1)) if m else []
    if req != ["compatible", "pwm-ch", "pwm-data-invert", "status"]:
        errs.append(f"binding: required {req} != 4 campos exatos")


def check_dts(root, errs):
    dtsdir = root / "arch/arm64/boot/dts/mediatek"
    dts = sorted(dtsdir.glob("mt6899*.dts")) + sorted(dtsdir.glob("mt6899*.dtsi"))
    if not dts:
        errs.append("dts/mediatek: nenhum mt6899*.dts(i)")
        return
    defs = board = 0
    board_bodies = []
    for path in dts:
        text = read(root, str(path.relative_to(root)), errs)
        defs += len(re.findall(r"\birtx_pwm\s*:\s*irtx-pwm\s*\{", text))
        board += len(re.findall(r"&irtx_pwm\s*\{", text))
        board_bodies += re.findall(r"&irtx_pwm\s*\{([^}]*)\}", text)
        if IR_EXTRA.search(text):
            errs.append(f"{path.name}: no/compatible IR alem do irtx_pwm")
    if defs != 1 or board != 1:
        errs.append(f"dts: irtx_pwm def x{defs} + board x{board} != 1+1")
    # Contar o bloco nao basta: &irtx_pwm { status = "okay"; }
    # no board sobrescreve o disabled do sensors e passava.
    if [" ".join(b.split()) for b in board_bodies] != \
            ['status = "disabled";']:
        errs.append("dts: &irtx_pwm do board nao e so "
                    'status = "disabled";')
    sensors = read(root, "arch/arm64/boot/dts/mediatek/mt6899-sensors.dtsi", errs)
    if not re.search(r'irtx_pwm:\s*irtx-pwm\s*\{[^}]*pwm-ch = <0>;[^}]*'
                     r'pwm-data-invert = <0>;[^}]*status = "disabled";',
                     sensors, re.S):
        errs.append("dts: irtx_pwm nao e pwm-ch=<0>/invert=<0>/disabled")
    # Status duplicado no corpo (disabled; okay;) e last-wins no
    # dtc e a regex acima casa o primeiro: exige status unico.
    bodies = re.findall(r"irtx_pwm:\s*irtx-pwm\s*\{([^}]*)\}", sensors)
    if len(bodies) != 1 or bodies[0].count("status =") != 1:
        errs.append("dts: irtx_pwm com status duplicado/ausente "
                    "no corpo do sensors")


def check_config(root, errs):
    for rel in (DEFCONFIG, SEED, FRAGMENT):
        text = read(root, rel, errs)
        for sym in OFF:
            if rel == FRAGMENT and sym == "PWM_MEDIATEK":
                continue  # provedor PWM e do fragmento/checker pwm
            n = text.count(f"# CONFIG_{sym} is not set\n")
            if n != 1:
                errs.append(f"{rel}: '# CONFIG_{sym} is not set' x{n} != 1")
    cfgdir = root / "arch/arm64/configs"
    for path in sorted(cfgdir.glob("*.config")) + [root / DEFCONFIG]:
        for line in read(root, str(path.relative_to(root)), errs).splitlines():
            if ENABLED.match(line.strip()):
                errs.append(f"{path.name}: IR/RC ligado: {line.strip()}")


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
    check_binding(read(root, BINDING, errs), errs)
    check_dts(root, errs)
    check_config(root, errs)
    for rel in (FRAGMENT, MEDIA_CHECKER, DEFCONFIG):
        if FRASE_FALSA.search(" ".join(read(root, rel, errs).split())):
            errs.append(f"{rel}: afirma sem emissor/no IR, mas o "
                        f"irtx_pwm disabled-only existe no DTS")
    if errs:
        for e in errs:
            print(f"FAIL ir-blaster: {e}", file=sys.stderr)
        return 2
    print("ir-blaster OFF OK: binding const 0 x2, irtx_pwm "
          "disabled 1+1, RC/LIRC/CEC/PWM_MEDIATEK off, sem frase falsa")
    return 0


if __name__ == "__main__":
    sys.exit(main())
