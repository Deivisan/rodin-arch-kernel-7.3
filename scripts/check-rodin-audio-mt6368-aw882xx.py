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
    "i2c_smbus", "i2c_master", "devm_regulator", "regulator_get",
    "regulator_enable", "clk_get", "clk_prepare", "clk_enable",
    "of_clk", "reset_control", "dma_request", "dmaengine",
    "request_irq", "request_threaded_irq", "platform_get_irq",
    "of_irq", "gpiod", "gpio_", "ioremap", "readl", "writel",
    "readq", "writeq", "ioread", "iowrite", "devm_",
    "pm_runtime", "of_platform_populate", "platform_get_resource",
    "snd_pcm", "snd_compress", "snd_card", "snd_soc_dai",
    "dai_link", "dai-link", "DL0", "FS19", "extern", "##",
]
# Claim exato por driver: compatible extra reivindica o no
# vizinho (sound/AFE) sem lane propria, como na machine MT6363.
EXPECTED_COMPAT = {
    DRIVERS[0]: "mediatek,mt6368-codec-rodin",
    DRIVERS[1]: "awinic,aw882xx-rodin",
}
EXPECTED_PROPS = {
    DRIVERS[0]: ["reg", "vaud18-supply", "dai-link",
                 "audio-routing"],
    DRIVERS[1]: ["reg", "vbat-supply", "dai-link",
                 "audio-routing"],
}
EXPECTED_PROVIDER = {
    DRIVERS[0]: "mediatek,afe-provider",
    DRIVERS[1]: "mediatek,codec-provider",
}
# Registro exato por driver: sem pinar .probe, trocar o callback
# por cast de predicado bool do header (rodin_audio_may_playback
# retorna false=0) vira probe com sucesso sem tocar no corpo do
# probe conferido.  Pin de .probe/.of_match_table/.name/struct/
# module_*_driver + sequencia exata de campos atribuidos (sem
# .remove/.shutdown/callback extra) + proibicao de referenciar
# os predicados/enumeracao do header nos drivers.
EXPECTED_REGISTRATION = {
    DRIVERS[0]: {
        "probe_sig": "static int rodin_mt6368_codec_probe"
                     "(struct platform_device *pdev)",
        "probe": "rodin_mt6368_codec_probe",
        "match": "rodin_mt6368_codec_of_match",
        "struct": "static struct platform_driver "
                  "rodin_mt6368_codec_driver = {",
        "name": "rodin-mt6368-codec",
        "register": "module_platform_driver"
                    "(rodin_mt6368_codec_driver);",
    },
    DRIVERS[1]: {
        "probe_sig": "static int rodin_aw882xx_amp_probe"
                     "(struct i2c_client *client)",
        "probe": "rodin_aw882xx_amp_probe",
        "match": "rodin_aw882xx_amp_of_match",
        "struct": "static struct i2c_driver "
                  "rodin_aw882xx_amp_driver = {",
        "name": "rodin-aw882xx-amp",
        "register": "module_i2c_driver(rodin_aw882xx_amp_driver);",
    },
}
EXPECTED_FIELDS = ["part", "node_enabled", "has_provider",
                   "has_reg", "has_supply", "has_dai_link",
                   "has_audio_routing", "compatible", "probe",
                   "driver", "name", "of_match_table"]
FORBIDDEN_POLICY_REFS = ["may_playback", "may_register",
                         "rodin_audio_enum",
                         "platform_driver_register",
                         "i2c_add_driver", "driver_register"]
RETURN_ZERO = re.compile(
    r"return\s*\(?\s*-?\s*(?:0[xX][0-9a-fA-F]+|0[0-9]*|!1)"
    r"\s*\)?\s*;")
# Diretivas sao superficie de sequestro: um unico
# "#define rodin_audio_gate(op, facts) (0)" apos o include faz
# ret=0 e return ret; vira sucesso sem return 0 literal, sem
# tocar facts/compatible/props.  Allowlist exata de includes
# (header novo nao conferido traria a macro de fora) e de
# defines/condicionais do header; driver nao define nada.
EXPECTED_INCLUDES = {
    DRIVERS[0]: ["<linux/module.h>", "<linux/of.h>",
                 "<linux/platform_device.h>",
                 "<linux/property.h>",
                 '"rodin-mt6368-aw882xx.h"'],
    DRIVERS[1]: ["<linux/i2c.h>", "<linux/module.h>",
                 "<linux/of.h>", "<linux/property.h>",
                 '"rodin-mt6368-aw882xx.h"'],
    HEADER: ["<linux/array_size.h>", "<linux/errno.h>",
             "<linux/of.h>", "<linux/types.h>", "<errno.h>",
             "<stdbool.h>", "<stddef.h>"],
}
ALLOWED_HEADER_DEFINES = {
    "RODIN_MT6368_AW882XX_H",
    "ARRAY_SIZE(arr) (sizeof(arr) / sizeof((arr)[0]))",
    "RODIN_AUDIO_ENUM_COUNT ARRAY_SIZE(rodin_audio_enum_table)",
}


def check_directives(rel, code):
    """Erro se diretiva fora da allowlist, ou None."""
    includes = []
    for line in code.splitlines():
        m = re.match(r"\s*#\s*([A-Za-z_]+)\b\s*(.*)$", line)
        if not m:
            continue
        directive, rest = m.group(1), m.group(2).strip()
        if directive == "include":
            includes.append(rest)
        elif rel == HEADER and directive in (
                "ifndef", "ifdef", "else", "endif"):
            continue
        elif rel == HEADER and directive == "define" \
                and rest in ALLOWED_HEADER_DEFINES:
            continue
        else:
            return (f"{rel}: diretiva #{directive} fora da "
                    f"allowlist (macro sequestra a politica?): "
                    f"{line.strip()!r}")
    if includes != EXPECTED_INCLUDES[rel]:
        return (f"{rel}: includes {includes} != "
                f"{EXPECTED_INCLUDES[rel]}")
    return None


def strip_comments(text):
    # Fase 2 do C: splice some linhas antes de tokenizar
    # (ret\<nl>urn vira return); sem isto o splice esconde token.
    text = text.replace("\\\r\n", "").replace("\\\n", "")
    # Ciente de string/char: "/*" literal nao abre comentario
    # (o strip ingenuo escondia registro/return 0 entre duas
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


# Binding shape exato: substring ("const: disabled" presente) aceitava
# alargar o schema mantendo a string -- prop dai-link/vbat-supply nova,
# compatible extra (awinic,aw88261 real), required sem status (no sem
# status nasce okay) e example okay passavam.  Parse estrutural
# fail-closed (stdlib, sem depender de PyYAML no gate): chaves de topo
# em allowlist, properties == {compatible,status}, enum exato dos dois
# compatibles, status == const disabled, required exato, exemplos so
# disabled e sem token de armacao.  Descricao pode citar a trava.
BIND_TOP = ["$id", "$schema", "title", "maintainers", "description",
            "properties", "required", "unevaluatedProperties",
            "examples"]
BIND_COMPATS = ["mediatek,mt6368-codec-rodin", "awinic,aw882xx-rodin"]


def check_binding_shape(bind):
    """Erro se o binding codec/amp nao for exatamente o skeleton."""
    if "\t" in bind:
        return "binding com tab (fail-closed)"
    sections, order, cur = {}, [], None
    for line in bind.splitlines():
        if line.strip() in ("---", "...", "", "%YAML 1.2") or \
                line.startswith("#"):
            continue
        m = re.match(r"^([A-Za-z$][\w$-]*):(.*)$", line)
        if m:
            cur = m.group(1)
            if cur in sections:
                return f"binding: chave de topo duplicada {cur!r}"
            sections[cur] = [m.group(2).strip()]
            order.append(cur)
        elif cur is None:
            return "binding: conteudo antes da 1a chave (fail-closed)"
        else:
            sections[cur].append(line)
    if sorted(order) != sorted(BIND_TOP):
        return (f"binding: chaves {sorted(order)} != allowlist "
                f"{sorted(BIND_TOP)} (patternProperties/allOf/"
                "additionalProperties alargam o schema)")
    if not sections["$id"][0].endswith(
            "sound/rodin,mt6368-aw882xx.yaml#"):
        return "binding: $id nao nomeia rodin,mt6368-aw882xx.yaml"
    if sections["unevaluatedProperties"] != ["false"]:
        return "binding: unevaluatedProperties != false exato"
    required = [ln.strip()[2:].strip()
                for ln in sections["required"][1:]
                if ln.strip().startswith("- ")]
    if required != ["compatible", "status"] or \
            len(sections["required"]) != 3:
        return (f"binding: required {required} != "
                "['compatible', 'status'] (sem status nasce okay)")
    props, cur = {}, None
    for ln in sections["properties"][1:]:
        m = re.match(r"^  ([A-Za-z0-9_,.@+-]+):\s*$", ln)
        if m:
            cur = m.group(1)
            if cur in props:
                return f"binding: prop duplicada {cur!r}"
            props[cur] = []
        elif cur is None or not ln.startswith("    "):
            return "binding: properties nao parseavel (fail-closed)"
        else:
            props[cur].append(ln.strip())
    if sorted(props) != ["compatible", "status"]:
        return (f"binding: properties {sorted(props)} != "
                "['compatible', 'status'] (dai-link/supply/clock/"
                "reg novo arma superficie sem lane)")
    if props["status"] != ["const: disabled"]:
        return f"binding: status {props['status']} != const disabled"
    enum = [ln[2:].strip() for ln in props["compatible"]
            if ln.startswith("- ")]
    if props["compatible"][:1] != ["enum:"] or \
            enum != BIND_COMPATS or \
            len(props["compatible"]) != 1 + len(BIND_COMPATS):
        return (f"binding: compatible {props['compatible']} != "
                f"enum exato {BIND_COMPATS}")
    examples = "\n".join(sections["examples"][1:])
    if examples.count('status = "disabled"') != 2 or \
            'status = "okay"' in examples:
        return "binding: examples devem ser 2x disabled, 0 okay"
    for compat in BIND_COMPATS:
        if examples.count(f'compatible = "{compat}"') != 1:
            return f"binding: example sem compatible exato {compat}"
    for bad in ("dai-link", "audio-routing", "sound-dai", "-supply",
                "clocks", "reg =", "DL0", "FS19"):
        if bad in examples:
            return f"binding: example com token de armacao {bad!r}"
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

    # Header: allowlist total de returns (return (0)/00/!1 e
    # return extra sao sucesso disfarcado que presenca de
    # -ENODEV/-EOPNOTSUPP nao ve; token em comentario nao conta).
    header = strip_comments(read(HEADER))
    err = check_directives(HEADER, header)
    if err:
        return fail(err)
    if RETURN_ZERO.search(header):
        return fail("politica de probe com return 0 (sucesso)")
    for bad in FORBIDDEN_DRIVER:
        # dai-link/audio-routing sao fatos no header, nao link.
        if bad in ("dai_link", "dai-link", "DL0", "FS19"):
            continue
        if bad in header:
            return fail(f"header: proibido {bad}")
    # Pins conferidos no header @94d9543: 6o -ENODEV = default
    # fail-closed, 6o -EPERM = default com dai-link/routing,
    # false x2 + !!child = predicados; nenhum return 0.
    for token, want in (("return -ENODEV;", 6),
                        ("return -EPERM;", 6),
                        ("return -EOPNOTSUPP;", 2),
                        ("return NULL;", 1),
                        ("return &rodin_audio_enum_table[index];", 1),
                        ("return (int)RODIN_AUDIO_ENUM_COUNT;", 1),
                        ("return rodin_audio_part_decision(facts);", 1),
                        ("return rodin_audio_part_decision(facts)"
                         " == 0;", 1),
                        ("return !!child;", 1),
                        ("return false;", 2)):
        if header.count(token) != want:
            return fail(f"header: {token!r} x{header.count(token)},"
                        f" want {want} (politica exata, HW=0)")
    if len(re.findall(r"\breturn\b", header)) != 22:
        return fail("header: returns != 22 (sucesso disfarcado?)")
    if re.search(r"\bfacts(?:->|\.)\w+\s*"
                 r"(?:[-+*/%&|^]?=(?!=)|\+\+|--)", header):
        return fail("header: atribuicao em facts (fato forcado?)")

    for rel in DRIVERS:
        # comentarios podem citar a trava; codigo nao pode usar as APIs
        code = strip_comments(read(rel))
        err = check_directives(rel, code)
        if err:
            return fail(err)
        # Unica superficie dai permitida: fato has_dai_link +
        # inspecao de presenca da prop (recusa -EPERM no header).
        masked = code.replace("has_dai_link", "has_link_fact")
        masked = masked.replace(
            'device_property_present(dev, "dai-link")',
            "device_property_present(dev, PROP_LINK)")
        for bad in FORBIDDEN_DRIVER:
            if bad in masked:
                return fail(f"{rel}: proibido {bad}")
        if RETURN_ZERO.search(code):
            return fail(f"{rel}: return 0 no probe")
        if code.count("ret = rodin_audio_gate(RODIN_AUDIO_OP_PROBE, "
                      "&facts);") != 1:
            return fail(f"{rel}: probe fora da politica fail-closed")
        # Unica saida e a decisao: return extra, ret = 0 apos a
        # decisao e *(&ret) = 0 sobrescrevem sem return 0 literal.
        if len(re.findall(r"\breturn\b", code)) != 1 or \
                code.count("return ret;") != 1:
            return fail(f"{rel}: probe deve ter um unico return, "
                        "o da decisao (return ret;)")
        if len(re.findall(r"\bret\s*(?:[-+*/%&|^]?=(?!=)|\+\+|--)",
                          code)) != 1 or "&ret" in code or \
                re.search(r"(?:\+\+|--)\s*ret\b", code):
            return fail(f"{rel}: ret reatribuido apos a decisao "
                        "(sobrescrita de sucesso)")
        compats = re.findall(r'\.compatible\s*=\s*"([^"]+)"', code)
        if len(re.findall(r"\.compatible\s*=", code)) != 1 or \
                compats != [EXPECTED_COMPAT[rel]]:
            return fail(f"{rel}: compatibles {compats} != "
                        f"[{EXPECTED_COMPAT[rel]!r}] (claim exato)")
        reg = EXPECTED_REGISTRATION[rel]
        for bad in FORBIDDEN_POLICY_REFS:
            if bad in code:
                return fail(f"{rel}: referencia proibida {bad} "
                            "(predicado bool como probe = sucesso)")
        for token in (reg["probe_sig"], reg["struct"],
                      reg["register"],
                      f".probe = {reg['probe']},",
                      f".of_match_table = {reg['match']},",
                      f'.name = "{reg["name"]}",',
                      f"static const struct of_device_id "
                      f"{reg['match']}[] = {{",
                      f"MODULE_DEVICE_TABLE(of, {reg['match']});"):
            if code.count(token) != 1:
                return fail(f"{rel}: registro {token!r} "
                            f"x{code.count(token)}, want 1 exato")
        if len(re.findall(r"\.probe\s*=", code)) != 1 or \
                len(re.findall(r"\.of_match_table\s*=", code)) != 1 or \
                len(re.findall(r"\bmodule_\w+_driver\s*\(",
                               code)) != 1:
            return fail(f"{rel}: .probe/.of_match_table/registro "
                        "duplicado ou trocado (callback sequestrado?)")
        fields = re.findall(r"\.(\w+)\s*=(?!=)", code)
        if fields != EXPECTED_FIELDS:
            return fail(f"{rel}: campos atribuidos {fields} != "
                        f"{EXPECTED_FIELDS} (callback extra?)")
        if code.count("of_device_is_available(dev->of_node)") != 1:
            return fail(f"{rel}: guarda node_enabled != 1x")
        if code.count(f'"{EXPECTED_PROVIDER[rel]}"') != 1:
            return fail(f"{rel}: phandle provider != 1x exato")
        props = re.findall(
            r'device_property_present\(dev,\s*"([^"]+)"\)', code)
        if props != EXPECTED_PROPS[rel]:
            return fail(f"{rel}: props inspecionadas {props} != "
                        f"{EXPECTED_PROPS[rel]}")
        # Fatos forcados (facts.node_enabled = true) nao mudam
        # props/compatible; cada fato so e atribuido 1x.
        for field in ("node_enabled", "has_provider", "has_reg",
                      "has_supply", "has_dai_link",
                      "has_audio_routing"):
            if len(re.findall(rf"\bfacts\.{field}\s*"
                              r"(?:[-+*/%&|^]?=(?!=)|\+\+|--)",
                              code)) != 1:
                return fail(f"{rel}: facts.{field} atribuido "
                            "!= 1x (fato forcado?)")

    dtsi = read(DTSI)
    body = strip_comments(dtsi)
    err = check_dtsi_shape(body)
    if err:
        return fail(err)
    # Belt and braces: arming tokens anywhere, any spacing.
    squashed = re.sub(r"\s+", "", body)
    for bad in FORBIDDEN_DTSI:
        if bad in body or re.sub(r"\s+", "", bad) in squashed:
            return fail(f"dtsi: proibido {bad}")

    # Presenca de "default n" nao basta: default y extra (antes
    # ou depois) e select/def_bool ligam sem tocar o fragmento.
    kconfig = read(f"{SOC}/Kconfig")
    # select/imply de OUTRO bloco (ex.: config novo def_bool y
    # selecionando os dois) forca o simbolo apesar de default n
    # e do fragmento "is not set": varrer o Kconfig inteiro, nao
    # so o bloco do proprio simbolo.  Definicao duplicada idem.
    for sym in SYMBOLS:
        if re.search(rf"^\s*(?:select|imply)\s+{sym}(?![A-Z0-9_])", kconfig, re.M):
            return fail(f"Kconfig select/imply {sym} fora do "
                        "bloco (liga sem prova/HW)")
        if len(re.findall(rf"^config {sym}$", kconfig,
                          re.M)) != 1:
            return fail(f"Kconfig config {sym} duplicado/ausente")
    for sym in SYMBOLS:
        m = re.search(rf"^config {sym}\n(.*?)(?=^config |\Z)",
                      kconfig, re.S | re.M)
        if not m:
            return fail(f"Kconfig sem bloco config {sym}")
        lines = [ln.strip() for ln in m.group(1).splitlines()]
        defaults = [ln for ln in lines if ln.startswith("default")]
        if defaults != ["default n"]:
            return fail(f"Kconfig {sym} defaults {defaults} "
                        "!= ['default n']")
        for ln in lines:
            if re.match(r"(select|imply|def_bool|def_tristate)\b",
                        ln):
                return fail(f"Kconfig {sym} com {ln!r} "
                            "(liga sem prova/HW)")
    makefile = read(f"{SOC}/Makefile")
    for sym, obj in zip(SYMBOLS,
                        ["rodin-mt6368-codec.o", "rodin-aw882xx-amp.o"]):
        if makefile.count(f"obj-$(CONFIG_{sym}) += {obj}") != 1 or \
                makefile.count(obj) != 1:
            return fail(f"Makefile objeto {obj} != 1x exato")
    if re.search(r"^ *(obj|lib|always|extra|subdir)-[ym]\b",
                 makefile, re.M):
        return fail("Makefile obj-y/m liga skeleton sem prova/HW")

    frag = read(FRAG)
    for sym in SYMBOLS:
        if f"# CONFIG_{sym} is not set" not in frag:
            return fail(f"fragmento sem '# CONFIG_{sym} is not set'")
        if re.search(rf"^CONFIG_{sym}=[ym]", frag, re.M):
            return fail(f"fragmento liga CONFIG_{sym}")

    err = check_binding_shape(read(BIND))
    if err:
        return fail(err)

    print("OK: MT6368 codec + AW882xx amp disabled, zero "
          "dai-link/DL0/FS19xx/playback, probe sem sucesso")
    return 0


if __name__ == "__main__":
    sys.exit(main())
