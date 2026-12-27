#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Audio MT6899 compile-only wiring (lane noite-0621/03).

NAO-FLASHABLE, HW=0, zero playback/DL0/FS19xx.  The AFE, MT6368
codec and AW882xx amp skeletons must compile as explicit .o
targets in the mini-build overlay while CONFIG_SOUND/SND/SND_SOC
and their own symbols stay off: compiling proves the sources
build on the pinned 7.3 tree, it registers nothing, links
nothing into the Image and produces no .ko.  Without this
wiring the three sources were dead code no CI ever compiled
(they were not even in the LATENT list), so bit-rot was
invisible.  The MT6363 machine skeleton is deliberately NOT
wired here (not copied, not compiled) until its own lane;
its only mini-build mention is the checkpatch --strict
entry from noite-1109-c3 (style read, no compile/link),
pinned exactly-once below so any wiring mention fails.

Kconfig symbols are not injected: with SND off the mediatek
Kconfig is unreachable, so injection would be dead text.  The
defconfig/fragment not-set pins below are the fail-closed
record; flipping any of them fails here before fetch/build.
"""
import argparse
import re
import sys
from pathlib import Path

SRCS = (
    "sound/soc/mediatek/mt6899/mt6899-afe.c",
    "sound/soc/mediatek/mt6899/rodin-mt6368-codec.c",
    "sound/soc/mediatek/mt6899/rodin-aw882xx-amp.c",
)
HDRS = (
    "sound/soc/mediatek/mt6899/mt6899-afe.h",
    "sound/soc/mediatek/mt6899/rodin-mt6368-aw882xx.h",
)
OBJS = tuple(s[:-2] + ".o" for s in SRCS)
PROBES = ("mt6899_afe_probe", "rodin_mt6368_codec_probe",
          "rodin_aw882xx_amp_probe")
KOS = ("mt6899-afe.ko", "rodin-mt6368-codec.ko",
       "rodin-aw882xx-amp.ko")
SYMS = ("SND_SOC_MT6899_AFE", "SND_SOC_MT6368_CODEC_RODIN",
        "SND_SOC_AW882XX_AMP_RODIN")
# Machine MT6363: fora do compile-only de proposito (nem copia
# nem compila), mas o simbolo/.o vivem nos mesmos Kconfig/
# Makefile/fragmentos -- sem pin proprio, flip/select/obj extra
# ligavam a machine sem lane (provado verde no HEAD 45dabaf).
MACHINE = "SND_SOC_MT6899_MT6363_RODIN"
FILES = SRCS + HDRS + (
    "sound/soc/mediatek/mt6899/Makefile",
    "sound/soc/mediatek/mt6899/Kconfig",
    "sound/soc/mediatek/Kconfig.mt6899-afe",
    "sound/soc/mediatek/Makefile.mt6899-afe",
    "scripts/ci/mini-build.sh",
    "scripts/ci/inject_mt6899_overlay.py",
    "arch/arm64/configs/rodin_defconfig",
    "arch/arm64/configs/rodin-73-audio-mt6368-aw882xx.config",
    "arch/arm64/configs/rodin-73-sound-codec.config",
    "arch/arm64/configs/rodin-73-objetos-orfaos.config",
    "arch/arm64/configs/seed-off.config",
)


def check_texts(texts):
    """texts: {relpath: str}.  Returns list of failures."""
    fails = []

    def need(rel, needle, why):
        if texts.get(rel, "").count(needle) != 1:
            fails.append(f"{rel}: want exactly 1x {needle!r} ({why})")

    for rel in FILES:
        if not texts.get(rel, "").strip():
            fails.append(f"{rel}: missing or empty")
    if fails:
        return fails

    mini = "scripts/ci/mini-build.sh"
    inject = "scripts/ci/inject_mt6899_overlay.py"
    # Checker nao pode ser orfao: mini-build chama antes do fetch.
    need(mini, 'python3 "$ROOT/scripts/'
               'check-rodin-audio-compile-only.py" --root "$ROOT"',
         "checker orfao nao gateia")
    # Overlay copia fonte+header+Makefile dos 3 objetos.
    for rel in SRCS + HDRS + ("sound/soc/mediatek/mt6899/Makefile",):
        need(mini, rel + ("; do" if rel.endswith("Makefile")
                          else " \\"),
             "fonte fora do overlay cp")
    # MT6363 machine fora desta lane: nem copia nem compila.
    # Unica mencao legitima no mini-build: checkpatch --strict
    # (noite-1109-c3, o .c escapava do estilo; checkpatch le,
    # nao compila/linka).  Entrada exigida 1x (ratchet, como
    # os SRCS) e qualquer 2a ocorrencia (.c/.h) = wiring.
    for ext in ("c", "h"):
        need(mini, '"$ROOT/sound/soc/mediatek/mt6899/'
                   f'rodin-mt6899-mt6363.{ext}"',
             "machine fora do checkpatch")
        if texts[mini].count(f"rodin-mt6899-mt6363.{ext}") > 1:
            fails.append(f"mini-build: rodin-mt6899-mt6363.{ext} "
                         "wired sem lane propria (fora do "
                         "escopo 03; so checkpatch)")
    # .o da machine em OBJECTS e wildcard do subdir ligam/
    # copiam a machine sem o literal .c (verde no HEAD).
    if "rodin-mt6899-mt6363.o" in texts[mini]:
        fails.append("mini-build: rodin-mt6899-mt6363.o wired "
                     "sem lane propria (fora do escopo 03)")
    if re.search(r"mt6899/[\x22']?\*\.[co]\b", texts[mini]):
        fails.append("mini-build: wildcard mt6899/*.c|o copia "
                     "machine sem lane propria")
    # Objetos explicitos compile-only (simbolo off, single-target).
    for obj in OBJS:
        need(mini, "\t" + obj + "\n", "objeto fora de OBJECTS")
    # Pos-Image: compilar != linkar nem virar modulo.
    for probe in PROBES:
        need(mini, probe, "probe fora da guarda System.map")
    need(mini, 'echo "FAIL Image: audio $sym linkado '
               'com simbolo off"',
         "sem guarda System.map pos-Image")
    for ko in KOS:
        need(mini, ko, ".ko fora da guarda pos-Image")
    need(mini, 'echo "FAIL Image: $ko existe com simbolo off"',
         "sem guarda .ko pos-Image")
    # checkpatch --strict nas 3 fontes.
    for rel in SRCS:
        need(mini, f'"$ROOT/{rel}"', "fonte fora do checkpatch")
    # Inject: descida compile-only fail-closed com SOUND off.
    # Forma real pinada v7.3.11: Kbuild raiz obj-y += sound/
    # incondicional + sound/Makefile obj-$(CONFIG_SND) += soc/;
    # a forma assumida via CONFIG_SOUND no Makefile raiz nao
    # existe upstream e derrubou o ci-build 52094121968 (x0).
    for needle in (
            "def inject_audio_compile_only(tree):",
            "\n    inject_audio_compile_only(tree)\n",
            'kbuild = tree / "Kbuild"',
            r'r"^obj-y[ \t]+\+=[ \t]*sound/[ \t]*$"',
            r'r"^obj-\$\(CONFIG_SND\)[ \t]*\+="',
            'line = "obj-y += soc/mediatek/mt6899/ '
            '# rodin-audio-compile-only"'):
        need(inject, needle, "descida overlay audio ausente")
    if "CONFIG_SOUND) += sound/" in texts[inject]:
        fails.append("inject: forma obsoleta CONFIG_SOUND/sound "
                     "no Makefile raiz (pinada usa Kbuild obj-y)")
    # Makefile do subdir: obj- exato por simbolo, nada obj-y/m.
    mk = texts["sound/soc/mediatek/mt6899/Makefile"]
    for sym, obj in (("SND_SOC_MT6368_CODEC_RODIN",
                      "rodin-mt6368-codec.o"),
                     ("SND_SOC_AW882XX_AMP_RODIN",
                      "rodin-aw882xx-amp.o")):
        need("sound/soc/mediatek/mt6899/Makefile",
             f"obj-$(CONFIG_{sym}) += {obj}", "obj- codec/amp")
    need("sound/soc/mediatek/Makefile.mt6899-afe",
         "obj-$(CONFIG_SND_SOC_MT6899_AFE)\t+= mt6899/mt6899-afe.o",
         "obj- afe")
    need("sound/soc/mediatek/mt6899/Makefile",
         f"obj-$(CONFIG_{MACHINE}) += rodin-mt6899-mt6363.o",
         "obj- machine mt6363")
    for rel in ("sound/soc/mediatek/mt6899/Makefile",
                "sound/soc/mediatek/Makefile.mt6899-afe"):
        # Espaco inicial e atribuicao valida no make e
        # escapava do ^obj- (com $(obj-suffix) tambem do
        # count do .o): obj-y linkava verde no HEAD.
        if re.search(r"^ *(obj|lib|always|extra|subdir)-[ym]\b",
                     texts[rel], re.M):
            fails.append(f"{rel}: obj-y/m liga skeleton "
                         "sem prova/HW (compile-only != linkar)")
        # include indireto: obj-y mora noutro arquivo, fora
        # de FILES, e este checker nunca o le.
        if re.search(r"^\s*(-?include|sinclude)\b",
                     texts[rel], re.M):
            fails.append(f"{rel}: include proibido "
                         "(obj-y indireto sem espelho, HW=0)")
        if "obj-suffix" in texts[rel]:
            fails.append(f"{rel}: $(obj-suffix) proibido "
                         "(evade count do .o, HW=0)")
    # Cada .o exatamente 1x no seu Makefile: linha extra sob
    # outro simbolo ligaria sem flip do pin.
    for rel, obj in (("sound/soc/mediatek/Makefile.mt6899-afe",
                      "mt6899-afe.o"),
                     ("sound/soc/mediatek/mt6899/Makefile",
                      "rodin-mt6368-codec.o"),
                     ("sound/soc/mediatek/mt6899/Makefile",
                      "rodin-aw882xx-amp.o"),
                     ("sound/soc/mediatek/mt6899/Makefile",
                      "rodin-mt6899-mt6363.o")):
        if texts[rel].count(obj) != 1:
            fails.append(f"{rel}: {obj} x{texts[rel].count(obj)}, "
                         "want 1 (obj extra = link sem flip)")
    if "mt6899-afe.o" in mk:
        fails.append("Makefile mt6899: mt6899-afe.o duplicado "
                     "fora do fragmento AFE")
    # Kconfig: simbolo existe 1x, sem default que ligue sozinho.
    for rel, sym in (("sound/soc/mediatek/Kconfig.mt6899-afe",
                      "SND_SOC_MT6899_AFE"),
                     ("sound/soc/mediatek/mt6899/Kconfig",
                      "SND_SOC_MT6368_CODEC_RODIN"),
                     ("sound/soc/mediatek/mt6899/Kconfig",
                      "SND_SOC_AW882XX_AMP_RODIN"),
                     ("sound/soc/mediatek/mt6899/Kconfig",
                      MACHINE)):
        if len(re.findall(rf"^config {sym}$", texts[rel],
                          re.M)) != 1:
            fails.append(f"{rel}: config {sym} != 1x")
    for rel in ("sound/soc/mediatek/Kconfig.mt6899-afe",
                "sound/soc/mediatek/mt6899/Kconfig"):
        # default (y), def_bool y e def_tristate m ligam igual
        # sem flip; so "default y/m" era banido (verde no HEAD).
        if re.search(r"^\s*(default|def_bool|def_tristate)"
                     r"\s+\(?[ym]\b", texts[rel], re.M):
            fails.append(f"{rel}: default/def_bool/"
                         "def_tristate y/m proibido (HW=0)")
        # source indireto: select/default mora noutro
        # Kconfig, fora de FILES, nunca lido aqui.
        if re.search(r"^\s*(source|rsource|osource)\b",
                     texts[rel], re.M):
            fails.append(f"{rel}: source proibido "
                         "(select/default indireto, HW=0)")
        # select/imply ligam sem flip de pin/default.
        for sym in SYMS + (MACHINE,):
            if re.search(rf"^\s*(select|imply)\s+{sym}\b",
                         texts[rel], re.M):
                fails.append(f"{rel}: select/imply {sym} proibido "
                             "(liga sem flip, HW=0)")
    # Pins off: defconfig (SOUND/SND/SND_SOC + 3 simbolos) e
    # fragmentos espelho.  Flip ou pin apagado = FAIL pre-fetch.
    pins = {
        "arch/arm64/configs/rodin_defconfig":
            ("SOUND", "SND", "SND_SOC") + SYMS + (MACHINE,),
        "arch/arm64/configs/rodin-73-audio-mt6368-aw882xx.config":
            SYMS + (MACHINE,),
        "arch/arm64/configs/rodin-73-sound-codec.config":
            ("SOUND", "SND", "SND_SOC", "SND_SOC_MT6899_AFE"),
        "arch/arm64/configs/rodin-73-objetos-orfaos.config":
            ("SND_SOC_MT6899_AFE",),
        "arch/arm64/configs/seed-off.config":
            ("SOUND", "SND", "SND_SOC", "SND_SOC_MT6899_AFE",
             MACHINE),
    }
    # Matriz incompleta: fragmento sem pin de um simbolo
    # aceitava CONFIG_<sym>=y/m verde (SOUND no audio,
    # codec no sound-codec, amp no objetos-orfaos).  Pin
    # segue exigido onde existe; a atribuicao e banida
    # p/ a matriz inteira nos 5 arquivos.
    matriz = ("SOUND", "SND", "SND_SOC") + SYMS + (MACHINE,)
    for rel, syms in pins.items():
        for sym in matriz:
            if sym in syms:
                need(rel, f"# CONFIG_{sym} is not set",
                     "pin off ausente/flipado (sem flip, HW=0)")
            # Pin presente nao basta: atribuicao posterior no
            # mesmo arquivo vence (last-wins) e passava verde
            # p/ codec/amp/SOUND.  CONFIG_<sym>= e flip mesmo
            # com o pin intacto.
            if re.search(rf"^CONFIG_{sym}=", texts[rel], re.M):
                fails.append(f"{rel}: CONFIG_{sym}= presente "
                             "apesar do pin (last-wins, sem flip)")
    return fails


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    args = ap.parse_args(argv)
    root = Path(args.root)
    texts = {}
    for rel in FILES:
        f = root / rel
        texts[rel] = f.read_text(errors="strict") \
            if f.is_file() else ""
    fails = check_texts(texts)
    if fails:
        for fail in fails:
            print(f"FAIL audio-compile-only: {fail}",
                  file=sys.stderr)
        return 1
    print("audio-compile-only OK: afe/codec/amp wirados "
          "compile-only, SOUND/SND/SND_SOC off, HW=0")
    return 0


if __name__ == "__main__":
    sys.exit(main())
