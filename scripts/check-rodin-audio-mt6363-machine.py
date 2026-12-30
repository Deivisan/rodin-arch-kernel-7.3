#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Checker fail-closed: machine MT6899/MT6363 audio (lane 01-audio).

HW=0, NAO-FLASHABLE, zero playback.  Os checkers de audio
existentes nao leem este driver: o de AFE le so mt6899-afe.c/.h,
o de MT6368/AW882xx le so codec/amp, e o compile-only declara a
machine fora de proposito (so checkpatch, sem compilar).  Sem
este gate, o probe da machine podia ganhar retorno de sucesso,
aquisicao de clock/regulator/MMIO/IRQ, ou um compatible extra
reivindicando um no vizinho (AFE/sound/codec/amp), verde em
todos os gates.  Aqui: compatibles exatos, fatos exatos, unica
saida do probe e a decisao fail-closed do header, e nenhuma
superficie de hardware/ASoC fora de comentario.
dai-link/audio-routing sao fatos inspecionados (presenca =
tentativa de armar, -EPERM), nunca link registrado: o token
so pode aparecer nas contagens exatas pinadas abaixo.
Aceita --root na raiz do repo ou numa lane com tree/...
"""
import argparse
import re
import sys
from pathlib import Path

SOC = "sound/soc/mediatek/mt6899"
DRV = f"{SOC}/rodin-mt6899-mt6363.c"
HDR = f"{SOC}/rodin-mt6899-mt6363.h"
MK = f"{SOC}/Makefile"
KC = f"{SOC}/Kconfig"
SYMBOL = "SND_SOC_MT6899_MT6363_RODIN"
COMPATIBLES = ["mediatek,mt6899-mt6363-audio-rodin",
               "mediatek,mt6363-codec-rodin"]
# Aquisicao/registro/toque de hardware: probe so inspeciona
# existencia de propriedade e recusa.  devm_ cobre a familia
# inteira de aquisicao gerenciada.
FORBIDDEN = (
    "ioremap", "readl", "writel", "readq", "writeq", "ioread",
    "iowrite", "regmap", "clk_get", "clk_prepare", "clk_enable",
    "of_clk", "regulator_get", "regulator_enable", "devm_",
    "reset_control", "dma_request", "dmaengine", "request_irq",
    "request_threaded_irq", "platform_get_irq", "of_irq",
    "snd_soc_register", "snd_pcm", "snd_compress",
    "snd_card", "snd_soc_dai_link", "snd_soc_link",
    "audio-graph-card", "simple-audio-card", "gpiod", "gpio_",
    "pm_runtime", "of_platform_populate", "platform_get_resource",
    "i2c_transfer", "i2c_master", "extern", "##",
)
RETURN_ZERO = re.compile(
    r"return\s*\(?\s*-?\s*(?:0[xX][0-9a-fA-F]+|0[0-9]*|false)"
    r"\s*\)?\s*;")


def strip_comments(text):
    # Fase 2 do C: splice some linhas antes de tokenizar
    # (ret\<nl>urn vira return); sem isto o splice esconde token.
    text = text.replace("\\\r\n", "").replace("\\\n", "")
    # Ciente de string/char: "/*" literal nao abre comentario
    # (o strip ingenuo escondia clk_enable/return 0 entre duas
    # strings), e // dentro de string nao apaga o resto da linha.
    out, i, n = [], 0, len(text)
    while i < n:
        if text.startswith("/*", i):
            j = text.find("*/", i + 2)
            i = n if j < 0 else j + 2
            out.append(" ")
        elif text.startswith("//", i):
            j = text.find("\n", i)
            i = n if j < 0 else j
        elif text[i] in "\"'":
            quote, j = text[i], i + 1
            while j < n and text[j] != quote:
                j += 2 if text[j] == "\\" else 1
            out.append(text[i:j + 1])
            i = j + 1
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def check(root):
    base = root / "tree" if (root / "tree" / SOC).is_dir() else root
    fails = []
    texts = {}
    for rel in (DRV, HDR, MK, KC):
        p = base / rel
        if not p.is_file() or not p.read_text(errors="strict").strip():
            fails.append(f"{rel}: ausente ou vazio")
            texts[rel] = ""
        else:
            texts[rel] = p.read_text(errors="strict")
    if fails:
        return fails
    drv = strip_comments(texts[DRV])
    hdr = strip_comments(texts[HDR])

    for name, text in ((DRV, drv), (HDR, hdr)):
        for tok in FORBIDDEN:
            if tok in text:
                fails.append(f"{name}: superficie proibida {tok!r} "
                             "(probe so inspeciona e recusa, HW=0)")
        if RETURN_ZERO.search(text):
            fails.append(f"{name}: return 0 (sucesso) no probe/"
                         "politica fail-closed")

    # Macros/includes exatos: "#undef EOPNOTSUPP" +
    # "#define EOPNOTSUPP 0" mantem todos os literais pinados
    # (return -EOPNOTSUPP;) mas a decisao completa vira 0 e
    # may_register vira true.  Idem redefinir ENODEV/EPERM,
    # return ou a decisao, direto ou via header novo.  So o
    # include guard do header pode ser definido; nenhum
    # #undef, e a lista de #include e fechada.
    for name, text, want_inc, want_def in (
            (DRV, drv,
             ["<linux/module.h>", "<linux/of.h>",
              "<linux/platform_device.h>", "<linux/property.h>",
              '"rodin-mt6899-mt6363.h"'], []),
            (HDR, hdr,
             ["<linux/errno.h>", "<linux/types.h>", "<errno.h>",
              "<stdbool.h>", "<stddef.h>",
              '"rodin-mt6368-aw882xx.h"'],
             ["RODIN_MT6899_MT6363_H"])):
        incs = re.findall(r"^\s*#\s*include\s*(<[^>]+>|\"[^\"]+\")",
                          text, re.M)
        if incs != want_inc:
            fails.append(f"{name}: includes {incs} != {want_inc} "
                         "(header novo pode redefinir errno)")
        defs = re.findall(r"^\s*#\s*define\s+([A-Za-z_]\w*)",
                          text, re.M)
        if defs != want_def:
            fails.append(f"{name}: #define {defs} != {want_def} "
                         "(redefinicao de errno/return?)")
        if re.search(r"^\s*#\s*undef\b", text, re.M):
            fails.append(f"{name}: #undef proibido "
                         "(redefinicao de errno/return?)")

    # Compatibles exatos: um extra reivindica no vizinho sem
    # lane propria; um a menos apaga a recusa explicita.
    compats = re.findall(r'\.compatible\s*=\s*"([^"]+)"', drv)
    # Contar atribuicoes, nao so literais: compatible extra via
    # macro (#define X "..."; .compatible = X) nao aparece na
    # lista de literais, mas reivindica o no do mesmo jeito.
    if len(re.findall(r"\.compatible\s*=", drv)) != len(COMPATIBLES):
        fails.append(f"{DRV}: atribuicoes .compatible != "
                     f"{len(COMPATIBLES)} (extra via macro?)")
    if compats != COMPATIBLES:
        fails.append(f"{DRV}: compatibles {compats} != "
                     f"{COMPATIBLES} (claim exato, sem vizinho)")
    for want in ("module_platform_driver(rodin_audio_driver)",
                 "MODULE_DEVICE_TABLE(of, rodin_audio_of_match)",
                 'MODULE_LICENSE("GPL")'):
        if drv.count(want) != 1:
            fails.append(f"{DRV}: want exatamente 1x {want!r}")

    # Registro exato: apagar ".probe = rodin_audio_probe" (e o
    # static da funcao, p/ nao virar unused) mantinha todos os
    # pinos acima, mas platform core assume sucesso de driver
    # sem probe -- bind verde sem passar pela decisao.  Idem
    # entrada posicional {NULL, NULL, "vizinho"} na tabela ou
    # .id_table/.of_match_table trocado, que nao aparecem na
    # contagem de .compatible.  Blocos exatos (espaco colapsado)
    # + contagens fecham tabela/driver paralelos.
    flat = re.sub(r"\s+", " ", drv)
    for want in (
            "static const struct of_device_id "
            "rodin_audio_of_match[] = { { .compatible = "
            '"mediatek,mt6899-mt6363-audio-rodin" }, '
            '{ .compatible = "mediatek,mt6363-codec-rodin" }, '
            "{ } };",
            "static struct platform_driver rodin_audio_driver "
            "= { .probe = rodin_audio_probe, .driver = { "
            '.name = "rodin-mt6899-mt6363-audio", '
            ".of_match_table = rodin_audio_of_match, }, };"):
        if flat.count(want) != 1:
            fails.append(f"{DRV}: registro/tabela != exato "
                         f"({want[:48]}...; probe desligado, "
                         "claim posicional ou id_table?)")
    if drv.count("platform_driver") != 2 or \
            drv.count("of_device_id") != 1 or \
            len(re.findall(r"\brodin_audio_probe\b", drv)) != 2:
        fails.append(f"{DRV}: driver/tabela/probe paralelos "
                     "(platform_driver/of_device_id/probe "
                     "fora do registro exato)")

    # Fatos exatos: estado do no, provider, reg, clocks.  Sem o
    # guarda de no habilitado, no disabled/sem OF vira fato
    # completo; prop extra e superficie nova sem revisao.
    if drv.count("of_device_is_available(dev->of_node)") != 1:
        fails.append(f"{DRV}: guarda node_enabled "
                     "(of_device_is_available) != 1x")
    if drv.count('"mediatek,audio-provider"') != 1:
        fails.append(f"{DRV}: phandle mediatek,audio-provider != 1x")
    props = re.findall(
        r'device_property_present\(dev,\s*"([^"]+)"\)', drv)
    if props != ["reg", "clocks", "dai-link", "audio-routing"]:
        fails.append(f"{DRV}: props inspecionadas {props} != "
                     "['reg', 'clocks', 'dai-link', "
                     "'audio-routing']")
    # dai-link/audio-routing: so fato de arming (-EPERM no
    # header/gate), contagem exata p/ nao virar superficie
    # nova (struct snd_soc_dai_link ja e proibida acima).
    for name, text, want in (
            (DRV, drv, (('"dai-link"', 1), ('"audio-routing"', 1),
                        ("facts.has_dai_link", 3),
                        ("facts.has_audio_routing", 2))),
            (HDR, hdr, (("has_dai_link", 4),
                        ("has_audio_routing", 4)))):
        for tok, n in want:
            if text.count(tok) != n:
                fails.append(f"{name}: {tok!r} x{text.count(tok)}, "
                             f"want {n} (fato exato, HW=0)")
    if hdr.count('#include "rodin-mt6368-aw882xx.h"') != 1:
        fails.append(f"{HDR}: sem o gate compartilhado")
    if hdr.count("rodin_audio_machine_gate(") != 1:
        fails.append(f"{HDR}: machine_gate != 1x")
    if drv.count("rodin_audio_gate(") != 1:
        fails.append(f"{DRV}: gate de link != 1x")

    # Unica saida: a decisao do header, sem atalho de sucesso.
    if drv.count("ret = rodin_audio_probe_decision(&facts);") != 1:
        fails.append(f"{DRV}: probe fora da decisao fail-closed")
    # Unico return nao basta: "ret = 0; return ret;" sobrescreve
    # a decisao sem return 0 literal.  ret so pode ser atribuido
    # pela decisao, nunca reatribuido/incrementado depois.
    if len(re.findall(r"\bret\s*(?:[-+*/%&|^]?=(?!=)|\+\+|--)",
                      drv)) != 1:
        fails.append(f"{DRV}: ret reatribuido apos a decisao "
                     "(sobrescrita de sucesso)")
    # *(&ret) = 0 / ++ret sobrescrevem sem tocar a contagem
    # acima; endereco de ret nao tem uso legitimo no probe.
    if "&ret" in drv or re.search(r"(?:\+\+|--)\s*ret\b", drv):
        fails.append(f"{DRV}: ret via ponteiro/prefixo "
                     "(sobrescrita de sucesso)")
    # Fatos forcados (facts.node_enabled = true apos a guarda)
    # nao mudam props/compatibles; cada fato so e atribuido 1x,
    # pela inspecao.  Header nao atribui em facts->/part.
    for field in ("node_enabled", "has_provider", "has_reg",
                  "has_clocks", "has_dai_link", "has_audio_routing"):
        if len(re.findall(rf"\bfacts\.{field}\s*"
                          r"(?:[-+*/%&|^]?=(?!=)|\+\+|--)",
                          drv)) != 1:
            fails.append(f"{DRV}: facts.{field} atribuido != 1x "
                         "(fato forcado?)")
    if re.search(r"\b(?:facts|part)(?:->|\.)\w+\s*"
                 r"(?:[-+*/%&|^]?=(?!=)|\+\+|--)", hdr):
        fails.append(f"{HDR}: atribuicao em facts/part na "
                     "politica (fato forcado?)")
    if len(re.findall(r"\breturn\b", drv)) != 1 or \
            drv.count("return ret;") != 1:
        fails.append(f"{DRV}: probe deve ter um unico return, "
                     "o da decisao (return ret;)")

    # Politica: -ENODEV (NULL/desabilitado/incompleto),
    # -EPERM (dai-link/audio-routing = arming) e
    # -EOPNOTSUPP (completo, sem data path); nunca sucesso.
    # 3x -ENODEV: NULL, disabled e incompleto sao ifs separados
    # p/ o -EPERM de arming dominar o disabled (lane8 sens/audio).
    if hdr.count("return -ENODEV;") != 3:
        fails.append(f"{HDR}: return -ENODEV x"
                     f"{hdr.count('return -ENODEV;')}, want 3")
    if hdr.count("return -EPERM;") != 1:
        fails.append(f"{HDR}: return -EPERM x"
                     f"{hdr.count('return -EPERM;')}, want 1")
    if hdr.count("return -EOPNOTSUPP;") != 1:
        fails.append(f"{HDR}: return -EOPNOTSUPP x"
                     f"{hdr.count('return -EOPNOTSUPP;')}, want 1")
    if hdr.count("return rodin_audio_gate(op, &part);") != 1:
        fails.append(f"{HDR}: machine_gate fora do gate")
    if hdr.count("return rodin_audio_probe_decision(facts) == 0;") != 1:
        fails.append(f"{HDR}: may_register fora da decisao")
    # Allowlist total: qualquer return extra no header (return
    # 00, return false, return !1, return 1 - 1) e sucesso
    # disfarcado que contagem de -ENODEV/-EOPNOTSUPP nao ve.
    if len(re.findall(r"\breturn\b", hdr)) != 7:
        fails.append(f"{HDR}: returns no header != 7 "
                     "(3x -ENODEV, -EPERM, -EOPNOTSUPP, "
                     "gate, may_register)")

    mk = texts[MK]
    if mk.count("obj-$(CONFIG_SND_SOC_MT6899_MT6363_RODIN) "
                "+= rodin-mt6899-mt6363.o") != 1:
        fails.append(f"{MK}: obj- da machine != 1x exato")
    if mk.count("rodin-mt6899-mt6363.o") != 1:
        fails.append(f"{MK}: rodin-mt6899-mt6363.o x"
                     f"{mk.count('rodin-mt6899-mt6363.o')}, want 1")
    if re.search(r"^ *(obj|lib|always|extra|subdir)-[ym]\b",
                 mk, re.M):
        fails.append(f"{MK}: obj-y/m liga skeleton sem prova/HW")

    # Kconfig era invisivel aqui: default y ligava a machine
    # sem tocar driver/Makefile.  Bloco exato: um unico
    # "default n", sem select/imply/def_bool/def_tristate
    # (default extra depois do n tambem liga).
    m = re.search(rf"^config {SYMBOL}\n(.*?)(?=^config |\Z)",
                  texts[KC], re.S | re.M)
    if not m:
        fails.append(f"{KC}: sem bloco config {SYMBOL}")
    else:
        lines = [ln.strip() for ln in m.group(1).splitlines()]
        defaults = [ln for ln in lines if ln.startswith("default")]
        if defaults != ["default n"]:
            fails.append(f"{KC}: {SYMBOL} defaults {defaults} "
                         "!= ['default n']")
        for ln in lines:
            if re.match(r"(select|imply|def_bool|def_tristate)\b",
                        ln):
                fails.append(f"{KC}: {SYMBOL} com {ln!r} "
                             "(liga sem prova/HW)")
    return fails


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(Path(__file__).resolve()
                                          .parents[1]))
    args = ap.parse_args(argv)
    try:
        fails = check(Path(args.root))
    except Exception as exc:  # entrada ilegivel e falha
        print(f"FAIL: audio-mt6363-machine check error: {exc}",
              file=sys.stderr)
        return 1
    for f in fails:
        print(f"FAIL: {f}", file=sys.stderr)
    if fails:
        return 1
    print("OK: machine MT6899/MT6363 disabled, probe so recusa "
          "(-ENODEV/-EOPNOTSUPP), compatibles exatos, zero "
          "MMIO/clock/regulator/IRQ/ASoC")
    return 0


if __name__ == "__main__":
    sys.exit(main())
