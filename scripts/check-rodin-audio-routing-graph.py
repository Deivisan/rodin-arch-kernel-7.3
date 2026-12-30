#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Grafo de roteamento de audio MT6899+MT6368+AW882xx fail-closed.

Companheiro de check-rodin-audio-afe-disabled.py (nos AFE/sound),
check-rodin-audio-binding.py (schemas) e
check-rodin-audio-mt6368-aw882xx.py (codec/amp no proprio dtsi).
Nenhum deles fecha o GRAFO entre arquivos:

  * &rodin_mt6368_codec / &aw882xx_amp nao tinham auditoria de
    referencias: um override de board `&aw882xx_amp { status =
    "okay"; }` em mt6899-rodin.dts, ou um consumidor
    `sound-dai = <&rodin_mt6368_codec>` em outro dtsi, passava em
    todos os checkers (o de codec/amp so le o proprio dtsi);
  * `sound-dai` e `audio-graph-card` nao eram tokens proibidos
    fora do dtsi codec-amp -- sao exatamente a superficie de
    dai-link generica que ligaria AFE->codec->amp sem usar a
    palavra dai-link;
  * os pins off de MT6368_CODEC_RODIN / AW882XX_AMP_RODIN no
    defconfig nao eram travados por checker nenhum e o
    BAD_CONFIG do checker AFE nao casa AW882XX:
    `CONFIG_SND_SOC_AW882XX=y` no defconfig passava, e remover
    o pin tambem.  Ausencia nao e fail-closed.

Este checker prova, fail-closed, sobre TODOS os mt6899*.dts/.dtsi:

  * o conjunto de arestas e exatamente: sound -mediatek,platform->
    afe, e um override de board status="disabled" (so isso) para
    cada um dos 8 labels de audio; nenhuma outra referencia
    &label existe (zero consumidor de clock/codec/amp/platform);
  * nenhum token de roteamento (dai-link, sound-dai,
    audio-graph-card, audio-routing, simple-audio-card, dl0,
    fs19) fora de comentarios;
  * nenhuma referencia/redefinicao por path: `&{/soc/...}` e
    `/ { sound { ... }; };` fundem no dtc igual a `&label`, mas
    eram invisiveis a contagem de `&label` -- consumidor de clock
    `clocks = <&{/soc/.../syscon@11050000} 1>`, mclk absurda via
    assigned-clock-rates em redefinicao por path do sound, reg/
    supply no codec/amp por path, overlay target-path/__overlay__
    e alias string "/sound" passavam em todos os checkers de
    audio (o de status DTB so ve status, nao provider armado).
    Zero uso legitimo na arvore (busca `&{` em arch/ = 0): ban
    fail-closed de `&{`, target-path/__overlay__, header de no
    de audio que nao seja a definicao exata `label: nome {` 1x
    (header nu ou com label fresco, ex. `evil:
    audio-amplifier-aw882xx { status = "okay"; }`, funde no dtc
    no mesmo no e o status posterior vence o disabled) e
    string de path com segmento de no de audio;
  * defconfig e fragmento: pin off exato (1x) dos tres simbolos
    e nenhum simbolo AW882XX/MT6368-codec ligado =y/=m.

HW=0, NAO-FLASHABLE, zero playback/DL0/FS19xx: esse caminho
derrubou a unidade no 6.6 e segue proibido ate reautorizacao
nominal do Deivison.  Habilitar qualquer no exige, numa mudanca
revisada unica: providers provados (clock/power/DMA/pinctrl),
binding, dai-links e a reautorizacao.  Nunca um flip de status.

Usage: check-rodin-audio-routing-graph.py [--root <repo-root>]
Arquivos ausentes/vazios sao falha, nunca skip.
"""
import argparse
import re
import sys
from pathlib import Path

# label -> referencias &label esperadas em todo o DTS.
# afe: override de board + mediatek,platform do sound.
# demais: so o override de board status="disabled".
EXPECTED_REFS = {
    "afe": 2,
    "afe_clk": 1,
    "audio_sram": 1,
    "btcvsd_snd": 1,
    "sound": 1,
    "snd_audio_dsp": 1,
    "rodin_mt6368_codec": 1,
    "aw882xx_amp": 1,
}
BOARD = "mt6899-rodin.dts"
# Label -> nome de no dos 8 labels: redefinicao por path usa o
# nome, nao o label.  Definicao legitima e sempre `label: nome {`
# com o label EXATO, exatamente 1x no conjunto inteiro.
NODE_OF = {
    "afe": "mt6899-afe-pcm@11050000",
    "afe_clk": "syscon@11050000",
    "audio_sram": "audio-sram@11060000",
    "btcvsd_snd": "mtk-btcvsd-snd@18830000",
    "sound": "sound",
    "snd_audio_dsp": "snd-audio-dsp",
    "rodin_mt6368_codec": "audio-codec-mt6368",
    "aw882xx_amp": "audio-amplifier-aw882xx",
}
AUDIO_NODE_NAMES = tuple(NODE_OF.values())
FORBIDDEN = ("dai-link", "dailink", "sound-dai", "audio-graph-card",
             "audio-routing", "simple-audio-card", "dl0", "fs19")
DEFCONFIG_PINS = (
    "# CONFIG_SND_SOC_MT6899_AFE is not set",
    "# CONFIG_SND_SOC_MT6368_CODEC_RODIN is not set",
    "# CONFIG_SND_SOC_AW882XX_AMP_RODIN is not set",
)
FRAGMENT_PINS = DEFCONFIG_PINS[1:]
BAD_CONFIG = re.compile(
    r"^CONFIG_[A-Z0-9_]*(AW882XX|MT6368[A-Z0-9_]*CODEC"
    r"|CODEC[A-Z0-9_]*MT6368)[A-Z0-9_]*=[ym]$")


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    return re.sub(r"//[^\n]*", " ", text)


def check_texts(texts, defconfig, fragment):
    """texts: {nome: conteudo} dos mt6899*.dts/.dtsi. -> [falhas]"""
    fails = []
    if not texts:
        return ["nenhum mt6899*.dts/.dtsi (grafo sem nos = falha)"]
    clean = {}
    for name, raw in sorted(texts.items()):
        if not raw or not raw.strip():
            fails.append(f"{name}: ausente ou vazio")
            raw = raw or ""
        clean[name] = strip_comments(raw)
    board = clean.get(BOARD, "")
    if not board:
        fails.append(f"{BOARD}: ausente ou vazio")

    for name, text in clean.items():
        low = text.lower()
        for tok in FORBIDDEN:
            if tok in low:
                fails.append(f"{name}: token de roteamento proibido "
                             f"{tok!r} (zero dai-link/sound-dai/DL0)")

    # Referencia/redefinicao por path: mesma fusao no dtc que
    # &label, invisivel a contagem abaixo.  Fail-closed total:
    # nenhum uso legitimo de &{/...} existe na arvore.
    defs = {label: 0 for label in NODE_OF}
    for name, text in clean.items():
        if re.search(r"&\s*\{", text):
            fails.append(f"{name}: referencia por path &{{/...}} "
                         "proibida (consumidor invisivel a "
                         "contagem de &label; use o grafo "
                         "fail-closed, zero consumidor)")
        low = text.lower()
        for tok in ("target-path", "__overlay__"):
            if tok in low:
                fails.append(f"{name}: overlay {tok!r} proibido "
                             "(arma no de audio por path)")
        for label, node in NODE_OF.items():
            for m in re.finditer(
                    r"(?<![\w@,.+-])" + re.escape(node) + r"\s*\{",
                    text):
                before = text[:m.start()]
                if re.search(r"(?:^|[\s;{])" + re.escape(label)
                             + r":\s*$", before):
                    defs[label] += 1
                elif before.endswith("&") and node == label:
                    pass  # &sound { }: override de board, abaixo
                else:
                    # Header nu OU com label fresco funde no dtc
                    # igual: `/ { evil: audio-amplifier-aw882xx {
                    # status = "okay"; }; };` reabre o no do amp
                    # (mesmo pai/nome) sem nenhum &label, e o
                    # status posterior vence o disabled de board.
                    # Codec/amp nao estao nos conjuntos dos
                    # checkers AFE/binding: aqui e a unica trava
                    # cross-file, entao qualquer header que nao
                    # seja a definicao exata falha.
                    fails.append(
                        f"{name}: redefinicao de {node!r} sem o "
                        f"label exato {label!r} (header nu ou com "
                        "label fresco funde no dtc sem &label e "
                        "pode flipar status; so a definicao "
                        "label: nome e o override disabled de "
                        "board sao permitidos)")
        for path in re.findall(r'=\s*"(/[^"]*)"', text):
            hit = set(path.split("/")) & set(AUDIO_NODE_NAMES)
            if hit:
                fails.append(f"{name}: string de path {path!r} "
                             f"aponta p/ no de audio {sorted(hit)} "
                             "(alias/target invisivel ao grafo)")

    for label, node in NODE_OF.items():
        if defs[label] != 1:
            fails.append(
                f"{label}: definicao {label}: {node} aparece "
                f"{defs[label]}x no conjunto, esperado 1x "
                "(definicao duplicada/ausente funde ou some "
                "com o no fora do grafo)")

    for label, want in EXPECTED_REFS.items():
        refs = [(fn, m.start()) for fn, t in clean.items()
                for m in re.finditer(r"&" + re.escape(label) + r"\b", t)]
        if len(refs) != want:
            fails.append(
                f"&{label}: {len(refs)} referencias "
                f"{sorted({fn for fn, _ in refs})}, esperado {want} "
                "(override de board disabled"
                + (" + mediatek,platform" if label == "afe" else "")
                + "); consumidor extra arma o caminho")
        # O override de board e exatamente status="disabled".
        overs = re.findall(r"&" + re.escape(label) + r"\s*\{([^{}]*)\}",
                           board)
        if len(overs) != 1:
            fails.append(f"&{label}: esperado 1 override em {BOARD}, "
                         f"achei {len(overs)}")
        elif re.sub(r"\s+", " ", overs[0]).strip() != \
                'status = "disabled";':
            fails.append(f"&{label}: override de board deve ser so "
                         f'status="disabled", achei {overs[0].strip()!r} '
                         "(flip sem provider provado)")

    # Unica aresta do grafo: sound -> afe via mediatek,platform.
    edges = [(fn, m.group(1)) for fn, t in clean.items()
             for m in re.finditer(r"mediatek,platform\s*=\s*<&(\w+)>", t)]
    if edges != [("mt6899.dtsi", "afe")]:
        fails.append(f"mediatek,platform: arestas {edges}, esperado "
                     "so [('mt6899.dtsi', 'afe')]")

    for what, text, pins in (("defconfig", defconfig, DEFCONFIG_PINS),
                             ("fragmento", fragment, FRAGMENT_PINS)):
        if not text or not text.strip():
            fails.append(f"{what}: ausente ou vazio")
            continue
        lines = [ln.strip() for ln in text.splitlines()]
        for pin in pins:
            if lines.count(pin) != 1:
                fails.append(f"{what}: pin fail-closed ausente ou "
                             f"duplicado, esperado 1x: {pin}")
        for ln in lines:
            if BAD_CONFIG.match(ln):
                fails.append(f"{what}: codec/amp ligado sem provider: "
                             f"{ln}")
    return fails


def check(root):
    dtsdir = root / "arch/arm64/boot/dts/mediatek"
    texts = {}
    for f in sorted(dtsdir.glob("mt6899*.dts")) + \
            sorted(dtsdir.glob("mt6899*.dtsi")):
        texts[f.name] = f.read_text(errors="strict") \
            if f.is_file() else ""
    def read(rel):
        p = root / rel
        return p.read_text(errors="strict") if p.is_file() else ""
    return check_texts(
        texts,
        read("arch/arm64/configs/rodin_defconfig"),
        read("arch/arm64/configs/"
             "rodin-73-audio-mt6368-aw882xx.config"))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(Path(__file__).resolve()
                                          .parents[1]))
    args = ap.parse_args(argv)
    try:
        fails = check(Path(args.root))
    except Exception as exc:  # entrada ilegivel e falha
        print(f"FAIL: audio-routing-graph check error: {exc}",
              file=sys.stderr)
        return 1
    for f in fails:
        print(f"FAIL: {f}", file=sys.stderr)
    if fails:
        return 1
    print("OK: grafo audio MT6899+MT6368+AW882xx fail-closed "
          "(1 aresta sound->afe, 8 overrides disabled, zero "
          "dai-link/sound-dai/DL0/FS19xx, pins off no defconfig)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
