#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Fail-closed: DVB/tuner estrangeiro OFF no rodin 7.3. NAO-FLASHABLE, HW=0.

Rodin (POCO X7 Pro) nao tem tuner/demod DVB nem no DTS mt6899; o seed
arm64 deixou so "# CONFIG_DVB_NET is not set" orfao, sem pin dos pais
(MEDIA_DIGITAL_TV_SUPPORT/DVB_CORE/MEDIA_TUNER). O checker de camera
nao cobre DVB_*/TUNER_* no FAMILY_RE e nao e chamado pelo mini-build,
e o mini-build so confere linhas presentes no defconfig: DVB_CORE=y
via select/default/fragmento passava verde. Este checker fecha isso:
  * off explicito x1 dos simbolos core em defconfig, seed-off e no
    fragmento rodin-73-dvb-tuner.config (ausente/duplicado = FAIL;
    substring em comentario nao conta, so linha ancorada);
  * CONFIG com DVB/TUNER em qualquer posicao (VIDEO_CX88_DVB selecta
    DVB_CORE, MEDIA_TUNER_CUSTOMISE) ou MEDIA_(DIGITAL|ANALOG)_TV_SUPPORT
    =y/=m em qualquer arch/arm64/configs/*.config ou defconfig = FAIL;
  * keyword dvb/tuner/frontend/demod ou chip tuner/demod sem keyword
    no compatible (si2157, r820t, tda182xx...) em qualquer linha de
    mt6899*.dts(i) ou de include alcancado a partir deles, em
    qualquer forma que o build aceita: #include "...", #include <...>
    (resolvido nos -I do cpp/dtc) e /include/ "..." nativo do dtc
    (include ausente = FAIL; chave/compatible em outra linha nao
    esconde; strip de comentario respeita string) = FAIL; forma
    "# include" com espaco (cpp aceita) tambem entra na fila,
    include por macro/include_next = FAIL e escape octal/hex em
    string e decodificado antes do censo ("si\\062157" = si2157
    no DTB, lote 0446);
  * arquivo ausente/ilegivel = FAIL (exit 2).
Uso: check-rodin-dvb-tuner-disabled.py [--root ROOT]
"""
import argparse
import pathlib
import re
import sys

CORE_OFF = ("MEDIA_DIGITAL_TV_SUPPORT", "MEDIA_ANALOG_TV_SUPPORT",
            "MEDIA_TUNER", "DVB_CORE", "DVB_NET", "DVB_USB", "DVB_USB_V2")
SET_RE = re.compile(
    r"^CONFIG_(?:[A-Z0-9_]*(?:DVB|TUNER)[A-Z0-9_]*|"
    r"MEDIA_(?:DIGITAL|ANALOG)_TV_SUPPORT)=[ym]$")
DTS_RE = re.compile(
    r"dvb|tuner|frontend|demod|\b(?:si21(?:57|65|68)|r820t|tda182\d\d|"
    r"cxd28\d\d|mn8847\d|m88ds3103|stv09\d\d|rtl283\d|e4000|fc001\d|"
    r"xc[45]000|mt206\d|lgdt330\d|s5h14\d\d|au8522|bcm3510|drxd|ds3000|"
    r"zl10353|ves1820|nxt200x|stb6[01]00|tda100\d\d|helene)\b", re.I)
# cpp aceita espaco entre # e include ("# include \"evil.dtsi\""):
# sem o \s* o arquivo incluido nao entrava na fila e o no tuner
# nele passava sem ser lido (lote 0446). Include por macro ou
# include_next tambem nao e resolvido aqui: FAIL (fail-closed).
INCLUDE_RE = re.compile(r'(?:#\s*include|/include/)\s*"([^"]+)"')
ANGLE_RE = re.compile(r"#\s*include\s*<([^>]+)>")
MACRO_INCLUDE_RE = re.compile(
    r"(?m)^[ \t]*#[ \t]*include(?:_next)?[ \t]+(?![\"<])\S")
MIRRORS = ("arch/arm64/configs/rodin_defconfig",
           "arch/arm64/configs/seed-off.config",
           "arch/arm64/configs/rodin-73-dvb-tuner.config")


def strip_dts_comments(text):
    # Respeita string: "/*" dentro de aspas nao abre comentario (nem
    # "//" apaga o resto da linha); comentario /* sem fechar mantem
    # o resto visivel (fail-closed, dtc reprovaria de qualquer forma).
    out, i, n, in_str = [], 0, len(text), False
    while i < n:
        c = text[i]
        if in_str:
            out.append(c)
            if c == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            in_str = c != '"'
            i += 1
        elif c == '"':
            in_str = True
            out.append(c)
            i += 1
        elif text.startswith("//", i):
            j = text.find("\n", i)
            i = n if j < 0 else j
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            if j < 0:
                out.append(text[i:])
                break
            out.append(" ")
            i = j + 2
        else:
            out.append(c)
            i += 1
    return "".join(out)


def decode_dts_escapes(text):
    # dtc decodifica escape em string: "si\062157" vira si2157 no
    # DTB, mas o regex cru nao via o chip (lote 0446). Decodificar
    # octal/hex/simples antes do censo de keyword (fail-closed:
    # so pode criar match, nunca apagar um ja visivel).
    def repl(m):
        esc = m.group(1)
        if esc.startswith(("x", "X")):
            return chr(int(esc[1:], 16) & 0xFF)
        if esc[0].isdigit():
            return chr(int(esc, 8) & 0xFF)
        return {"n": "\n", "t": "\t", "r": "\r"}.get(esc, esc)
    return re.sub(r"\\(x[0-9a-fA-F]+|[0-7]{1,3}|.)", repl, text,
                  flags=re.S)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("root_pos", nargs="?")
    args = ap.parse_args()
    root = pathlib.Path(args.root_pos or args.root)
    fails = []

    def read(rel):
        try:
            return (root / rel).read_text(errors="strict")
        except OSError as e:
            fails.append(f"{rel}: ilegivel ({e})")
            return None

    for rel in MIRRORS:
        text = read(rel)
        if text is None:
            continue
        lines = text.splitlines()
        for sym in CORE_OFF:
            n = lines.count(f"# CONFIG_{sym} is not set")
            if n != 1:
                fails.append(f"{rel}: off de {sym} x{n}, esperado x1")

    cfg_dir = root / "arch/arm64/configs"
    configs = sorted(cfg_dir.glob("*.config")) + [cfg_dir / "rodin_defconfig"]
    if not configs or not (cfg_dir / "rodin_defconfig").is_file():
        fails.append("arch/arm64/configs: defconfig ausente")
    for cfg in configs:
        try:
            lines = cfg.read_text(errors="strict").splitlines()
        except OSError as e:
            fails.append(f"{cfg.name}: ilegivel ({e})")
            continue
        for line in lines:
            if SET_RE.match(line.strip()):
                fails.append(f"{cfg.name}: ligado estrangeiro: {line.strip()}")

    dts_dir = root / "arch/arm64/boot/dts/mediatek"
    dts = sorted(dts_dir.glob("mt6899*.dts")) + sorted(dts_dir.glob("mt6899*.dtsi"))
    if not dts:
        fails.append("mt6899*.dts(i): nenhum arquivo (fail-closed)")
    queue, seen = list(dts), set()
    while queue:
        f = queue.pop()
        if f.resolve() in seen:
            continue
        seen.add(f.resolve())
        try:
            body = strip_dts_comments(f.read_text(errors="strict"))
        except OSError as e:
            fails.append(f"{f.name}: ilegivel ({e})")
            continue
        if MACRO_INCLUDE_RE.search(body):
            fails.append(f"{f.name}: include por macro/include_next "
                         "(nao resolvido; fail-closed)")
        for inc in INCLUDE_RE.findall(body):
            cand = (f.parent / inc).resolve()
            if not cand.is_file():
                fails.append(f"{f.name}: include ausente {inc} (fail-closed)")
            else:
                queue.append(cand)
        for inc in ANGLE_RE.findall(body):
            # cpp/dtc resolvem <...> nos -I: dir do arquivo, dts/mediatek,
            # dts/ e include/ da raiz; nao achar em nenhum = FAIL.
            cands = [(f.parent / inc), (dts_dir / inc),
                     (dts_dir.parent / inc), (root / "include" / inc),
                     (root / inc)]
            cand = next((c.resolve() for c in cands if c.is_file()), None)
            if cand is None:
                fails.append(f"{f.name}: include ausente <{inc}> (fail-closed)")
            else:
                queue.append(cand)
        for line in decode_dts_escapes(body).splitlines():
            if DTS_RE.search(line):
                fails.append(f"{f.name}: no/compatible DVB/tuner: {line.strip()}")
    dts = sorted(seen)

    if fails:
        for f in fails:
            print(f"FAIL dvb-tuner: {f}", file=sys.stderr)
        return 2
    print(f"dvb-tuner OFF OK: {len(CORE_OFF)} simbolos x{len(MIRRORS)} espelhos, "
          f"{len(configs)} configs, {len(dts)} dts")
    return 0


if __name__ == "__main__":
    sys.exit(main())
