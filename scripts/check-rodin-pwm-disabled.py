#!/usr/bin/env python3
# Fail-closed: PWM/backlight do rodin (MT6899) ficam desligados.
# NAO-FLASHABLE, HW=0.
#
# Furo (lane1804, main 0a52ed093fb8): o DTS nao descreve NENHUM
# controlador PWM nem backlight (zero "pwms =", zero compatible de
# backlight em arch/arm64/boot/dts/mediatek/mt6899*), o unico no
# pwm e irtx-pwm (IR, disabled, sem pwms/clocks/supply), mas o
# rodin_defconfig armava 12 drivers provedores/consumidores:
# PWM_MEDIATEK/PWM_MTK_DISP (provedor sem no, sem clocks/pinctrl
# provados), BACKLIGHT_PWM/GPIO, LEDS_PWM=y/LEDS_PWM_MULTICOLOR,
# INPUT_PWM_BEEPER/VIBRA e ate drivers de outro hardware
# (BACKLIGHT_QCOM_WLED=Qualcomm PMIC, BACKLIGHT_LP855X=TI I2C,
# PWM_CROS_EC, PWM_XILINX) -- e nenhum checker/mini-build gateava
# PWM, entao um flip futuro de status ou de simbolo passava verde.
#
# Regra: so o core fica (CONFIG_PWM=y, BACKLIGHT_CLASS_DEVICE=y,
# COMMON_CLK_PWM off pinado (F7: pwm-clock sem no no DTS).
# Todo provedor/consumidor
# PWM/backlight fica "# ... is not set" explicito, exatamente uma
# vez (duplicado = last-wins escondendo valor, FAIL), e qualquer
# outro CONFIG_*PWM*/CONFIG_BACKLIGHT_* =y/=m fora da allowlist
# reprova (simbolo novo nao entra calado). No DTS: proibido
# "pwms =", compatible pwm-backlight/pwm-leds/backlight e no
# pwm@/backlight; irtx_pwm exatamente 1 definicao disabled
# (sensors, pwm-ch=<0>) + exatamente 1 bloco &irtx_pwm disabled
# no board, sem /delete-property/ nem /delete-node/ nele.
# Ligar qualquer coisa exige no descrito+disabled antes, driver
# portado e medido no deivihome e OK explicito do Deivison.
#
# Uso: check-rodin-pwm-disabled.py [--root <repo-root>]
# Arquivo ausente/vazio e FAIL, nunca skip.
import argparse
import re
import sys
from pathlib import Path

OFF = (
    "CONFIG_PWM_MEDIATEK", "CONFIG_PWM_MTK_DISP", "CONFIG_PWM_CROS_EC",
    "CONFIG_PWM_XILINX", "CONFIG_BACKLIGHT_PWM", "CONFIG_BACKLIGHT_GPIO",
    "CONFIG_BACKLIGHT_QCOM_WLED", "CONFIG_BACKLIGHT_LP855X",
    "CONFIG_LEDS_PWM", "CONFIG_LEDS_PWM_MULTICOLOR",
    "CONFIG_INPUT_PWM_BEEPER", "CONFIG_INPUT_PWM_VIBRA",
    "CONFIG_COMMON_CLK_PWM",
)
CORE_Y = ("CONFIG_PWM", "CONFIG_BACKLIGHT_CLASS_DEVICE")
ALLOW_ON = frozenset(CORE_Y)
DTS_DIR = "arch/arm64/boot/dts/mediatek"
DEFCONFIG = "arch/arm64/configs/rodin_defconfig"


def strip_comments(text):
    # String-aware o bastante: nao trata /* dentro de string como
    # abertura de comentario (esconderia um status depois dela).
    out, i, n = [], 0, len(text)
    while i < n:
        if text[i] == '"':
            j = i + 1
            while j < n and text[j] != '"':
                j += 2 if text[j] == "\\" else 1
            out.append(text[i:j + 1])
            i = j + 1
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            if j < 0:
                return None  # comentario nao fechado: FAIL
            out.append(" ")
            i = j + 2
        elif text.startswith("//", i):
            j = text.find("\n", i)
            i = n if j < 0 else j
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def check_defconfig(text, errs):
    seen = {}
    for line in text.splitlines():
        m = re.match(r"^(CONFIG_[A-Z0-9_]+)=(.*)$", line)
        m_off = re.match(r"^# (CONFIG_[A-Z0-9_]+) is not set$", line)
        if m:
            sym, val = m.group(1), m.group(2)
        elif m_off:
            sym, val = m_off.group(1), "n"
        else:
            continue
        if sym in seen:
            errs.append(f"defconfig: {sym} duplicado (last-wins)")
        seen[sym] = val
        if val in ("y", "m") and sym not in ALLOW_ON and (
                "PWM" in sym or sym.startswith("CONFIG_BACKLIGHT_")):
            errs.append(f"defconfig: {sym}={val} fora da allowlist PWM")
    for sym in OFF:
        if seen.get(sym) != "n":
            errs.append(f"defconfig: {sym} deveria ser 'is not set', "
                        f"achei {seen.get(sym)!r}")
    for sym in CORE_Y:
        if seen.get(sym) != "y":
            errs.append(f"defconfig: core {sym} deveria ser =y, "
                        f"achei {seen.get(sym)!r}")


def bodies(text, pattern):
    """Corpos { ... } balanceados apos cada match do pattern."""
    res = []
    for m in re.finditer(pattern, text):
        i = text.find("{", m.end())
        if i < 0:
            res.append(None)
            continue
        depth, j = 0, i
        while j < len(text):
            if text[j] == "{":
                depth += 1
            elif text[j] == "}":
                depth -= 1
                if depth == 0:
                    break
            j += 1
        res.append(text[i + 1:j] if depth == 0 else None)
    return res


def check_dts(root, errs):
    d = root / DTS_DIR
    files = sorted(d.glob("mt6899*.dts")) + sorted(d.glob("mt6899*.dtsi"))
    if not files:
        errs.append(f"dts: nenhum mt6899*.dts(i) em {DTS_DIR}")
        return
    defs = board = 0
    for f in files:
        raw = f.read_text(errors="strict")
        if not raw.strip():
            errs.append(f"dts: {f.name} vazio")
            continue
        text = strip_comments(raw)
        if text is None:
            errs.append(f"dts: {f.name} comentario nao fechado")
            continue
        if re.search(r"\bpwms\s*=", text):
            errs.append(f"dts: {f.name} tem 'pwms =' (consumidor PWM)")
        if re.search(r'compatible\s*=\s*"[^"]*(pwm-backlight|pwm-leds'
                     r'|backlight)', text):
            errs.append(f"dts: {f.name} compatible backlight/pwm-leds")
        if re.search(r"(?<![\w-])(pwm|backlight)(@[\w]+)?\s*\{", text):
            errs.append(f"dts: {f.name} no pwm/backlight descrito")
        if re.search(r"/delete-(property|node)/\s*&?irtx_pwm", text):
            errs.append(f"dts: {f.name} /delete-* em irtx_pwm")
        for body in bodies(text, r"\birtx_pwm\s*:\s*irtx-pwm\s*"):
            defs += 1
            if body is None or not re.search(
                    r'status\s*=\s*"disabled"\s*;', body):
                errs.append(f"dts: {f.name} irtx_pwm nao-disabled")
            elif 'compatible = "mediatek,irtx-pwm";' not in body \
                    or "pwm-ch = <0>;" not in body:
                errs.append(f"dts: {f.name} irtx_pwm diverge do vendor")
        for body in bodies(text, r"&irtx_pwm\s*"):
            board += 1
            if body is None or body.strip() != 'status = "disabled";':
                errs.append(f"dts: {f.name} &irtx_pwm nao e so disabled")
    if defs != 1:
        errs.append(f"dts: irtx_pwm definido {defs}x (esperado 1)")
    if board != 1:
        errs.append(f"dts: &irtx_pwm no board {board}x (esperado 1)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(
        Path(__file__).resolve().parent.parent))
    root = Path(ap.parse_args().root)
    errs = []
    dc = root / DEFCONFIG
    if not dc.is_file() or not dc.read_text(errors="strict").strip():
        errs.append(f"defconfig ausente/vazio: {DEFCONFIG}")
    else:
        check_defconfig(dc.read_text(errors="strict"), errs)
    check_dts(root, errs)
    if errs:
        for e in errs:
            print(f"FAIL pwm-disabled: {e}", file=sys.stderr)
        return 1
    print("pwm-disabled OK: 12 provedores/consumidores off, core=y, "
          "zero pwms/backlight no DTS, irtx_pwm disabled 1+1")
    return 0


if __name__ == "__main__":
    sys.exit(main())
