#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Audio MT6899 machine gate (lane01 coord4 rodada2).

NAO-FLASHABLE, HW=0, zero playback.  The MT6363 machine skeleton
was checkpatch-only (never compiled), had no binding for its two
compatibles and no playback/DAPM/power gate surface.  This checker
pins the fail-closed gate that the codec/amp probes (already
compile-only objects in mini-build OBJECTS) and the machine probe
call: enumeration is pure counting, every playback/capture/amp
path is -EPERM and every DAPM/power/clock/regulator/link path is
-EOPNOTSUPP/-ENODEV by construction, with no success return.
"""
import argparse
import re
import sys
from pathlib import Path

GATE_H = "sound/soc/mediatek/mt6899/rodin-mt6368-aw882xx.h"
MACH_H = "sound/soc/mediatek/mt6899/rodin-mt6899-mt6363.h"
CODEC_C = "sound/soc/mediatek/mt6899/rodin-mt6368-codec.c"
AMP_C = "sound/soc/mediatek/mt6899/rodin-aw882xx-amp.c"
MACH_C = "sound/soc/mediatek/mt6899/rodin-mt6899-mt6363.c"
BINDING = ("Documentation/devicetree/bindings/sound/"
           "mediatek,mt6899-mt6363-audio-rodin.yaml")
FRAG = "arch/arm64/configs/rodin-73-audio-machine-gate.config"
FILES = (GATE_H, MACH_H, CODEC_C, AMP_C, MACH_C, BINDING, FRAG,
         "sound/soc/mediatek/mt6899/Kconfig",
         "sound/soc/mediatek/mt6899/Makefile",
         "scripts/ci/mini-build.sh")
# Compatibles already in HEAD 7ad134b; inventing one is a failure.
COMPATS = ("mediatek,mt6899-sound", "mediatek,mt6368-codec-rodin",
           "awinic,aw882xx-rodin",
           "mediatek,mt6899-mt6363-audio-rodin",
           "mediatek,mt6363-codec-rodin")
FORBIDDEN = ("snd_soc_register", "devm_snd", "snd_pcm_new",
             "devm_ioremap", "ioremap(", "clk_prepare_enable",
             "clk_enable(", "regulator_enable", "i2c_transfer",
             "i2c_smbus", "regmap_write", "regmap_read",
             "gpiod_set_value", "gpio_set_value", "request_irq",
             "dma_request", "of_platform_populate")
PINS = ("SOUND", "SND", "SND_SOC", "SND_SOC_MT6899_AFE",
        "SND_SOC_MT6368_CODEC_RODIN", "SND_SOC_AW882XX_AMP_RODIN",
        "SND_SOC_MT6899_MT6363_RODIN")


def check_texts(texts):
    fails = []

    def need(rel, needle, why):
        if texts.get(rel, "").count(needle) < 1:
            fails.append(f"{rel}: missing {needle!r} ({why})")

    def forbid(rel, needle, why):
        if needle in texts.get(rel, ""):
            fails.append(f"{rel}: forbidden {needle!r} ({why})")

    for rel in FILES:
        if not texts.get(rel, "").strip():
            fails.append(f"{rel}: missing or empty")
    if fails:
        return fails

    # Gate header: enumeration table = exactly the HEAD compatibles.
    for compat in COMPATS:
        if texts[GATE_H].count(f'"{compat}"') != 1:
            fails.append(f"{GATE_H}: compatible {compat} != 1x")
    # Every enum entry (AW882xx included) is may_playback=false,
    # may_power=false; a true flip credits no cell and must die
    # here, not only in the host test.
    # Substring count alone is bypassable: "!false, false" and
    # "false, false|1" both contain it while arming may-*.  Pin
    # the exact entry tail, the entry count and forbid negated
    # false / designated-initializer overrides.
    if len(re.findall(r"(?<![!\w])false, false \}",
                      texts[GATE_H])) != len(COMPATS):
        fails.append(f"{GATE_H}: enum may_playback/may_power != "
                     "false,false em todas as entradas")
    if texts[GATE_H].count("{ RODIN_AUDIO_PART_") != len(COMPATS):
        fails.append(f"{GATE_H}: enum != {len(COMPATS)} entradas "
                     "(entrada extra arma may-* sem compatible)")
    if re.search(r"\btrue\b|!\s*false\b", texts[GATE_H]):
        fails.append(f"{GATE_H}: true/!false = may-* aberto (HW=0)")
    for bad in (".may_playback", ".may_power",
                "->may_playback", "->may_power"):
        forbid(GATE_H, bad, "override may-* fora da tabela enum")
    for needle in ("rodin_audio_gate(", "rodin_audio_enumerate(",
                   "RODIN_AUDIO_OP_PLAYBACK",
                   "RODIN_AUDIO_OP_CAPTURE",
                   "RODIN_AUDIO_OP_DAPM_POWER",
                   "RODIN_AUDIO_OP_AMP_ENABLE",
                   "RODIN_AUDIO_OP_LINK_REGISTER",
                   "return -EPERM;", "return -EOPNOTSUPP;",
                   "has_dai_link", "has_audio_routing"):
        need(GATE_H, needle, "gate surface incompleta")
    # No success path anywhere in the two policy headers.
    for rel in (GATE_H, MACH_H):
        if re.search(r"return\s+0\s*;", texts[rel]):
            fails.append(f"{rel}: return 0 = success path (HW=0)")
        if re.search(r"return\s+true\s*;", texts[rel]):
            fails.append(f"{rel}: return true = may-* aberto")
    # Allowlist exata de returns (headers + probes): a regex
    # return 0/true acima e furavel com sucesso disfarcado
    # (-0, (0), 0x0, !1, 1-1) no case PLAYBACK do gate, com o
    # -EPERM de outro ponto satisfazendo o need() -- provado
    # por mutante.  Qualquer return fora da lista conhecida
    # falha fechado, inclusive return; pelado.
    allowed_returns = {
        GATE_H: {"!!child", "&rodin_audio_enum_table[index]",
                 "(int)RODIN_AUDIO_ENUM_COUNT", "-ENODEV",
                 "-EOPNOTSUPP", "-EPERM", "NULL", "false",
                 "rodin_audio_part_decision(facts)",
                 "rodin_audio_part_decision(facts) == 0"},
        MACH_H: {"-ENODEV", "-EOPNOTSUPP", "-EPERM",
                 "rodin_audio_gate(op, &part)",
                 "rodin_audio_probe_decision(facts) == 0"},
        CODEC_C: {"ret"}, AMP_C: {"ret"}, MACH_C: {"ret"},
    }
    for rel, allowed in allowed_returns.items():
        if re.search(r"\breturn\s*;", texts[rel]):
            fails.append(f"{rel}: return; pelado fora da "
                         "allowlist fail-closed (HW=0)")
        for expr in re.findall(r"\breturn\s+([^;]+);", texts[rel]):
            norm = " ".join(expr.split())
            if norm not in allowed:
                fails.append(f"{rel}: return {norm!r} fora da "
                             "allowlist fail-closed (HW=0)")
    need(MACH_H, "rodin_audio_machine_gate(", "machine sem gate")
    need(MACH_H, '#include "rodin-mt6368-aw882xx.h"',
         "machine nao usa o gate compilado via codec/amp")

    # Every probe calls the gate; none registers/touches hardware.
    for rel in (CODEC_C, AMP_C, MACH_C):
        need(rel, "rodin_audio_gate(", "probe nao chama o gate")
        need(rel, '"dai-link"', "probe nao enumera dai-link")
        for bad in FORBIDDEN:
            forbid(rel, bad, "caminho de HW/playback no skeleton")
    for rel in (GATE_H, MACH_H):
        for bad in FORBIDDEN:
            forbid(rel, bad, "caminho de HW/playback no gate")
    need(MACH_C, "rodin_audio_enumerate(", "machine nao enumera")
    need(MACH_C, "RODIN_AUDIO_OP_PLAYBACK", "machine sem playback gate")
    need(MACH_C, "RODIN_AUDIO_OP_DAPM_POWER", "machine sem dapm gate")

    # Binding: disabled-only, only the two machine compatibles.
    for compat in COMPATS[3:]:
        need(BINDING, f"- {compat}", "binding sem compatible da machine")
    for compat in COMPATS[:3]:
        forbid(BINDING, compat, "binding invade compatible de outra parte")
    need(BINDING, "const: disabled", "binding sem status disabled-only")
    need(BINDING, "unevaluatedProperties: false",
         "binding aceita propriedade que arma playback")
    for prop in ("dai-link", "audio-routing", "clocks", "dmas",
                 "power-domains", "pinctrl-0", "sound-dai"):
        if re.search(rf"^  {re.escape(prop)}:", texts[BINDING], re.M):
            fails.append(f"{BINDING}: propriedade {prop} arma caminho")

    # Fragment compile-only: every symbol pinned off, no assignment.
    for sym in PINS:
        need(FRAG, f"# CONFIG_{sym} is not set", "pin off ausente")
        if re.search(rf"^CONFIG_{sym}=", texts[FRAG], re.M):
            fails.append(f"{FRAG}: CONFIG_{sym}= flip (sem flip)")

    # Kconfig/Makefile machine: default n, obj- exato, nada obj-y/m.
    kcfg = "sound/soc/mediatek/mt6899/Kconfig"
    if len(re.findall(r"^config SND_SOC_MT6899_MT6363_RODIN$",
                      texts[kcfg], re.M)) != 1:
        fails.append(f"{kcfg}: config machine != 1x")
    if re.search(r"^\s*(default|def_bool|def_tristate)\s+\(?[ym]\b",
                 texts[kcfg], re.M):
        fails.append(f"{kcfg}: default y/m liga skeleton")
    mk = "sound/soc/mediatek/mt6899/Makefile"
    need(mk, "obj-$(CONFIG_SND_SOC_MT6899_MT6363_RODIN) += "
             "rodin-mt6899-mt6363.o", "obj- machine ausente")
    if re.search(r"^ *(obj|lib|always)-[ym]\b", texts[mk], re.M):
        fails.append(f"{mk}: obj-y/m linka skeleton sem prova")

    # Compile proof today rides codec/amp OBJECTS (gate header is
    # included by both); machine stays checkpatch-only until the
    # mini-build owner wires its .o (rodada1 file, not this lane).
    mini = "scripts/ci/mini-build.sh"
    for obj in ("rodin-mt6368-codec.o", "rodin-aw882xx-amp.o"):
        need(mini, f"\tsound/soc/mediatek/mt6899/{obj}\n",
             "objeto compile-only fora de OBJECTS")
    for ext in ("c", "h"):
        need(mini, '"$ROOT/sound/soc/mediatek/mt6899/'
                   f'rodin-mt6899-mt6363.{ext}"',
             "machine fora do checkpatch")
    return fails


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    args = ap.parse_args(argv)
    root = Path(args.root)
    texts = {}
    for rel in FILES:
        f = root / rel
        texts[rel] = f.read_text(errors="strict") if f.is_file() else ""
    fails = check_texts(texts)
    if fails:
        for fail in fails:
            print(f"FAIL audio-machine-gate: {fail}", file=sys.stderr)
        return 1
    print("audio-machine-gate OK: enumeracao pura, playback/amp "
          "-EPERM, dapm/power/link -EOPNOTSUPP, HW=0")
    return 0


if __name__ == "__main__":
    sys.exit(main())
