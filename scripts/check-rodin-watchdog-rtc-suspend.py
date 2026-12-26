#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Fail-closed: watchdog/RTC/suspend do rodin (MT6899), Linux 7.3.

NAO-FLASHABLE, HW=0. Valida fonte real (DTS + defconfig + fragmento),
nunca manifesto. Enquanto nao houver provider portado+medido e OK
explicito do Deivison para HW, tudo abaixo e FAIL duro, sem flag de
bypass: watchdog armado/pet/timeout/nowayout, RTC com probe/alarme/
wakealarm, wakeup-source, suspend/hibernacao/autosleep ligados.

Uso: check-rodin-watchdog-rtc-suspend.py [--root DIR]
Exit 0=PASS, 1=FAIL, 2=uso/IO. Nao toca HW, nao arma nada.
"""
import argparse
import pathlib
import re
import sys

DTSI = "arch/arm64/boot/dts/mediatek/mt6899.dtsi"
BOARD = "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts"
DEFCONFIG = "arch/arm64/configs/rodin_defconfig"
FRAGMENT = "arch/arm64/configs/rodin-73-power-failclosed.config"

# Nos que tem de estar explicitamente disabled nos DOIS arquivos
# (descricao no .dtsi e override na board): flip num so nao basta.
LABELS = ("watchdog", "spmi", "mt6685_mfd", "mt6685_rtc",
          "fg_init", "fg_soc", "ext_32k")
# Propriedades que armam/atiravam HW: proibidas nos nos acima.
ARMING_PROPS = ("timeout-sec", "pretimeout-sec", "nowayout",
                "wakeup-source", "wakealarm", "regulator-always-on")
# Simbolos explicitamente "is not set" no defconfig E no fragmento
# (fragmento mergeado por ultimo e a rede de seguranca: se a base
# regredir, ele re-desliga; ausencia nele = FAIL).
HARD_OFF = (
    "WATCHDOG", "MEDIATEK_WATCHDOG", "WATCHDOG_NOWAYOUT",
    "WATCHDOG_HANDLE_BOOT_ENABLED", "RTC_CLASS", "RTC_DRV_MT6685",
    "RTC_DRV_MT6397", "RTC_HCTOSYS", "RTC_SYSTOHC", "SUSPEND",
    "PM_SLEEP", "HIBERNATION", "PM_USERSPACE_AUTOSLEEP",
    "PM_WAKELOCKS", "SPMI", "SPMI_MTK_PMIF", "SYSCON_REBOOT_MODE",
)
# Unico *_WATCHDOG tolerado ligado: workqueue (software, nao arma HW).
WATCHDOG_OK = frozenset({"WQ_WATCHDOG"})


def scan_comments(text, name, errors):
    """Devolve texto sem comentarios; FAIL em /* dentro de comentario
    (comentario nao fechado engole o bloco seguinte em silencio --
    foi assim que o cabecalho SPMI/MT6368 sumiu dentro do MT6685)."""
    out, i, line, state = [], 0, 1, None  # state: None|'line'|'block'|'str'
    while i < len(text):
        c, nxt = text[i], text[i + 1:i + 2]
        if c == "\n":
            line += 1
            if state == "line":
                state = None
            out.append(c); i += 1; continue
        if state == "line":
            i += 1; continue
        if state == "block":
            if c == "/" and nxt == "*":
                errors.append(f"{name}:{line}: '/*' dentro de comentario "
                              "(comentario anterior nao fechado)")
                i += 2; continue
            if c == "*" and nxt == "/":
                state = None; i += 2; continue
            i += 1; continue
        if state == "str":
            out.append(c)
            if c == "\\" and nxt:
                out.append(nxt); i += 2; continue
            if c == '"':
                state = None
            i += 1; continue
        if c == "/" and nxt == "*":
            state = "block"; i += 2; continue
        if c == "/" and nxt == "/":
            state = "line"; i += 2; continue
        if c == '"':
            state = "str"
        out.append(c); i += 1
    if state == "block":
        errors.append(f"{name}: comentario /* sem fechar ate EOF")
    return "".join(out)


def node_body(text, pattern):
    """Corpo (chaves balanceadas) do 1o no que casa pattern, ou None."""
    m = re.search(pattern, text)
    if not m:
        return None
    start = text.index("{", m.start())
    depth, i, in_str = 0, start, False
    while i < len(text):
        c = text[i]
        if in_str:
            if c == "\\":
                i += 1
            elif c == '"':
                in_str = False
        elif c == '"':
            in_str = True
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return text[start + 1:i]
        i += 1
    return None


def check_dts(root, errors):
    texts = {}
    for rel in (DTSI, BOARD):
        p = root / rel
        if not p.is_file():
            errors.append(f"{rel}: ausente")
            continue
        texts[rel] = scan_comments(p.read_text(), rel, errors)
    if len(texts) < 2:
        return
    dtsi, board = texts[DTSI], texts[BOARD]

    for label in LABELS:
        body = node_body(dtsi, rf"\b{label}\s*:\s*[\w@-]+\s*\{{")
        if body is None:
            errors.append(f"{DTSI}: no '{label}' ausente")
            continue
        # status do proprio no: 1a ocorrencia antes de qualquer filho.
        head = body.split("{", 1)[0]
        if not re.search(r'status\s*=\s*"disabled"\s*;', head):
            errors.append(f"{DTSI}: '{label}' sem status=\"disabled\" "
                          "explicito (implicito=enabled no vendor)")
        over = node_body(board, rf"&{label}\s*\{{")
        if over is None or not re.search(
                r'status\s*=\s*"disabled"\s*;', over):
            errors.append(f"{BOARD}: override &{label} disabled ausente")
        elif re.search(r'status\s*=\s*"okay"', over):
            errors.append(f"{BOARD}: &{label} status=\"okay\" proibido")
        for prop in ARMING_PROPS:
            if re.search(rf"(?<![\w-]){re.escape(prop)}(?![\w-])", body):
                errors.append(f"{DTSI}: '{label}' com '{prop}' "
                              "(arma HW sem provider/prova)")

    wdt = node_body(dtsi, r"\bwatchdog\s*:\s*watchdog@1c00b000\s*\{") or ""
    for needle, what in (
            ('"mediatek,mt6899-wdt"', "compatible mt6899-wdt"),
            ('"mediatek,mt6589-wdt"', "fallback mt6589-wdt"),
            ("0x1c00b000", "reg 0x1c00b000"), ("0x100", "reg size 0x100")):
        if needle not in wdt:
            errors.append(f"{DTSI}: watchdog sem {what}")
    if "reboot-mode" in wdt:
        errors.append(f"{DTSI}: watchdog com filho reboot-mode "
                      "(valores BOOT_* nao portados)")
    rtc = node_body(dtsi, r"\bmt6685_rtc\s*:\s*mt6685_rtc\s*\{") or ""
    for needle, what in (('"mediatek,mt6685-rtc"', "compatible RTC"),
                         ("0x580", "base 0x580"), ("<0x9 0>", "IRQ 9")):
        if needle not in rtc:
            errors.append(f"{DTSI}: mt6685_rtc sem {what}")

    # Nenhum wakeup-source real em nenhum dos dois arquivos: sem
    # suspend provado, fonte de wake e promessa que ninguem cumpre.
    for rel, text in texts.items():
        if re.search(r"(?<![\w-])wakeup-source(?![\w-])", text):
            errors.append(f"{rel}: wakeup-source presente (suspend "
                          "nao provado, HW=0)")


def check_config(root, rel, errors):
    p = root / rel
    if not p.is_file():
        errors.append(f"{rel}: ausente")
        return
    seen = {}
    for ln, raw in enumerate(p.read_text().splitlines(), 1):
        line = raw.strip()
        m = re.match(r"CONFIG_([A-Z0-9_]+)=([ym])\b", line)
        if m:
            sym, val = m.groups()
            if sym in seen:
                errors.append(f"{rel}:{ln}: CONFIG_{sym} duplicado")
            seen[sym] = val
            if sym.endswith("_WATCHDOG") and sym not in WATCHDOG_OK:
                errors.append(f"{rel}:{ln}: CONFIG_{sym}={val} "
                              "(watchdog HW ligado, HW=0)")
            if sym.startswith("RTC_DRV_") or sym == "RTC_CLASS":
                errors.append(f"{rel}:{ln}: CONFIG_{sym}={val} "
                              "(RTC ligado sem provider SPMI/MFD)")
            continue
        m = re.match(r"# CONFIG_([A-Z0-9_]+) is not set", line)
        if m:
            if m.group(1) in seen:
                errors.append(f"{rel}:{ln}: CONFIG_{m.group(1)} "
                              "duplicado/conflitante")
            seen[m.group(1)] = "n"
    for sym in HARD_OFF:
        if seen.get(sym) != "n":
            errors.append(f"{rel}: CONFIG_{sym} nao esta explicitamente "
                          f"off (visto: {seen.get(sym, 'ausente')})")


def check(root):
    errors = []
    check_dts(root, errors)
    check_config(root, DEFCONFIG, errors)
    check_config(root, FRAGMENT, errors)
    return errors


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(
        pathlib.Path(__file__).resolve().parents[1]))
    args = ap.parse_args(argv)
    root = pathlib.Path(args.root)
    if not root.is_dir():
        print(f"ERRO: root inexistente: {root}", file=sys.stderr)
        return 2
    errors = check(root)
    if errors:
        print("FAIL watchdog/rtc/suspend (NAO-FLASHABLE, HW=0):")
        for e in errors:
            print(f"  - {e}")
        return 1
    print("PASS watchdog/rtc/suspend disabled fail-closed "
          "(NAO-FLASHABLE, HW=0, nada armado)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
