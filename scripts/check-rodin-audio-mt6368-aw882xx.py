#!/usr/bin/env python3
"""Checker fail-closed: MT6368 codec + AW882xx amp disabled (lane04).

HW=0, NAO-FLASHABLE, zero playback/DL0/FS19xx.  Rejeita qualquer
flip para okay, dai-link, supply/clock/reg fiado no dtsi, simbolo
ligado no fragmento, default != n, registro ASoC/regmap/I2C nos
drivers e caminho de sucesso (return 0) na politica de probe.
Aceita --root na lane (tree/...) ou na raiz do repo integrado.
"""
import argparse
import re
import sys
from pathlib import Path

SOC = "sound/soc/mediatek/mt6899"
DTSI = "arch/arm64/boot/dts/mediatek/mt6899-audio-codec-amp.dtsi"
FRAG = "arch/arm64/configs/rodin-73-audio-mt6368-aw882xx.config"
BIND = "Documentation/devicetree/bindings/sound/rodin,mt6368-aw882xx.yaml"
DRIVERS = [f"{SOC}/rodin-mt6368-codec.c", f"{SOC}/rodin-aw882xx-amp.c"]
HEADER = f"{SOC}/rodin-mt6368-aw882xx.h"
FORBIDDEN_DRIVER = [
    "snd_soc_register", "devm_snd_soc", "regmap_", "i2c_transfer",
    "i2c_smbus", "devm_regulator", "regulator_enable", "clk_prepare",
    "devm_gpiod", "gpiod_set", "ioremap", "readl", "writel",
    "snd_pcm", "snd_soc_dai", "dai_link", "dai-link", "DL0", "FS19",
]
FORBIDDEN_DTSI = [
    "dai-link", "sound-dai", "-supply", "clocks", "reset-gpios",
    "reg =", "DL0", "FS19", 'status = "okay"',
]
SYMBOLS = ["SND_SOC_MT6368_CODEC_RODIN", "SND_SOC_AW882XX_AMP_RODIN"]


# Exact DTSI shape: substring checks alone accepted a third node
# born okay (no status, or status="okay" without spaces), a
# reg=<...> without spaces, and arming properties (interrupts,
# *-gpios, pinctrl-*, dmas, power-domains) on the disabled nodes.
# Parse the structure instead: root with exactly the two known
# children, each with exactly compatible + status="disabled".
EXPECTED_NODES = {
    "rodin_mt6368_codec": ("audio-codec-mt6368",
                           "mediatek,mt6368-codec-rodin"),
    "aw882xx_amp": ("audio-amplifier-aw882xx", "awinic,aw882xx-rodin"),
}


def _split_body(body):
    """(props dict, [(header, child_body)]) at depth 0, or None."""
    props, children, depth, in_str, start = {}, [], 0, False, 0
    i = 0
    while i < len(body):
        c = body[i]
        if c == '"':
            in_str = not in_str
        elif not in_str and c == "{":
            if depth == 0:
                header, cstart = body[start:i].strip(), i + 1
            depth += 1
        elif not in_str and c == "}":
            depth -= 1
            if depth < 0:
                return None
            if depth == 0:
                children.append((header, body[cstart:i]))
                start = i + 1
        elif not in_str and c == ";" and depth == 0:
            stmt, start = body[start:i].strip(), i + 1
            if stmt:
                name, eq, value = stmt.partition("=")
                name = name.strip()
                if not eq or name in props:
                    return None
                props[name] = re.sub(r"\s+", " ", value.strip())
        i += 1
    if depth or in_str or body[start:].strip().strip(";"):
        return None
    return props, children


def check_dtsi_shape(body):
    """Return an error string, or None for the exact disabled shape."""
    roots = _split_body(body)
    if roots is None:
        return "dtsi: estrutura nao parseavel (fail-closed)"
    props, children = roots
    if props or len(children) != 1 or children[0][0] != "/":
        return "dtsi: esperado exatamente um no raiz / sem props"
    inner = _split_body(children[0][1])
    if inner is None:
        return "dtsi: raiz nao parseavel (fail-closed)"
    props, children = inner
    if props or len(children) != len(EXPECTED_NODES):
        return (f"dtsi: esperado exatamente {len(EXPECTED_NODES)} "
                f"nos filhos sem props na raiz, got {len(children)}")
    seen = set()
    for header, child_body in children:
        m = re.fullmatch(r"([A-Za-z0-9_]+)\s*:\s*([A-Za-z0-9_,.@+-]+)",
                         header)
        if not m or m.group(1) not in EXPECTED_NODES \
                or m.group(1) in seen:
            return f"dtsi: no filho inesperado/duplicado {header!r}"
        seen.add(m.group(1))
        want_name, want_compat = EXPECTED_NODES[m.group(1)]
        if m.group(2) != want_name:
            return f"dtsi: {m.group(1)} nome {m.group(2)!r} != {want_name!r}"
        parsed = _split_body(child_body)
        if parsed is None:
            return f"dtsi: {m.group(1)} nao parseavel (fail-closed)"
        cprops, cchildren = parsed
        if cchildren:
            return f"dtsi: {m.group(1)} com no filho (dai-link?)"
        want = {"compatible": f'"{want_compat}"',
                "status": '"disabled"'}
        if cprops != want:
            return (f"dtsi: {m.group(1)} props {cprops} != {want} "
                    "(sem reg/supply/clock/irq/gpio/pinctrl/dma/"
                    "power-domain nem status implicito/okay)")
    if seen != set(EXPECTED_NODES):
        return f"dtsi: nos {sorted(seen)} != {sorted(EXPECTED_NODES)}"
    return None


def fail(msg):
    print(f"FAIL: {msg}", file=sys.stderr)
    return 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    root = Path(ap.parse_args().root)
    base = root / "tree" if (root / "tree" / SOC).is_dir() else root

    def read(rel):
        p = base / rel
        return p.read_text() if p.is_file() else None

    for rel in DRIVERS + [HEADER, DTSI, FRAG, BIND,
                          f"{SOC}/Kconfig", f"{SOC}/Makefile"]:
        if read(rel) is None:
            return fail(f"ausente: {rel}")

    header = read(HEADER)
    if re.search(r"return\s+0\s*;", header):
        return fail("politica de probe com return 0 (sucesso)")
    for token in ("-ENODEV", "-EOPNOTSUPP", "rodin_audio_part_decision"):
        if token not in header:
            return fail(f"header sem {token}")

    for rel in DRIVERS:
        src = read(rel)
        # comentarios podem citar a trava; codigo nao pode usar as APIs
        code = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
        code = re.sub(r"//[^\n]*", "", code)
        # Unica superficie dai permitida: fato has_dai_link +
        # inspecao de presenca da prop (recusa -EPERM no header).
        masked = code.replace("has_dai_link", "has_link_fact")
        masked = masked.replace(
            'device_property_present(dev, "dai-link")',
            "device_property_present(dev, PROP_LINK)")
        for bad in FORBIDDEN_DRIVER:
            if bad in masked:
                return fail(f"{rel}: proibido {bad}")
        if code.count("ret = rodin_audio_gate(RODIN_AUDIO_OP_PROBE, "
                      "&facts);") != 1:
            return fail(f"{rel}: probe fora da politica fail-closed")
        if re.search(r"return\s+0\s*;", code):
            return fail(f"{rel}: return 0 no probe")

    dtsi = read(DTSI)
    body = re.sub(r"/\*.*?\*/", "", dtsi, flags=re.S)
    body = re.sub(r"//[^\n]*", "", body)
    err = check_dtsi_shape(body)
    if err:
        return fail(err)
    # Belt and braces: arming tokens anywhere, any spacing.
    squashed = re.sub(r"\s+", "", body)
    for bad in FORBIDDEN_DTSI:
        if bad in body or re.sub(r"\s+", "", bad) in squashed:
            return fail(f"dtsi: proibido {bad}")

    kconfig = read(f"{SOC}/Kconfig")
    for sym in SYMBOLS:
        m = re.search(rf"config {sym}\n(.*?)(?=\nconfig |\Z)",
                      kconfig, re.S)
        if not m or "default n" not in m.group(1):
            return fail(f"Kconfig {sym} sem default n")
    makefile = read(f"{SOC}/Makefile")
    for sym, obj in zip(SYMBOLS,
                        ["rodin-mt6368-codec.o", "rodin-aw882xx-amp.o"]):
        if f"obj-$(CONFIG_{sym}) += {obj}" not in makefile:
            return fail(f"Makefile sem objeto {obj}")

    frag = read(FRAG)
    for sym in SYMBOLS:
        if f"# CONFIG_{sym} is not set" not in frag:
            return fail(f"fragmento sem '# CONFIG_{sym} is not set'")
        if re.search(rf"^CONFIG_{sym}=[ym]", frag, re.M):
            return fail(f"fragmento liga CONFIG_{sym}")

    bind = read(BIND)
    if "const: disabled" not in bind or "unevaluatedProperties: false" not in bind:
        return fail("binding sem status const disabled/fechado")

    print("OK: MT6368 codec + AW882xx amp disabled, zero "
          "dai-link/DL0/FS19xx/playback, probe sem sucesso")
    return 0


if __name__ == "__main__":
    sys.exit(main())
