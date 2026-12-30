#!/usr/bin/env python3
"""Lane1879: interconnect/NoC estrangeiro fail-closed (NAO-FLASHABLE, HW=0).

Sem provider ICC MT6899 (DVFSRC/EMI nao portados), sem DTS interconnects
e sem consumidor: core e raizes estrangeiras (QCOM/IMX/SAMSUNG/EXYNOS/
MTK de outro SoC/CLK) nascem pinados off exatos em defconfig, seed-off
e fragmento. Pin e linha exata 1x: substring em comentario nao conta,
duplicado nao conta, qualquer CONFIG_INTERCONNECT*=[ym] reprova
(default/select/seed nao ressuscita provider estrangeiro em silencio).
Flip exige provider MT6899 com fonte primaria + DTS + OK do Deivison.

Censo (reposicao-1412/06): a guarda so lia os 3 arquivos pinados, entao
CONFIG_INTERCONNECT*=[ym] em qualquer OUTRO fragmento de
arch/arm64/configs/ (merge_config funde todos) e interconnects=/
#interconnect-cells/compatible *interconnect* em mt6899*.dts[i] -- o
"sem DTS interconnects" do paragrafo acima -- passavam sem reprovar.
validate() agora censa toda chave extra: config extra com =y/=m e DTS
com token ICC (fora de comentario) reprovam; main() alimenta todos os
configs + mt6899*.dts* e glob vazio e FAIL, nunca skip.

Censo (lote0452): o censo anterior ainda escapava por (a) compatible
com "interconnect" so na 2a string (fallback), (b) token ICC em
arquivo fora do glob mt6899*.dts* -- rodin-icc.dtsi, evil.inc ou
sub/evil.dtsi incluidos via #include --, (c) CONFIG_INTERCONNECT=y
com comentario trailing (regex ancorada no fim da linha) e (d)
fragmento em subdiretorio de configs/. Agora: compatible casa
qualquer string da lista, =y/=m casa mesmo com trailing, e o censo
e recursivo em configs/ e em dts/mediatek/ com qualquer sufixo.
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
ON = re.compile(r"^CONFIG_(INTERCONNECT[A-Z0-9_]*)=[ym](?:\s|#|$)")
DTS_ICC = re.compile(
    r"\binterconnects\s*=|\binterconnect-names\s*="
    r"|#interconnect-cells"
    r'|compatible\s*=\s*(?:"[^"]*"\s*,\s*)*"[^"]*interconnect', re.I)


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    return re.sub(r"//[^\n]*", " ", text)


def validate(texts):
    """texts: dict caminho->texto (None = ausente). Retorna lista de erros.

    FILES: pin exato 1x. Qualquer chave extra tambem e censada:
    config (nao .dts/.dtsi) com CONFIG_INTERCONNECT*=[ym] reprova e
    DTS com token ICC fora de comentario reprova.
    """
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
    for caminho, texto in sorted(texts.items()):
        if texto is None:
            if caminho not in FILES:
                erros.append(f"{caminho}: ausente")
            continue
        if "/boot/dts/" in caminho or caminho.endswith(
                (".dts", ".dtsi", ".dtso")):
            m = DTS_ICC.search(strip_comments(texto))
            if m:
                erros.append(f"{caminho}: token ICC {m.group(0)!r} "
                             "(sem provider/consumidor provado)")
            continue
        for linha in texto.splitlines():
            if ON.match(linha.strip()):
                erros.append(f"{caminho}: ligado {linha.strip()}")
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
    cfgdir = root / "arch/arm64/configs"
    extras = sorted(p for p in cfgdir.rglob("*") if p.is_file()
                    and p.relative_to(root).as_posix() not in FILES)
    dtsdir = root / "arch/arm64/boot/dts/mediatek"
    dts = sorted(p for p in dtsdir.rglob("*") if p.is_file())
    erros = []
    if not extras:
        erros.append("nenhum config extra em arch/arm64/configs "
                     "(censo vazio nao e PASS)")
    if not dts:
        erros.append("nenhum arquivo em dts/mediatek "
                     "(censo vazio nao e PASS)")
    for p in extras + dts:
        texts[p.relative_to(root).as_posix()] = p.read_text()
    erros += validate(texts)
    for e in erros:
        print(f"FAIL interconnect: {e}", file=sys.stderr)
    if erros:
        return 1
    print(f"PASS interconnect off pins={len(PINS)} arquivos={len(FILES)} "
          f"extras={len(extras)} dts={len(dts)} HW=0")
    return 0


if __name__ == "__main__":
    sys.exit(main())
