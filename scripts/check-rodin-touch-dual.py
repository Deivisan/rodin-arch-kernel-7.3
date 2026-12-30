#!/usr/bin/env python3
"""Fail-closed checker: rodin dual touch lane03 (HW=0, sem push).
Exit 1 on any violation. No network, no HW access.

Noite-0400 lane03 (mutantes): substring em comentario nao prova
nada. Status/config/tokens sao conferidos no codigo sem
comentarios, com valores exatos: status="ok" e alias DT de
"okay" (enabled), /delete-property/ status e okay implicito e
padding de 'status = "disabled"' em comentario nao conta --
o codigo real tem exatamente 2 status, ambos "disabled".
check_texts() e puro p/ testes negativos em memoria.
"""
import pathlib, re, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent

def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)

def check_texts(g, f, h, c, drv=""):
    """Retorna lista de falhas (vazia = PASS)."""
    fails = []
    def chk(cond, msg):
        if not cond: fails.append(msg)
    both = g + f
    code = strip_comments(both)
    hcode = strip_comments(h)
    # Status exato no codigo: 2 atribuicoes, ambas disabled.
    # Qualquer outro valor ("ok"/"okay"/...), duplicado,
    # /delete-property/ ou status nao-parseavel = FAIL.
    statuses = re.findall(r'status\s*=\s*"([^"]*)"\s*;', code)
    chk(statuses == ["disabled", "disabled"],
        f"status no codigo {statuses} != [disabled, disabled] "
        f"(flip/ok/duplicado fail-closed)")
    chk(len(re.findall(r"(?<![\w-])status\b", code)) == 2,
        "status fora de atribuicao simples (delete-property?)")
    chk("/delete-node/" not in code and "/delete-property/" not in code,
        "delete-node/property nao modelado (fail-closed)")
    chk(code.count("spi@11011800") == 0 and code.count("touch@0") == 1,
        "spi1 definido uma vez em mt6899-i2c-spi.dtsi; aqui so &spi1/touch@0")
    chk(re.findall(r"compatible\s*=\s*([^;]+);", code)
        == ['"xiaomi,touch-spi"']
        and "spi-max-frequency = <15000000>;" in code,
        "shared compat unico + 15MHz")
    for tok in ["goodix,firmware-name", "focaltech,max-touch-number",
                "121999", "271199"]:
        chk(tok in code, f"contrato vendor presente no codigo: {tok}")
    # GPIO9 so existe documentado em comentario (sem provider);
    # e o unico token aceito fora do codigo.
    chk("GPIO9" in both, "contrato vendor documentado: GPIO9")
    chk("focaltech,fts" not in code,
        "sem compatible generico focaltech,fts fora de comentario")
    for tok in ["goodix_id_match && g->focaltech_id_match", "storm_latched",
                "!g->dt_enabled", "-EPROBE_DEFER", "RODIN_TOUCH_NONE"]:
        chk(tok in hcode, f"arbitragem fail-closed no codigo: {tok}")
    # Config ancorada: linha exata, sem duplicado/conflito;
    # =m em comentario nao liga driver nenhum.
    cfg, dups = {}, []
    for line in c.splitlines():
        m = re.match(r"CONFIG_([A-Z0-9_]+)=([ymn])$", line)
        n = re.match(r"# CONFIG_([A-Z0-9_]+) is not set$", line)
        if m:
            sym, val = m.groups()
        elif n:
            sym, val = n.group(1), "n"
        elif line.startswith(("CONFIG_", "# CONFIG_")):
            fails.append(f"config malformada: {line!r}")
            continue
        else:
            continue
        if sym in cfg: dups.append(sym)
        cfg[sym] = val
    chk(not dups, f"config duplicada: {dups}")
    chk(cfg.get("TOUCHSCREEN_GOODIX_BERLIN_SPI") == "m"
        and cfg.get("TOUCHSCREEN_FOCALTECH_FT3683G") == "m",
        "ambos =m (linha exata)")
    chk(not any(s.startswith("TOUCHSCREEN_") and v == "y"
                for s, v in cfg.items()),
        "nenhum touch built-in =y")
    chk(cfg.get("TOUCHSCREEN_FOCALTECH_TOUCH") == "n"
        and cfg.get("TOUCHSCREEN_GOODIX_BERLIN_I2C") == "n",
        "vendor/I2C off (not set exato)")
    chk("NAO-FLASHABLE" in both and "NAO-FLASHABLE" in h,
        "NAO-FLASHABLE marcado")
    if drv:
        # lane5 drivers-offline: probe dos dois vendors tem que
        # recusar lista compatible inventada/duplicada e forma
        # SPI fora do pin (CS/mode/15MHz exatos), sem API de HW.
        # Comentario nao conta (strip) e contagem e exata: um
        # driver sem a guarda = FAIL mesmo com o outro certo.
        dcode = strip_comments(drv)
        for tok in ("rodin_touch_compatible_exact(",
                    "rodin_touch_spi_shape_exact(",
                    '"spi-max-frequency"',
                    "of_property_count_strings"):
            chk(dcode.count(tok) == 2,
                f"guarda probe x2 (goodix+focaltech): {tok} "
                f"x{dcode.count(tok)}")
        chk("max_speed_hz >" not in dcode,
            "sem teto solto max_speed_hz> (pin e exato)")
        for api in ("spi_write", "spi_read", "spi_sync",
                    "spi_transfer", "spi_async", "request_irq",
                    "devm_request_irq", "regulator_enable",
                    "devm_gpiod_get", "gpiod_set_value",
                    "i2c_transfer", "i2c_master_send"):
            chk(not re.search(r"\b" + api + r"\s*\(", dcode),
                f"sem API HW/I2C no probe offline: {api}")
    return fails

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
def arming_fails(g, f, r):
    # Lane03 (ja na main): nenhum provider armado no touch main;
    # phandles nao existem e GPIO9 storma no 6.6.166.
    out = []
    for nome, texto in (("goodix", g), ("focaltech", f)):
        bad = arming_props(texto)
        if bad:
            out.append(f"{nome} sem provider armado fora de comentario: {bad}")
    for label in ("spi1", "goodix_touch"):
        bodies = override_bodies(r, label)
        bad = [p for b in bodies for p in arming_props(b)]
        if not bodies or bad:
            out.append(f"rodin &{label} existe x{len(bodies)} sem provider armado: {bad}")
    return out

def include_fails(r):
    # Lane8 (rebase ff917a2): ler o fragmento focaltech direto do
    # disco nao prova que ele entra no DTB. Sem o #include no board
    # o conjunto focaltech,* some em silencio e o checker passava
    # verde (fragmento orfao). Ordem importa no dtc: i2c-spi define
    # &spi1, goodix define &goodix_touch, focaltech so completa o
    # mesmo no. Include em comentario nao conta.
    incs = re.findall(r'(?m)^[ \t]*#[ \t]*include[ \t]+"([^"]+)"',
                      strip_comments(r))
    want = ["mt6899-i2c-spi.dtsi", "mt6899-touch-goodix.dtsi",
            "mt6899-touch-focaltech.dtsi"]
    out = [f"include touch {n} x{incs.count(n)} != 1 "
           f"(orfao/duplicado fail-closed)"
           for n in want if incs.count(n) != 1]
    if not out and [incs.index(n) for n in want] != sorted(
            incs.index(n) for n in want):
        out.append("ordem include touch != i2c-spi < goodix < "
                   "focaltech (label indefinido no dtc)")
    return out


def main():
    try:
        g = (ROOT/"arch/arm64/boot/dts/mediatek/mt6899-touch-goodix.dtsi").read_text()
        f = (ROOT/"arch/arm64/boot/dts/mediatek/mt6899-touch-focaltech.dtsi").read_text()
        h = (ROOT/"drivers/input/touchscreen/rodin-touch-dual.h").read_text()
        c = (ROOT/"arch/arm64/configs/rodin-73-touch-dual.config").read_text()
        drv = ((ROOT/"drivers/input/touchscreen/goodix-gt9916r.c").read_text()
               + (ROOT/"drivers/input/touchscreen/focaltech-ft3683g.c").read_text())
    except OSError as e:
        print(f"FAIL ilegivel (fail-closed): {e}")
        return 1
    fails = check_texts(g, f, h, c, drv)
    try:
        r = (ROOT/"arch/arm64/boot/dts/mediatek/mt6899-rodin.dts").read_text()
    except OSError as e:
        print(f"FAIL ilegivel (fail-closed): {e}")
        return 1
    fails += arming_fails(g, f, r)
    fails += include_fails(r)
    for msg in fails:
        print(f"FAIL {msg}")
    print(f"RESULT {'FAIL '+str(len(fails)) if fails else 'PASS'}")
    return 1 if fails else 0

if __name__ == "__main__":
    sys.exit(main())
