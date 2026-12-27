#!/usr/bin/env python3
"""Fail-closed checker: rodin dual touch lane03 (HW=0, sem push).
Exit 1 on any violation. No network, no HW access."""
import pathlib, re, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent
T = ROOT
fails = []
def chk(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond: fails.append(msg)

g = (T/"arch/arm64/boot/dts/mediatek/mt6899-touch-goodix.dtsi").read_text()
f = (T/"arch/arm64/boot/dts/mediatek/mt6899-touch-focaltech.dtsi").read_text()
h = (T/"drivers/input/touchscreen/rodin-touch-dual.h").read_text()
c = (T/"arch/arm64/configs/rodin-73-touch-dual.config").read_text()
both = g + f
chk('status = "okay"' not in both, "nenhum node okay (fail-closed)")
chk(both.count('status = "disabled"') >= 3, "spi1+touch+focal disabled")
code=re.sub(r"/\*.*?\*/","",both,flags=re.S)
chk(code.count("spi@11011800") == 0 and "touch@0" in g, "spi1 definido uma vez em mt6899-i2c-spi.dtsi; aqui so &spi1/touch@0")
chk('"xiaomi,touch-spi"' in g and "15000000" in g, "shared compat + 15MHz")
for tok in ["goodix,firmware-name","focaltech,max-touch-number",
            "121999","271199","GPIO9"]:
    chk(tok in both, f"contrato vendor presente: {tok}")
chk("focaltech,fts" not in re.sub(r"/\*.*?\*/","",both,flags=re.S),
    "sem compatible generico focaltech,fts fora de comentario")
for tok in ["goodix_id_match && g->focaltech_id_match","storm_latched",
            "!g->dt_enabled","-EPROBE_DEFER","RODIN_TOUCH_NONE"]:
    chk(tok in h, f"arbitragem fail-closed: {tok}")
chk("CONFIG_TOUCHSCREEN_GOODIX_BERLIN_SPI=m" in c and
    "CONFIG_TOUCHSCREEN_FOCALTECH_FT3683G=m" in c, "ambos =m")
chk(not re.search(r"CONFIG_TOUCHSCREEN_(GOODIX_BERLIN_SPI|FOCALTECH_FT3683G)=y", c),
    "nenhum built-in =y")
chk("# CONFIG_TOUCHSCREEN_FOCALTECH_TOUCH is not set" in c and
    "# CONFIG_TOUCHSCREEN_GOODIX_BERLIN_I2C is not set" in c, "vendor/I2C off")
chk("NAO-FLASHABLE" in both and "NAO-FLASHABLE" in h, "NAO-FLASHABLE marcado")

# Lane03 noite-0400: nenhum provider armado no touch main.
# Os phandles (pio/mt6368_vtp/pinctrl/clocks) nao existem nesta
# arvore e o GPIO9 storma no 6.6.166 (IRQ sem evdev); declarar
# interrupts/*-gpio(s)/*-supply/pinctrl-*/clocks/wakeup fora de
# comentario nos fragmentos main ou nos overrides &spi1/
# &goodix_touch do rodin.dts arma o caminho de probe/IRQ antes
# de provider+prova+OK do Deivison. check_touch_node.py so barra
# isso no shape de staging, nao no main: esta regra fecha o main.
# goodix,irq-flags e focaltech,iovdd-name sao contrato inerte e
# seguem permitidos; mencao em comentario tambem.
ARMING = {"interrupts", "interrupts-extended", "interrupt-parent",
          "interrupt-names", "clocks", "clock-names", "wakeup-source",
          "linux,wakeup"}
def _strip(t):
    t = re.sub(r"/\*.*?\*/", " ", t, flags=re.S)
    return re.sub(r"//[^\n]*", " ", t)
def arming_props(text):
    bad = []
    for name in re.findall(r"(?m)^\s*([A-Za-z0-9_,-]+)\s*(?:=|;)",
                           _strip(text)):
        base = name.split(",")[-1]
        if (name in ARMING or base.startswith("pinctrl-")
                or base.endswith(("-gpio", "-gpios", "-supply"))):
            bad.append(name)
    return bad
def override_bodies(text, label):
    src, bodies = _strip(text), []
    for m in re.finditer(r"&" + label + r"\s*\{", src):
        depth, i = 1, m.end()
        while i < len(src) and depth:
            depth += {"{": 1, "}": -1}.get(src[i], 0)
            i += 1
        bodies.append(src[m.end():i - 1])
    return bodies
for nome, texto in (("goodix", g), ("focaltech", f)):
    bad = arming_props(texto)
    chk(not bad, f"{nome} sem provider armado fora de comentario: {bad}")
r = (T/"arch/arm64/boot/dts/mediatek/mt6899-rodin.dts").read_text()
for label in ("spi1", "goodix_touch"):
    bodies = override_bodies(r, label)
    bad = [p for b in bodies for p in arming_props(b)]
    chk(bool(bodies) and not bad,
        f"rodin &{label} existe x{len(bodies)} sem provider armado: {bad}")
print(f"RESULT {'FAIL '+str(len(fails)) if fails else 'PASS'}")
sys.exit(1 if fails else 0)
