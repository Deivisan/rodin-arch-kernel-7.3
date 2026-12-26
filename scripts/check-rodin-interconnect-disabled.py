#!/usr/bin/env python3
"""Lane1879: interconnect/NoC estrangeiro fail-closed (NAO-FLASHABLE, HW=0).

Sem provider ICC MT6899 (DVFSRC/EMI nao portados), sem DTS interconnects
e sem consumidor: core e raizes estrangeiras (QCOM/IMX/SAMSUNG/EXYNOS/
MTK de outro SoC/CLK) nascem pinados off exatos em defconfig, seed-off
e fragmento. Pin e linha exata 1x: substring em comentario nao conta,
duplicado nao conta, qualquer CONFIG_INTERCONNECT*=[ym] reprova
(default/select/seed nao ressuscita provider estrangeiro em silencio).
Flip exige provider MT6899 com fonte primaria + DTS + OK do Deivison.
"""
import argparse
import pathlib
import re
import sys

PINS = (
    "INTERCONNECT", "INTERCONNECT_CLK", "INTERCONNECT_MTK",
    "INTERCONNECT_MTK_DVFSRC_EMI", "INTERCONNECT_QCOM",
    "INTERCONNECT_IMX", "INTERCONNECT_SAMSUNG", "INTERCONNECT_EXYNOS",
)
FILES = (
    "arch/arm64/configs/rodin_defconfig",
    "arch/arm64/configs/seed-off.config",
    "arch/arm64/configs/rodin-73-interconnect.config",
)
ON = re.compile(r"^CONFIG_(INTERCONNECT[A-Z0-9_]*)=[ym]$")


def validate(texts):
    """texts: dict caminho->texto (None = ausente). Retorna lista de erros."""
    erros = []
    for caminho in FILES:
        texto = texts.get(caminho)
        if texto is None:
            erros.append(f"{caminho}: ausente")
            continue
        linhas = texto.splitlines()
        for sym in PINS:
            pin = f"# CONFIG_{sym} is not set"
            if linhas.count(pin) != 1:
                erros.append(f"{caminho}: pin exato {pin!r} x{linhas.count(pin)}")
        for linha in linhas:
            if ON.match(linha):
                erros.append(f"{caminho}: ligado {linha}")
    return erros


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    args = ap.parse_args()
    root = pathlib.Path(args.root)
    texts = {}
    for caminho in FILES:
        p = root / caminho
        texts[caminho] = p.read_text() if p.is_file() else None
    erros = validate(texts)
    for e in erros:
        print(f"FAIL interconnect: {e}", file=sys.stderr)
    if erros:
        return 1
    print(f"PASS interconnect off pins={len(PINS)} arquivos={len(FILES)} HW=0")
    return 0


if __name__ == "__main__":
    sys.exit(main())
