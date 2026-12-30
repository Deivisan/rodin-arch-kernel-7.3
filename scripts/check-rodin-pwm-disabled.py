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
# portado e medido na maquina de build local e OK explicito do Deivison.
#
# Endurecimento noite-0932 lane02 (bypasses provados rc=0 antes):
# provedor mediatek,mt6899-pwm/pwm-controller/#pwm-cells sem status
# (=enabled por default OF) passava; corpo do irtx_pwm aceitava
# clocks/pwm-supply/pinctrl extras, status duplicado com "okay"
# por ultimo e ausencia de pwm-data-invert (binding exige os 4);
# e so o rodin_defconfig era lido -- flip em seed-off.config ou
# num fragmento rodin-73-*.config nao era visto por este gate.
# Agora: corpo do irtx exato (4 props, 1x cada), provedor proibido,
# seed-off espelho integral e fragmentos sem PWM/backlight ligado.
#
# Endurecimento B9 (bypasses provados rc=0 @fd71307): a contagem
# 1+1 era por LABEL (irtx_pwm), entao um 2o no irtx-pwm com outro
# label + compatible "mediatek,irtx-pwm" + status okay, um merge
# na raiz (/ { irtx-pwm { status = "okay"; }; };), uma referencia
# por caminho &{/irtx-pwm} { status = "okay"; } e ate
# /delete-property/ &{/irtx-pwm} status (sem status = enabled por
# default OF) ligavam o provedor PWM sem este gate ver. Agora o
# no irtx-pwm e o compatible irtx-pwm contam exatamente 1x no
# total (qualquer label/posicao na lista) e referencia por
# caminho ao irtx-pwm e proibida.
#
# Endurecimento lane2350 (bypass provado rc=0 @2abcc0a): em
# fragmento, "CONFIG_PWM_MEDIATEK=y # comentario" (ou =ym/=y<tab>)
# passava -- val="y # ..." nao esta em ("y","m"), entao a
# allowlist nao via, mas o Kconfig le o 1o char do valor de
# bool/tristate e liga o provedor. Agora valor que comeca com
# y/m e nao e exatamente y/m reprova (fail-closed) em espelho
# e fragmento.
#
# Endurecimento lote0310 (bypasses provados rc=0 @937680da): o DTS
# passa pelo cpp antes do dtc, mas este gate lia o texto cru --
# macro de string com o compatible do provedor mediatek mt6899-pwm
# usado via compatible = MACRO (no pwm_disp@..., sem status =
# enabled por default OF), splice de linha do cpp (backslash +
# newline no meio de compatible/pwms) e overlay .dtso com
# target-path ao no irtx-pwm + __overlay__ status okay ligavam
# provedor/consumidor/irtx sem o gate ver. E CONFIG_FB_BACKLIGHT=y
# em fragmento escapava (BACKLIGHT no meio do simbolo, nao no
# prefixo CONFIG_BACKLIGHT_). Agora: splice do cpp normalizado
# antes de qualquer regex, #define com string ou token
# pwms/compatible/status/backlight/pwm proibido (defines numericos
# de IRQ seguem ok), target-path ao irtx-pwm proibido e qualquer
# simbolo *BACKLIGHT* ligado fora da allowlist reprova.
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
SEED = "arch/arm64/configs/seed-off.config"
CONFIGS_DIR = "arch/arm64/configs"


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


def check_defconfig(text, errs, label="defconfig", full=True):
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
            errs.append(f"{label}: {sym} duplicado (last-wins)")
        seen[sym] = val
        if val[:1] in ("y", "m") and val not in ("y", "m") and (
                "PWM" in sym or "BACKLIGHT" in sym):
            errs.append(f"{label}: {sym}={val!r} valor malformado "
                        f"(Kconfig le o 1o char; fail-closed)")
        if val in ("y", "m") and sym not in ALLOW_ON and (
                "PWM" in sym or "BACKLIGHT" in sym):
            errs.append(f"{label}: {sym}={val} fora da allowlist PWM")
    if not full:
        return
    for sym in OFF:
        if seen.get(sym) != "n":
            errs.append(f"{label}: {sym} deveria ser 'is not set', "
                        f"achei {seen.get(sym)!r}")
    for sym in CORE_Y:
        if seen.get(sym) != "y":
            errs.append(f"{label}: core {sym} deveria ser =y, "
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
    # TODOS os .dts/.dtsi/.dtso sob DTS_DIR (recursivo), nao so
    # mt6899*: um .dtsi novo com outro nome incluido pelo board
    # (ex.: rodin-extra.dtsi com pwm-backlight okay) compilava no
    # DTB sem este gate ver (bypass provado rc=0 @1454bcc).
    files = sorted(d.rglob("*.dts")) + sorted(d.rglob("*.dtsi")) \
        + sorted(d.rglob("*.dtso"))
    if not files:
        errs.append(f"dts: nenhum .dts/.dtsi/.dtso em {DTS_DIR}")
        return
    defs = board = irtx_nodes = irtx_compats = 0
    for f in files:
        raw = f.read_text(errors="strict")
        if not raw.strip():
            errs.append(f"dts: {f.name} vazio")
            continue
        # cpp fase 2: splice backslash-newline some ANTES de
        # tokenizar/comentar; sem normalizar, compatible/pwms
        # partidos por splice viram token pro dtc e somem
        # das regex daqui (lote0310).
        raw = raw.replace("\\\r\n", "").replace("\\\n", "") \
            .replace("\\\r", "")
        text = strip_comments(raw)
        if text is None:
            errs.append(f"dts: {f.name} comentario nao fechado")
            continue
        # Macro cpp esconde compatible/status/pwms do texto cru:
        # #define com string (qualquer uma -- pode ser o
        # compatible do provedor) ou token perigoso reprova;
        # defines numericos (GIC_SPI etc.) seguem permitidos.
        for dm in re.finditer(r"(?m)^\s*#\s*define\b(.*)$", text):
            if '"' in dm.group(1) or re.search(
                    r"\b(pwms|compatible|status|backlight|pwm)\b",
                    dm.group(1), re.I):
                errs.append(f"dts: {f.name} #define com string/"
                            f"token PWM: {dm.group(1).strip()}")
        if re.search(r'target-path\s*=\s*"[^"]*\birtx-pwm\b', text):
            errs.append(f"dts: {f.name} target-path ao irtx-pwm "
                        f"(overlay flipa status sem &irtx_pwm)")
        if re.search(r"\bpwms\s*=", text):
            errs.append(f"dts: {f.name} tem 'pwms =' (consumidor PWM)")
        # compatible e lista: TODAS as strings, nao so a 1a --
        # fallback "vendor,foo", "mediatek,mt6899-pwm" (sem
        # #pwm-cells) bindava no provedor sem ser visto (lane03).
        # No irtx-pwm por NOME, nao so pelo label irtx_pwm: 2o no
        # com outro label ou merge na raiz reabre/liga o provedor.
        irtx_nodes += len(re.findall(
            r"(?<![\w-])irtx-pwm(@[\w]+)?\s*\{", text))
        if re.search(r"&\{[^}]*\birtx-pwm\b[^}]*\}", text):
            errs.append(f"dts: {f.name} referencia por caminho "
                        f"&{{...irtx-pwm...}} (flip/delete de status "
                        f"sem passar pelo &irtx_pwm)")
        for comp in re.finditer(r"compatible\s*=\s*([^;]+);", text):
            for s in re.findall(r'"([^"]*)"', comp.group(1)):
                if "irtx-pwm" in s:
                    irtx_compats += 1
                if re.search(r"pwm-backlight|pwm-leds|backlight", s):
                    errs.append(f"dts: {f.name} compatible "
                                f"backlight/pwm-leds: {s}")
                if re.search(r"mediatek,mt[0-9]+-pwm|mediatek,pwm$"
                             r"|pwm-controller", s):
                    errs.append(f"dts: {f.name} compatible provedor "
                                f"PWM: {s}")
        if re.search(r"(?<![\w-])(pwm|pwm[0-9]+|pwm-controller|"
                     r"backlight)(@[\w]+)?\s*\{", text):
            errs.append(f"dts: {f.name} no pwm/backlight descrito")
        if re.search(r"#pwm-cells\b", text):
            errs.append(f"dts: {f.name} #pwm-cells (provedor PWM)")
        if re.search(r"/delete-(property|node)/\s*&?irtx_pwm", text):
            errs.append(f"dts: {f.name} /delete-* em irtx_pwm")
        for body in bodies(text, r"\birtx_pwm\s*:\s*irtx-pwm\s*"):
            defs += 1
            stmts = [] if body is None else [
                " ".join(x.split()) for x in body.split(";") if x.strip()]
            if stmts != ['compatible = "mediatek,irtx-pwm"',
                         "pwm-ch = <0>", "pwm-data-invert = <0>",
                         'status = "disabled"']:
                errs.append(f"dts: {f.name} irtx_pwm nao e o corpo "
                            f"exato vendor+disabled: {stmts}")
        for body in bodies(text, r"&irtx_pwm\s*"):
            board += 1
            if body is None or body.strip() != 'status = "disabled";':
                errs.append(f"dts: {f.name} &irtx_pwm nao e so disabled")
    if defs != 1:
        errs.append(f"dts: irtx_pwm definido {defs}x (esperado 1)")
    if board != 1:
        errs.append(f"dts: &irtx_pwm no board {board}x (esperado 1)")
    if irtx_nodes != 1:
        errs.append(f"dts: no irtx-pwm {irtx_nodes}x (esperado 1; "
                    f"2o no/merge na raiz liga o provedor)")
    if irtx_compats != 1:
        errs.append(f"dts: compatible irtx-pwm {irtx_compats}x "
                    f"(esperado 1)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(
        Path(__file__).resolve().parent.parent))
    root = Path(ap.parse_args().root)
    errs = []
    for rel, label in ((DEFCONFIG, "defconfig"), (SEED, "seed-off")):
        dc = root / rel
        if not dc.is_file() or not dc.read_text(
                errors="strict").strip():
            errs.append(f"{label} ausente/vazio: {rel}")
        else:
            check_defconfig(dc.read_text(errors="strict"), errs, label)
    frags = sorted((root / CONFIGS_DIR).glob("rodin-73-*.config"))
    if not frags:
        errs.append(f"fragmentos: nenhum rodin-73-*.config em "
                    f"{CONFIGS_DIR}")
    for frag in frags:
        check_defconfig(frag.read_text(errors="strict"), errs,
                        frag.name, full=False)
    check_dts(root, errs)
    if errs:
        for e in errs:
            print(f"FAIL pwm-disabled: {e}", file=sys.stderr)
        return 1
    print("pwm-disabled OK: 13 provedores/consumidores off nos 2 "
          "espelhos+fragmentos, core=y, zero provedor/pwms/"
          "backlight no DTS, irtx_pwm corpo exato disabled 1+1")
    return 0


if __name__ == "__main__":
    sys.exit(main())
