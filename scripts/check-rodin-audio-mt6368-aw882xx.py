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
    "snd_pcm", "dai_link", "DL0", "FS19",
]
FORBIDDEN_DTSI = [
    "dai-link", "sound-dai", "-supply", "clocks", "reset-gpios",
    "reg =", "DL0", "FS19", 'status = "okay"',
]
SYMBOLS = ["SND_SOC_MT6368_CODEC_RODIN", "SND_SOC_AW882XX_AMP_RODIN"]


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
    for token in ("-ENODEV", "-ENOSYS", "rodin_audio_part_decision"):
        if token not in header:
            return fail(f"header sem {token}")

    for rel in DRIVERS:
        src = read(rel)
        # comentarios podem citar a trava; codigo nao pode usar as APIs
        code = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
        code = re.sub(r"//[^\n]*", "", code)
        for bad in FORBIDDEN_DRIVER:
            if bad in code:
                return fail(f"{rel}: proibido {bad}")
        if "rodin_audio_part_decision" not in code:
            return fail(f"{rel}: probe fora da politica fail-closed")
        if re.search(r"return\s+0\s*;", code):
            return fail(f"{rel}: return 0 no probe")

    dtsi = read(DTSI)
    body = re.sub(r"/\*.*?\*/", "", dtsi, flags=re.S)
    if body.count('status = "disabled"') != 2:
        return fail("dtsi: esperado exatamente 2 nos disabled")
    for bad in FORBIDDEN_DTSI:
        if bad in body:
            return fail(f"dtsi: proibido {bad}")
    for compat in ("mediatek,mt6368-codec-rodin", "awinic,aw882xx-rodin"):
        if compat not in body:
            return fail(f"dtsi: sem compatible {compat}")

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
