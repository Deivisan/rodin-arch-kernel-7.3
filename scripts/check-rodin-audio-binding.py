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
    appears outside comments. Zero playback, zero DL0/FS19xx:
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
CONDITIONALS = [
    ({"mediatek,mt6899-sound", "mediatek,mt6899-audiosys",
      "mediatek,audio_sram", "mediatek,mtk-btcvsd-snd"}, "reg"),
    ({"mediatek,mt6899-sound", "mediatek,mtk-btcvsd-snd"},
     "interrupts"),
    ({"mediatek,mt6899-mt6368-sound"}, "mediatek,platform"),
]


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    return re.sub(r"//[^\n]*", " ", text)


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
    if not {"compatible", "status"} <= required:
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
                or child.get("additionalProperties") is not False
                or not {"compatible", "reg", "status"}
                <= set(child.get("required") or [])):
            fails.append("syscon child is not disabled-only/closed")
    # Conditional requirements per compatible.
    seen = []
    for entry in doc.get("allOf") or []:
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
    for want_enum, want_req in CONDITIONALS:
        if not any(enum == want_enum and want_req in req
                   for enum, req in seen):
            fails.append(f"missing conditional: {sorted(want_enum)} "
                         f"must require {want_req}")
    examples = doc.get("examples") or []
    if not examples:
        fails.append("binding has no example")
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


def check_dts(root, fails):
    dtsdir = root / "arch/arm64/boot/dts/mediatek"
    files = sorted(dtsdir.glob("mt6899*.dts")) + \
        sorted(dtsdir.glob("mt6899*.dtsi"))
    if not files:
        fails.append("no mt6899 DTS/DTSI found to cross-check")
        return
    joined = ""
    for f in files:
        joined += strip_comments(f.read_text()) + "\n"
    low = joined.lower()
    for tok in FORBIDDEN_TOKENS:
        if tok in low:
            fails.append(f"DTS carries forbidden token {tok!r} "
                         "outside comments (zero playback surface)")
    for label, compat in DTS_LABELS.items():
        if f'"{compat}"' not in joined:
            fails.append(f"DTS lost compatible {compat} ({label})")
        # Every definition/override of the label must be disabled:
        # scan each `label: name {` / `&label {` block's own status.
        blocks = re.findall(
            r"(?:\b" + label + r"\s*:\s*[A-Za-z0-9_,.@+-]+"
            r"|&" + label + r")\s*\{([^{}]*)\}", joined)
        if not blocks:
            fails.append(f"DTS label {label} not found")
        for body in blocks:
            statuses = re.findall(r'status\s*=\s*"([^"]*)"', body)
            # afe's block also captures its nested syscon child:
            # every status seen must be disabled, at least one.
            if not statuses or set(statuses) != {"disabled"}:
                fails.append(f"DTS {label} block status {statuses} "
                             "is not all-disabled")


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
