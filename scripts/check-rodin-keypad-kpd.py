#!/usr/bin/env python3
"""Gate fail-closed keypad/kpd rodin 7.3 (NAO-FLASHABLE, HW=0).

O fragmento input-haptics pinava so KEYBOARD_MTK_PMIC=off; o
driver de matriz MTK (mtk-kpd, CONFIG_KEYBOARD_MTK, compatibles
mediatek,*-keypad) e o generico CONFIG_KEYBOARD_MATRIX
(gpio-matrix-keypad) ficavam sem pin nem guarda: um no keypad/
matrix ou um filho gpio-keys com gpios/linux,code/wakeup-source
(volume/power inventados) entraria sem nenhum checker nomear.
Este gate exige os pins OFF no fragmento existente (sem novo
fragmento/inventario) e proibe, fora de comentarios, qualquer
compatible keypad/kpd/matrix, filho de tecla e wakeup-source
no mt6899-input-haptics.dtsi, mantendo gpio-keys disabled.
Nao autoriza bind/evdev/wakeup/flash/reboot/UFS; SW_LID/hall
segue no gate proprio (check-rodin-hall-sensor.py).
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FRAG = ROOT / "arch/arm64/configs/rodin-73-input-haptics.config"
DTSI = ROOT / "arch/arm64/boot/dts/mediatek/mt6899-input-haptics.dtsi"
PINS_OFF = ("KEYBOARD_MTK", "KEYBOARD_MATRIX", "KEYBOARD_MTK_PMIC")
PINS_ON = {"KEYBOARD_GPIO": "y", "KEYBOARD_GPIO_POLLED": "m"}
FORBIDDEN_DT = (
    r"mediatek,[a-z0-9_-]*keypad", r"mediatek,kpd\b",
    r"gpio-matrix-keypad", r"matrix-keypad",
    r"\bgpios\s*=", r"linux,code\s*=", r"linux,input-type\s*=",
    r"\bwakeup-source\b", r"debounce-interval\s*=",
    r'row-gpios\s*=', r'col-gpios\s*=',
)


def check(frag_text, dtsi_text):
    erros = []
    for sym in PINS_OFF:
        if not re.search(rf"^# CONFIG_{sym} is not set$", frag_text, re.M):
            erros.append(f"pin OFF ausente: CONFIG_{sym}")
        if re.search(rf"^CONFIG_{sym}=[ym]$", frag_text, re.M):
            erros.append(f"CONFIG_{sym} armado")
    for sym, val in PINS_ON.items():
        if len(re.findall(rf"^CONFIG_{sym}=", frag_text, re.M)) != 1 or \
                not re.search(rf"^CONFIG_{sym}={val}$", frag_text, re.M):
            erros.append(f"CONFIG_{sym} != {val} unico")
    dt = re.sub(r"/\*.*?\*/", "", dtsi_text, flags=re.S)
    dt = re.sub(r"//[^\n]*", "", dt)
    if 'compatible = "gpio-keys";' not in dt:
        erros.append("no gpio-keys ausente")
    # status e por no, nao contagem global: omitir o status do
    # gpio-keys (habilitado por padrao OF) ou usar "ok" passava
    # se um no dummy disabled mantivesse a contagem >= 2.
    for node in ("gpio-keys", "vibrator"):
        m = re.search(rf"\b{node}\s*\{{(.*?)\}};", dt, re.S)
        if not m or not re.search(r'status\s*=\s*"disabled"\s*;',
                                  m.group(1)):
            erros.append(f"no {node} sem status disabled proprio")
    if any(s != "disabled"
           for s in re.findall(r'status\s*=\s*"([^"]*)"', dt)):
        erros.append("status nao-disabled no dtsi")
    for pat in FORBIDDEN_DT:
        if re.search(pat, dt):
            erros.append(f"DT proibido: {pat}")
    return erros


def main(argv):
    frag = Path(argv[1]) if len(argv) > 1 else FRAG
    dtsi = Path(argv[2]) if len(argv) > 2 else DTSI
    try:
        erros = check(frag.read_text(), dtsi.read_text())
    except OSError as exc:  # fail-closed
        print(f"FAIL keypad-kpd: leitura: {exc}")
        return 1
    if erros:
        print("FAIL keypad-kpd: " + "; ".join(erros))
        return 1
    print("PASS keypad-kpd: MTK/MATRIX off, sem no keypad/filho/wakeup, HW=0")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
