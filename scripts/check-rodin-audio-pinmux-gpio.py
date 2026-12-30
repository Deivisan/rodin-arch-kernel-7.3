#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Fail-closed: nenhum pin/GPIO de audio MT6899 armado no DTS (rodin 7.3).

NAO-FLASHABLE, HW=0, zero playback/DL0/FS19xx.  Angulo nao coberto
pelos checkers de audio existentes (afe-disabled, afe-driver,
binding, compile-only, dapm-supplies, machine-gate, mt6363-machine,
mt6368-aw882xx, mt6368-clocks, routing-graph): eles travam os nos
AFE/sound/codec/amp, o driver e o grafo dai-link, mas nenhum le
mt6899-pinmux.dtsi atras de grupo de pinos de audio.  Um grupo
i2s/etdm/dmic/headset/speaker sob &pio e descricao inerte hoje,
mas e o pre-armamento exato que um flip futuro de &pio + consumidor
transformaria em mux real sem tocar em nenhum no de audio -- e
passaria verde em todos os gates (pinmux-conflitos so bane
pinctrl-N, conflito de pino e &pio okay).  Idem GPIO de
speaker-enable/headset-detect/mic-bias/amp-enable fiado num override
de board: nenhum checker de audio nomeia essas propriedades.

Regras (comentarios removidos antes de medir; arquivo esperado
ausente/vazio = FAIL, nunca skip):
 1. mt6899-pinmux.dtsi existe, cita &pio e nao contem token de
    funcao de audio (i2s/etdm/tdm/dmic/audio/audiosys/headset/
    speaker/micbias/mic-bias/snd/aud_, substring, sem word-boundary -- token
    real e __FUNC_I2SIN0_BCK/__FUNC_DMIC_CLK) fora de comentario;
 2. todo bloco (definicao ou override &label) de afe, afe_clk,
    audio_sram, sound, snd_audio_dsp, rodin_mt6368_codec e
    aw882xx_amp nos DTS esperados: sem pinctrl-*, sem *-gpios/gpios
    e, se declarar status, status = "disabled" (outro = FAIL);
 3. cada label acima aparece ao menos uma vez (sumiu = FAIL);
 4. nenhuma propriedade GPIO de audio (speaker-*, headset-*,
    mic-bias-*, amp-enable-*, codec-*-gpios) em nenhum dos
    arquivos esperados, mesmo fora dos blocos do item 2;
 5. formas de override que a regex de bloco nao atribui a label
    sao FAIL: referencia por path &{/soc/...} em qualquer arquivo
    esperado (usar &label, que e medido no item 2 -- path p/ o no
    do afe armava status/pinctrl-0 invisivel) e
    /delete-property/ status; dentro de bloco de label (apagar o
    disabled habilita o no por omissao, sem status = "okay").

Uso: check-rodin-audio-pinmux-gpio.py [root] | --root <root>
(default: raiz do repo, dois niveis acima de scripts/).
Passar aqui nao autoriza playback, capture, mixer, flash, reboot
nem UFS.
"""
import re
import sys
from pathlib import Path

DTS = "arch/arm64/boot/dts/mediatek"
PINMUX = f"{DTS}/mt6899-pinmux.dtsi"
FILES = [PINMUX, f"{DTS}/mt6899.dtsi", f"{DTS}/mt6899-rodin.dts",
         f"{DTS}/mt6899-audio-codec-amp.dtsi"]
LABELS = ["afe", "afe_clk", "audio_sram", "sound", "snd_audio_dsp",
          "rodin_mt6368_codec", "aw882xx_amp"]
# Sem \b: os tokens reais do pinfunc sao PINMUX_GPIO159__FUNC_I2SIN0_BCK,
# __FUNC_DMIC_CLK, __FUNC_FMI2S_BCK e __FUNC_AUD_CLK_MOSI -- o "_" antes
# e o sufixo depois faziam \b(i2s|dmic)\b nunca casar (fail-open: grupo
# de pinmux de audio armado passava PASS).  Substring fail-closed;
# aud_ exige nao-letra antes p/ nao casar "baud_".
AUDIO_FN = re.compile(
    r"(i2s|etdm|tdm|dmic|audio|audiosys|headset|speaker|"
    r"micbias|mic-bias|snd|(?<![A-Za-z])aud_)", re.I)
AUDIO_GPIO = re.compile(
    r"\b(speaker|headset|mic-bias|micbias|amp-enable|codec-reset|"
    r"audio)[\w-]*-gpios\b", re.I)
PIN_PROP = re.compile(r"\b(pinctrl-[\w-]+|[\w-]*-gpios|gpios)\s*=", re.I)
PATH_REF = re.compile(r"&\s*\{")
DELETE_STATUS = re.compile(r"/delete-property/\s+status\s*;")


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    return re.sub(r"//[^\n]*", " ", text)


def blocks(text, label):
    """Yield brace-balanced bodies of `label:` defs and `&label {`."""
    out = []
    pat = re.compile(r"(?:^|[\s{;])(?:&\s*%s\s*|%s\s*:\s*[\w@.,+-]+\s*)\{"
                     % (label, label))
    for m in pat.finditer(text):
        depth, i = 1, m.end()
        while i < len(text) and depth:
            depth += {"{": 1, "}": -1}.get(text[i], 0)
            i += 1
        if depth:
            out.append(None)  # unbalanced: fail-closed marker
        else:
            out.append(text[m.end():i - 1])
    return out


def main(argv):
    root = Path(argv[1]) if len(argv) > 1 and argv[1] != "--root" else \
        Path(argv[2]) if len(argv) > 2 else \
        Path(__file__).resolve().parent.parent
    if len(argv) > 1 and argv[1] == "--root" and len(argv) < 3:
        print("FAIL: --root sem valor")
        return 1
    fails, texts = [], {}
    for rel in FILES:
        p = root / rel
        if not p.is_file() or not p.read_text(errors="replace").strip():
            fails.append(f"arquivo esperado ausente/vazio: {rel}")
        else:
            texts[rel] = strip_comments(p.read_text(errors="replace"))
    if PINMUX in texts:
        if "&pio" not in texts[PINMUX]:
            fails.append(f"{PINMUX}: &pio ausente (arquivo trocado?)")
        for m in AUDIO_FN.finditer(texts[PINMUX]):
            fails.append(f"{PINMUX}: funcao de audio no pinmux: "
                         f"{m.group(0)!r}")
    seen = {label: 0 for label in LABELS}
    for rel, text in texts.items():
        if PATH_REF.search(text):
            fails.append(f"{rel}: override por path &{{...}} nao "
                         f"atribuivel a label (usar &label medido)")
        for m in AUDIO_GPIO.finditer(text):
            fails.append(f"{rel}: GPIO de audio fiado: {m.group(0)!r}")
        for label in LABELS:
            for body in blocks(text, label):
                seen[label] += 1
                if body is None:
                    fails.append(f"{rel}: bloco &{label} desbalanceado")
                    continue
                # nested child nodes have own gates; only own props
                own = re.sub(r"[\w@.,+-]+\s*\{[^{}]*\}", " ", body)
                for m in PIN_PROP.finditer(own):
                    fails.append(f"{rel}: &{label} com {m.group(1)} "
                                 f"(pin/GPIO armado sem gate)")
                if DELETE_STATUS.search(own):
                    fails.append(f"{rel}: &{label} /delete-property/ "
                                 f"status (habilita por omissao)")
                for st in re.findall(r'status\s*=\s*"([^"]*)"', own):
                    if st != "disabled":
                        fails.append(f"{rel}: &{label} status={st!r} "
                                     f"!= disabled")
    for label, n in seen.items():
        if texts and n == 0:
            fails.append(f"label de audio sumiu dos DTS: {label}")
    if fails:
        print("FAIL check-rodin-audio-pinmux-gpio:")
        for f in sorted(set(fails)):
            print(f"  - {f}")
        return 1
    print("PASS check-rodin-audio-pinmux-gpio: sem pin/GPIO de audio "
          f"({sum(seen.values())} blocos, {len(texts)} arquivos)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
