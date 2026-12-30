#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Audio binding check (onda 2/3): MT6899 audio stays disabled-only.

Companion to check-rodin-audio-afe-disabled.py (DTS/config surface)
and check-rodin-audio-afe-driver.py (probe refusal): neither of
them proves the six audio compatibles have a binding at all, and
until this lane Documentation/devicetree/bindings/ had no sound/
directory -- a future dtbs_check would silently skip every audio
node. This checker proves, fail-closed:

  * the binding exists, closes unknown properties, requires
    status, and only ever describes status = "disabled";
  * its compatible enum is exactly the six compatibles the DTS
    uses (no FS19xx amp, no extra codec/machine sneaks in);
  * no playback-arming property (dai-link, audio-routing, clocks,
    dmas, power-domains, pinctrl-*) is an allowed property;
  * the conditional requirements (reg / interrupts /
    mediatek,platform) are present per compatible;
  * the example is disabled and carries no forbidden token;
  * cross-check against the real DTS: every covered compatible
    found in mt6899*.dts/.dtsi is in the enum, every such node is
    disabled (SoC and board overrides), and no forbidden token
    appears outside comments. Quoted includes are followed
    recursively (an include outside the mt6899* glob, or one
    that cannot be found/scanned, is fail-closed), each audio
    node name may be opened exactly once (reopening/merging the
    node by name bypasses the label checks), and path-reference
    (&{/sound}), fragment/__overlay__ and /delete-node/ forms
    targeting an audio node are rejected. Zero playback,
    zero DL0/FS19xx:
    that path dropped the unit on 6.6 and stays forbidden until
    Deivison re-authorises it by name. HW=0, NAO-FLASHABLE.

Not the upstream dt_binding_check: meta-schemas and /schemas/*
are not vendored in this tree, so $ref targets are reported as a
named WARN, never hidden and never a silent pass.
"""
import argparse
import re
import sys
from pathlib import Path

import yaml

BINDING = ("Documentation/devicetree/bindings/sound/"
           "mediatek,mt6899-audio.yaml")
COMPATIBLES = {
    "mediatek,mt6899-sound",
    "mediatek,mt6899-audiosys",
    "mediatek,audio_sram",
    "mediatek,mtk-btcvsd-snd",
    "mediatek,mt6899-mt6368-sound",
    "mediatek,snd-audio-dsp",
}
ALLOWED_PROPS = {
    "compatible", "reg", "interrupts", "#address-cells",
    "#size-cells", "#clock-cells", "prefer-mode", "mode-size",
    "block-size", "mediatek,platform", "mediatek,ipm", "status",
}
# Properties that would arm a path that must stay off.
ARMING_PROPS = {
    "dai-link", "audio-routing", "clocks", "clock-names", "dmas",
    "dma-names", "power-domains", "pinctrl-0", "pinctrl-names",
    "resets", "iommus", "sound-dai", "cpu", "codec",
}
FORBIDDEN_TOKENS = ("dai-link", "dailink", "dl0", "fs19", "ipic",
                    "playback", "downlink", "audio-routing",
                    "simple-audio-card")
# label -> compatible that must appear disabled in the DTS.
DTS_LABELS = {
    "afe": "mediatek,mt6899-sound",
    "afe_clk": "mediatek,mt6899-audiosys",
    "audio_sram": "mediatek,audio_sram",
    "btcvsd_snd": "mediatek,mtk-btcvsd-snd",
    "sound": "mediatek,mt6899-mt6368-sound",
    "snd_audio_dsp": "mediatek,snd-audio-dsp",
}
# Forma DT exata (fail-closed): definicao de cada label tem nome,
# compatible (lista exata, sem string extra), conjunto exato de
# propriedades proprias e filhos exatos; override &label so pode
# repetir status. Prop/filho extra (ex. clocks=) arma caminho que
# deve ficar desligado e antes passava: so status era conferido.
EXACT_NODES = {
    "afe": ("mt6899-afe-pcm@11050000", ["mediatek,mt6899-sound"],
            {"compatible", "reg", "interrupts", "#address-cells",
             "#size-cells", "status"},
            {"afe_clk": "syscon@11050000"}),
    "afe_clk": ("syscon@11050000",
                ["mediatek,mt6899-audiosys", "syscon"],
                {"compatible", "reg", "#clock-cells", "status"}, {}),
    "audio_sram": ("audio-sram@11060000", ["mediatek,audio_sram"],
                   {"compatible", "reg", "prefer-mode", "mode-size",
                    "block-size", "status"}, {}),
    "btcvsd_snd": ("mtk-btcvsd-snd@18830000",
                   ["mediatek,mtk-btcvsd-snd"],
                   {"compatible", "reg", "interrupts", "status"}, {}),
    "sound": ("sound", ["mediatek,mt6899-mt6368-sound"],
              {"compatible", "mediatek,platform", "mediatek,ipm",
               "status"}, {}),
    "snd_audio_dsp": ("snd-audio-dsp", ["mediatek,snd-audio-dsp"],
                      {"compatible", "status"}, {}),
}
CONDITIONALS = [
    ({"mediatek,mt6899-sound", "mediatek,mt6899-audiosys",
      "mediatek,audio_sram", "mediatek,mtk-btcvsd-snd"}, "reg"),
    ({"mediatek,mt6899-sound", "mediatek,mtk-btcvsd-snd"},
     "interrupts"),
    ({"mediatek,mt6899-mt6368-sound"}, "mediatek,platform"),
]


def strip_comments(text):
    """Remove comments string-aware, after cpp line splices.

    A comment opener inside a string literal is not a comment:
    marker = "/*"; &sound { status = "okay"; }; marker = "*/";
    made the old regex strip the override between the strings
    while cpp/dtc saw live code (same for a "//" string hiding
    the rest of its line). A backslash-newline splice is
    deleted by cpp before tokenising, so &so\\<newline>und is
    really &sound and must be joined here too, or the &label
    checks never see the override. An unterminated block
    comment keeps the rest visible: fail-closed, never a
    silent strip of unscanned code.
    """
    text = re.sub(r"\\\r?\n", "", text)
    out, i, n = [], 0, len(text)
    while i < n:
        ch = text[i]
        if ch == '"':
            j = i + 1
            while j < n:
                if text[j] == "\\":
                    j += 2
                    continue
                j += 1
                if text[j - 1] == '"':
                    break
            out.append(text[i:j])
            i = j
        elif text.startswith("/*", i):
            end = text.find("*/", i + 2)
            if end == -1:
                out.append(text[i:])
                break
            out.append(" " + "\n" * text[i:end].count("\n"))
            i = end + 2
        elif text.startswith("//", i):
            end = text.find("\n", i)
            if end == -1:
                break
            out.append(" ")
            i = end
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def check_binding(root, fails, warns):
    path = root / BINDING
    if not path.is_file():
        fails.append(f"missing binding {BINDING}")
        return
    text = path.read_text()
    try:
        doc = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        fails.append(f"binding is not valid YAML: {exc}")
        return
    if not isinstance(doc, dict):
        fails.append("binding top level is not a mapping")
        return
    if not str(doc.get("$id", "")).endswith(
            "sound/mediatek,mt6899-audio.yaml#"):
        fails.append("binding $id does not name the sound binding")
    if "meta-schemas/core.yaml" not in str(doc.get("$schema", "")):
        fails.append("binding $schema is not the DT core meta-schema")
    # Forma forte (dt-binding fase A): allOf presente exige
    # unevaluatedProperties:false; additionalProperties fraco/true
    # nao fecha o schema.
    if (doc.get("unevaluatedProperties") is not False
            or doc.get("additionalProperties") is True):
        fails.append("binding is fail-open: unevaluatedProperties "
                     "is not false")
    required = set(doc.get("required") or [])
    if required != {"compatible", "status"}:
        fails.append(f"binding required {sorted(required)} lacks "
                     "compatible/status (a node without status "
                     "would born okay by DT semantics)")
    props = doc.get("properties") or {}
    if set(props) != ALLOWED_PROPS:
        fails.append(f"binding properties {sorted(props)} != "
                     f"allowed {sorted(ALLOWED_PROPS)}")
    armed = ARMING_PROPS & set(props)
    if armed:
        fails.append(f"binding allows arming properties {sorted(armed)}")
    # compatible: oneOf [enum dos seis, items audiosys+syscon] (o
    # fallback syscon do DT/example; enum sozinho rejeitava o par).
    oneof = (props.get("compatible") or {}).get("oneOf") or []
    compat = next((e.get("enum") for e in oneof
                   if isinstance(e, dict) and e.get("enum")), None)
    pair = next(([i.get("const") for i in e.get("items") or []]
                 for e in oneof
                 if isinstance(e, dict) and e.get("items")), None)
    if set(compat or []) != COMPATIBLES or len(compat or []) != 6:
        fails.append(f"compatible enum {compat} != the six DTS "
                     "audio compatibles (extra/missing compatible "
                     "is a new audio surface, fail-closed)")
    if pair != ["mediatek,mt6899-audiosys", "syscon"]:
        fails.append(f"compatible pair {pair} != audiosys+syscon")
    # Exactly those two oneOf branches, nothing else: a third
    # branch (e.g. another enum) would silently allow an extra
    # compatible, and extra keys beside oneOf are a new surface.
    if (set(props.get("compatible") or {}) != {"oneOf"}
            or len(oneof) != 2
            or sorted(tuple(sorted(e)) if isinstance(e, dict)
                      else () for e in oneof)
            != [("enum",), ("items",)]):
        fails.append("compatible schema is not exactly "
                     "oneOf[enum, items] (extra branch/key is "
                     "fail-closed)")
    status = props.get("status") or {}
    if status != {"const": "disabled"}:
        fails.append(f"status schema {status} is not const disabled")
    # Child syscon: the only patternProperty, itself disabled-only.
    patterns = doc.get("patternProperties") or {}
    if set(patterns) != {"^syscon@[0-9a-f]+$"}:
        fails.append(f"patternProperties {sorted(patterns)} != "
                     "only the afe_clk syscon child")
    else:
        child = patterns["^syscon@[0-9a-f]+$"]
        cprops = child.get("properties") or {}
        if (cprops.get("status") != {"const": "disabled"}
                or set(cprops.get("compatible") or {}) != {"items"}
                or set(cprops) != {"compatible", "reg",
                                   "#clock-cells", "status"}
                or [i.get("const") for i in
                    (cprops.get("compatible") or {}).get("items")
                    or []] != ["mediatek,mt6899-audiosys", "syscon"]
                or cprops.get("reg") != {"maxItems": 1}
                or cprops.get("#clock-cells") != {"const": 1}
                or child.get("additionalProperties") is not False
                or set(child.get("required") or [])
                != {"compatible", "reg", "status"}):
            fails.append("syscon child is not disabled-only/closed")
    # Conditional requirements per compatible. Exact allOf
    # shape, fail-closed: only if/then-required may appear. An
    # extra key such as then.properties evaluates the properties
    # it names, so clocks/dmas smuggled there would escape
    # unevaluatedProperties:false and arm a path while the
    # top-level allowed set above still looked clean; the same
    # holds for extra keys under if/properties/compatible/
    # contains.
    seen = []
    for entry in doc.get("allOf") or []:
        try:
            if_props = entry["if"]["properties"]
            contains = if_props["compatible"]["contains"]
            shape_ok = (
                isinstance(entry, dict)
                and set(entry) == {"if", "then"}
                and isinstance(entry["if"], dict)
                and set(entry["if"]) == {"properties"}
                and isinstance(if_props, dict)
                and set(if_props) == {"compatible"}
                and isinstance(if_props["compatible"], dict)
                and set(if_props["compatible"]) == {"contains"}
                and isinstance(contains, dict)
                and set(contains) in ({"enum"}, {"const"})
                and isinstance(entry["then"], dict)
                and set(entry["then"]) == {"required"})
        except (KeyError, TypeError, AttributeError):
            shape_ok = False
        if not shape_ok:
            fails.append(f"allOf entry {entry!r} is not exactly "
                         "if/then-required (extra key such as "
                         "then.properties can smuggle an arming "
                         "property past unevaluatedProperties:"
                         "false, fail-closed)")
            continue
        try:
            enum = set(entry["if"]["properties"]["compatible"]
                       ["contains"].get("enum")
                       or [entry["if"]["properties"]["compatible"]
                           ["contains"]["const"]])
            req = set(entry["then"]["required"])
        except (KeyError, TypeError, AttributeError):
            fails.append(f"unparsable allOf entry {entry!r}")
            continue
        seen.append((enum, req))
    if len(seen) != len(CONDITIONALS):
        fails.append(f"allOf has {len(seen)} entries, want exactly "
                     f"{len(CONDITIONALS)} (extra conditional is a "
                     "new surface, fail-closed)")
    for want_enum, want_req in CONDITIONALS:
        if not any(enum == want_enum and req == {want_req}
                   for enum, req in seen):
            fails.append(f"missing conditional: {sorted(want_enum)} "
                         f"must require {want_req}")
    examples = doc.get("examples") or []
    if len(examples) != 1:
        fails.append(f"binding has {len(examples)} examples, "
                     "want exactly 1 disabled example")
    for ex in examples:
        low = str(ex).lower()
        if 'status = "disabled"' not in low:
            fails.append("example is not disabled")
        if 'status = "okay"' in low:
            fails.append("example enables a node (okay)")
        for tok in FORBIDDEN_TOKENS:
            if tok in low:
                fails.append(f"example carries forbidden token {tok!r}")
    for ref in sorted(set(re.findall(r"\$ref:\s*(\S+)", text))):
        if ref.startswith("/schemas/"):
            warns.append(f"$ref {ref} (resolvido na fase B pelo "
                         "dt-binding-upstream; aqui so inventario)")


def _block_body(text, open_idx):
    """Body of the { at open_idx, string-aware brace matching."""
    depth, in_str, i = 0, False, open_idx
    while i < len(text):
        ch = text[i]
        if in_str:
            if ch == "\\":
                i += 2
                continue
            if ch == '"':
                in_str = False
        elif ch == '"':
            in_str = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[open_idx + 1:i], i
        i += 1
    return None, len(text)


def _own_shape(body):
    """(props list, children {label: name}, values) at depth 0 only.

    Statements ending in ';' are properties; 'label: name {..};'
    (label optional) are children. Anything else is returned as a
    pseudo-property so the exact-set check rejects it.
    """
    props, children, values = [], {}, {}
    i, n = 0, len(body)
    while i < n:
        while i < n and body[i].isspace():
            i += 1
        if i >= n:
            break
        brace, semi = body.find("{", i), body.find(";", i)
        if brace != -1 and (semi == -1 or brace < semi):
            header = body[i:brace].strip()
            _child_body, end = _block_body(body, brace)
            m = re.fullmatch(
                r"(?:([A-Za-z0-9_]+)\s*:\s*)?([A-Za-z0-9_,.@+-]+)",
                header)
            if m:
                children[m.group(1) or ""] = m.group(2)
            else:
                props.append(f"<child:{header}>")
            i = end + 1
            if i < n and body[i] == ";":
                i += 1
        elif semi != -1:
            stmt = body[i:semi].strip()
            name, eq, val = stmt.partition("=")
            name = name.strip()
            props.append(name)
            if eq:
                values[name] = val.strip()
            i = semi + 1
        else:
            props.append(f"<trailing:{body[i:].strip()}>")
            break
    return props, children, values


def _collect_dts(root, dtsdir, fails):
    """Seed mt6899*.dts/.dtsi plus every quoted include, recursively.

    The glob alone is fail-open: '#include "rodin-audio.dtsi"'
    (any name outside mt6899*) can carry '&sound { status =
    "okay"; };' unscanned. An include that cannot be resolved
    is likewise unscanned, so it fails closed. Angle includes
    are dt-bindings headers (macros only; a macro-expanded
    property name still fails the exact-shape check), except
    .dts/.dtsi ones, which must resolve under the DTS root.
    """
    seeds = sorted(dtsdir.glob("mt6899*.dts")) + \
        sorted(dtsdir.glob("mt6899*.dtsi"))
    texts, queue = {}, list(seeds)
    while queue:
        f = queue.pop(0)
        key = f.resolve()
        if key in texts:
            continue
        text = strip_comments(f.read_text())
        texts[key] = text
        for inc in re.findall(r'#include\s*"([^"]+)"', text) + \
                re.findall(r'/include/\s*"([^"]+)"', text):
            target = f.parent / inc
            if not target.is_file():
                fails.append(f"DTS include {inc!r} in {f.name} "
                             "not found, cannot scan it "
                             "(fail-closed)")
            elif target.resolve() not in texts:
                queue.append(target)
        for inc in re.findall(r"#include\s*<([^>]+)>", text):
            if not inc.endswith((".dts", ".dtsi")):
                continue
            target = root / "arch/arm64/boot/dts" / inc
            if not target.is_file():
                fails.append(f"DTS include <{inc}> in {f.name} "
                             "not found, cannot scan it "
                             "(fail-closed)")
            elif target.resolve() not in texts:
                queue.append(target)
    return seeds, texts


def check_dts(root, fails):
    dtsdir = root / "arch/arm64/boot/dts/mediatek"
    seeds, texts = _collect_dts(root, dtsdir, fails)
    if not seeds:
        fails.append("no mt6899 DTS/DTSI found to cross-check")
        return
    joined = "\n".join(texts.values())
    low = joined.lower()
    for tok in FORBIDDEN_TOKENS:
        if tok in low:
            fails.append(f"DTS carries forbidden token {tok!r} "
                         "outside comments (zero playback surface)")
    audio_names = {name for name, _c, _p, _ch
                   in EXACT_NODES.values()}
    # Path references bypass the &label checks entirely:
    # '&{/sound} { status = "okay"; };' (also /delete-node/
    # and phandle-by-path forms) must not target an audio node.
    for m in re.finditer(r"&\s*\{\s*([^}]*)\}", joined):
        segments = {s.strip() for s in m.group(1).split("/")}
        if audio_names & segments:
            fails.append(f"DTS path reference &{{{m.group(1)}}}"
                         " targets an audio node (fail-closed, "
                         "use the checked &label form)")
    # Overlay fragments and node deletion targeting audio are
    # likewise outside the label/override checks.
    if "__overlay__" in joined:
        for m in re.finditer(r"target(?:-path)?\s*=\s*([^;]+);",
                             joined):
            value = m.group(1)
            if (any(re.search(r"&" + label + r"\b", value)
                    for label in DTS_LABELS)
                    or audio_names & {s.strip(' "')
                                      for s in value.split("/")}):
                fails.append("DTS fragment/__overlay__ targets "
                             f"an audio node: {value.strip()!r} "
                             "(fail-closed)")
    for label in DTS_LABELS:
        if re.search(r"/delete-node/\s*&" + label + r"\b", joined):
            fails.append(f"DTS /delete-node/ &{label} removes a "
                         "checked audio node (fail-closed)")
    for label, compat in DTS_LABELS.items():
        # Exactly one occurrence of each compatible: the checks
        # below only inspect the labelled definition, so a second
        # unlabelled/renamed node carrying the same compatible
        # (e.g. sound@0 { status = "okay"; }) would otherwise
        # arm a duplicate audio node unscanned.
        occurrences = joined.count(f'"{compat}"')
        if occurrences != 1:
            fails.append(f"DTS compatible {compat} ({label}) "
                         f"appears {occurrences} times, want "
                         "exactly 1 (duplicate audio node is "
                         "fail-closed)")
        name, want_compat, want_props, want_children = \
            EXACT_NODES[label]
        defs = list(re.finditer(
            r"\b" + label + r"\s*:\s*([A-Za-z0-9_,.@+-]+)\s*\{",
            joined))
        if len(defs) != 1:
            fails.append(f"DTS {label} defined {len(defs)} times, "
                         "want exactly 1")
        # Reopening the node by name merges into it and can flip
        # status without any label/override the checks above
        # see: '/ { sound { status = "okay"; }; };'. The exact
        # node name may therefore be opened exactly once (the
        # labelled definition; '&label {' overrides are checked
        # separately below and do not count here).
        opens = re.findall(r"(?<![\w&.-])" + re.escape(name)
                           + r"\s*\{", joined)
        if len(opens) != 1:
            fails.append(f"DTS {label} node {name!r} opened "
                         f"{len(opens)} times, want exactly 1 "
                         "(reopen/merge by name is fail-closed)")
        if re.search(r"/delete-node/\s*" + re.escape(name)
                     + r"\s*;", joined):
            fails.append(f"DTS /delete-node/ {name} removes a "
                         "checked audio node (fail-closed)")
        for m in defs:
            body, _end = _block_body(joined, m.end() - 1)
            if body is None or m.group(1) != name:
                fails.append(f"DTS {label} node {m.group(1)!r} "
                             f"!= exact {name!r}")
                continue
            props, children, values = _own_shape(body)
            if sorted(props) != sorted(want_props):
                fails.append(f"DTS {label} properties "
                             f"{sorted(props)} != exact "
                             f"{sorted(want_props)} (extra/missing/"
                             "duplicate property is fail-closed)")
            if children != want_children:
                fails.append(f"DTS {label} children {children} != "
                             f"exact {want_children}")
            got_compat = re.findall(
                r'"([^"]*)"', values.get("compatible", ""))
            if got_compat != want_compat:
                fails.append(f"DTS {label} compatible "
                             f"{got_compat} != exact {want_compat}")
            if values.get("status") != '"disabled"':
                fails.append(f"DTS {label} status "
                             f"{values.get('status')!r} is not "
                             'exactly "disabled"')
        # Overrides may only repeat the exact disabled status:
        # no extra property, no child, nothing that arms a path.
        for m in re.finditer(r"&" + label + r"\s*\{", joined):
            body, _end = _block_body(joined, m.end() - 1)
            if body is None:
                fails.append(f"DTS &{label} override unparsable")
                continue
            props, children, values = _own_shape(body)
            if (props != ["status"] or children
                    or values.get("status") != '"disabled"'):
                fails.append(f"DTS &{label} override props={props} "
                             f"children={children} status="
                             f"{values.get('status')!r} is not "
                             "exactly status=disabled only")


def check(root):
    fails, warns = [], []
    check_binding(root, fails, warns)
    check_dts(root, fails)
    return fails, warns


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    args = ap.parse_args(argv)
    fails, warns = check(Path(args.root))
    for w in warns:
        print(f"WARN: {w}")
    for f in fails:
        print(f"FAIL: {f}", file=sys.stderr)
    if fails:
        return 1
    print("PASS: audio binding disabled-only, 6 compatibles, "
          "zero dai-link/DL0/FS19xx, DTS nodes disabled")
    return 0


if __name__ == "__main__":
    sys.exit(main())
