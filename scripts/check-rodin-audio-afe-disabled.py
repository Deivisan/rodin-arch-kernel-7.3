#!/usr/bin/env python3
# Fail closed: MT6899 audio (AFE) stays fully off in the rodin DTS.
# NAO-FLASHABLE, HW=0 -- ZERO DL0/FS19xx playback: that path dropped
# the unit on 6.6 and stays forbidden until Deivison re-authorises it
# by name.  Passing this check authorises no playback, capture, mixer
# write, flash, reboot or UFS access.
#
# Source-level companion to check-rodin-audio-afe-disabled.sh (which
# checks the compiled DTB): the DTB check alone cannot see a dai-link
# or clock consumer that a future flip would arm, and counting
# status="okay" nodes cannot tell uart0 from a swapped-in afe.
#
# Usage: check-rodin-audio-afe-disabled.py [--root <repo-root>]
# Missing/empty files, duplicate/missing nodes or guarded
# compatibles (a clone node under a fresh label/name binds the
# same driver), any status other
# than "disabled", any extra property/child/reference, any
# forbidden token outside comments, any include escaping the
# scanned mt6899 set, any plain/relabeled node merge or
# /delete-*/, and any preprocessor evasion (line splice forming
# a hidden token, ## token pasting, non-allowlisted #define)
# are failures, never skips.
import argparse
import re
import sys
from pathlib import Path

# label -> (node name, compatible, allowed properties)
NODES = {
    "afe_clk": ("syscon@11050000", '"mediatek,mt6899-audiosys", "syscon"',
                {"compatible", "reg", "#clock-cells", "status"}),
    "afe": ("mt6899-afe-pcm@11050000", "mediatek,mt6899-sound",
            {"compatible", "reg", "interrupts", "#address-cells",
             "#size-cells", "status"}),
    "audio_sram": ("audio-sram@11060000", "mediatek,audio_sram",
                   {"compatible", "reg", "prefer-mode", "mode-size",
                    "block-size", "status"}),
    "btcvsd_snd": ("mtk-btcvsd-snd@18830000", "mediatek,mtk-btcvsd-snd",
                   {"compatible", "reg", "interrupts", "status"}),
    # mediatek,ipm=<1> is vendor-verbatim and inert while disabled;
    # it is NOT an IPIC node/property, which must stay absent.
    "sound": ("sound", "mediatek,mt6899-mt6368-sound",
              {"compatible", "mediatek,platform", "mediatek,ipm",
               "status"}),
    "snd_audio_dsp": ("snd-audio-dsp", "mediatek,snd-audio-dsp",
                      {"compatible", "status"}),
}
# Zero playback surface anywhere in the DTS (outside comments).
FORBIDDEN = ("dai-link", "dailink", "dl0", "fs19", "ipic",
             "playback", "downlink", "audio-routing",
             "simple-audio-card")
# No MT6899/MT6368 audio driver may be built in or modular yet:
# there is no provider, and a driver binding a disabled node is
# one status flip away from the forbidden playback path.
# Pin explicito obrigatorio: ausencia nao e fail-closed -- um
# "default y/m" ou select futuro no fragmento Kconfig ligaria o
# driver sem tocar no defconfig, e o roundtrip do mini-build so
# confere linhas presentes. Remover o pin tem que derrubar aqui.
REQUIRED_OFF = "# CONFIG_SND_SOC_MT6899_AFE is not set"
BAD_CONFIG = re.compile(
    r"^CONFIG_[A-Z0-9_]*(MT6899[A-Z0-9_]*(SND|AUDIO|AFE)"
    r"|(SND|AUDIO)[A-Z0-9_]*MT6899|FS19|BTCVSD|SND_AUDIO_DSP"
    r"|MT6368[A-Z0-9_]*SND|SND[A-Z0-9_]*MT6368)[A-Z0-9_]*=[ym]$")
# Foreign machine/codec families are not rodin parts either: the
# seed shipped 51 of them =m/=y and BAD_CONFIG matched none.
# SND_SOC_USB stays out (separate USB-audio front).
BAD_FOREIGN = re.compile(
    r"^CONFIG_SND_(SOC_(FSL_|MT8183|MT8188|MT8192|MT8195|MT8365"
    r"|XILINX_|SOF_|AK46|DA7213|ES[0-9]|GTM601|MAX98090|MSM8916"
    r"|RT56|SIMPLE_|TAS[0-9]|TLV320|WCD|WM[0-9]|WSA88|NAU8822)"
    r"|SIMPLE_CARD|AUDIO_GRAPH_CARD)[A-Z0-9_]*=[ym]$")


# The only #defines in the mt6899 DTS set are numeric IRQ
# constants.  Any other #define can alias a guarded label
# (#define AFE_LABEL afe, then &AFE_LABEL { status="okay"; };)
# or a forbidden token, invisible to every textual check below
# while cpp expands it before dtc.  Allowlist, fail closed.
ALLOWED_DEFINE = re.compile(
    r"#[ \t]*define[ \t]+"
    r"(?:GIC_SPI|GIC_PPI|IRQ_TYPE_LEVEL_HIGH)[ \t]+[0-9]+[ \t]*")


def strip_comments(text):
    # cpp phase 2 runs before comment/token processing: a
    # backslash-newline splice is deleted everywhere, so
    # "&a\<newline>fe { status = \"okay\"; };" is an &afe flip
    # to cpp/dtc but matched no &label regex here.  Normalise
    # splices first (also makes a spliced // comment continue,
    # exactly as cpp sees it) so all checks see the real tokens.
    text = re.sub(r"\\[ \t]*\r?\n", "", text)
    # String-aware: a "/*" inside a string literal is not a comment
    # to cpp/dtc, so a naive regex strip would hide real code after
    # it (e.g. an &afe status flip) from every check below.
    out, i, in_str = [], 0, False
    while i < len(text):
        c = text[i]
        if in_str:
            out.append(c)
            if c == "\\" and i + 1 < len(text):
                out.append(text[i + 1])
                i += 2
                continue
            in_str = c != '"'
            i += 1
        elif c == '"':
            in_str = True
            out.append(c)
            i += 1
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            i = len(text) if j < 0 else j + 2
            out.append(" ")
        elif text.startswith("//", i):
            j = text.find("\n", i)
            i = len(text) if j < 0 else j
            out.append(" ")
        else:
            out.append(c)
            i += 1
    return "".join(out)


def node_bodies(text, label):
    """Yield (node_name, body) for every `label: name { ... };`."""
    out = []
    for m in re.finditer(r"\b" + re.escape(label) +
                         r"\s*:\s*([A-Za-z0-9_,.@+-]+)\s*\{", text):
        depth, i, in_str = 1, m.end(), False
        while i < len(text) and depth:
            c = text[i]
            if c == '"':
                in_str = not in_str
            elif not in_str:
                depth += (c == "{") - (c == "}")
            i += 1
        if depth:
            out.append((m.group(1), None))  # unbalanced: fail closed
        else:
            out.append((m.group(1), text[m.end():i - 1]))
    return out


def top_level(body):
    """Split a node body into (properties dict, child headers)."""
    props, children, depth, in_str, start = {}, [], 0, False, 0
    for i, c in enumerate(body):
        if c == '"':
            in_str = not in_str
        elif in_str:
            continue
        elif c == "{":
            if depth == 0:
                children.append(body[start:i].strip())
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                start = i + 1
        elif c == ";" and depth == 0:
            stmt = body[start:i].strip()
            start = i + 1
            if not stmt:
                continue
            name, _, value = stmt.partition("=")
            name = name.strip()
            if name in props:
                props[name] = None  # duplicate property: fail closed
            else:
                props[name] = re.sub(r"\s+", " ", value.strip())
    if depth != 0 or body[start:].strip().strip(";"):
        children.append("<unparsed tail>")
    return props, children


def check(root):
    fails = []
    dtsdir = root / "arch/arm64/boot/dts/mediatek"
    files = sorted(dtsdir.glob("mt6899*.dts")) + \
        sorted(dtsdir.glob("mt6899*.dtsi"))
    texts = {}
    if not files:
        return [f"no mt6899 DTS under {dtsdir}"]
    for f in files:
        raw = f.read_text(errors="strict") if f.is_file() else ""
        if not raw.strip():
            fails.append(f"{f.name}: missing or empty")
        texts[f.name] = strip_comments(raw)
    soc = texts.get("mt6899.dtsi", "")
    board = texts.get("mt6899-rodin.dts", "")
    if not soc or not board:
        fails.append("mt6899.dtsi/mt6899-rodin.dts missing or empty")

    for name, text in texts.items():
        # Preprocessor token formation the regexes below cannot
        # see: ## pasting (CAT(&a,fe) -> &afe) and #define
        # aliasing (see ALLOWED_DEFINE).  Splices are already
        # normalised in strip_comments.  ## inside a string
        # literal is data, not pasting, so strip strings first.
        if "##" in re.sub(r'"(?:\\.|[^"\\])*"', '""', text,
                          flags=re.S):
            fails.append(f"{name}: ## token pasting forbidden "
                         "(can form &afe/dai-link invisibly)")
        for m in re.finditer(r"(?m)^[ \t]*(#[ \t]*define\b[^\n]*)",
                             text):
            if not ALLOWED_DEFINE.fullmatch(m.group(1)):
                fails.append(f"{name}: #define not allowlisted: "
                             f"{m.group(1).strip()!r} (can alias "
                             "a guarded label/token)")
        # Path references (&{/sound}, &{/soc/...afe...}) merge into
        # the target node without any &label, so the override/ref
        # accounting below cannot see a status flip through them.
        # No mt6899 DTS uses one: reject the syntax fail-closed.
        if re.search(r"&\s*\{", text):
            fails.append(f"{name}: path reference &{{...}} forbidden "
                         "(bypasses &label accounting, can flip "
                         "afe/sound status by path)")
        # Include closure: only mt6899*.dts[i] in this directory is
        # scanned, so an include of anything else (rodin-flip.dtsi,
        # a subdir path, a macro-computed name) would smuggle an
        # unscanned &afe/dai-link past every check below while
        # cpp/dtc happily merge it.  cpp also honours #import like
        # #include, so both spellings get the same rules.  Angle
        # includes are dt-bindings headers only; quoted includes
        # must name a scanned file.
        for m in re.finditer(r"(?:#\s*(?:include|import)|/include/)\s*"
                             r'(?:"([^"]+)"|<([^>]+)>|(\S+))', text):
            quoted, angle, other = m.groups()
            if other or (angle and not (angle.startswith("dt-bindings/")
                                        and angle.endswith(".h"))) \
                    or (quoted and quoted not in texts):
                fails.append(f"{name}: include {m.group(0)!r} escapes "
                             "the scanned mt6899 DTS set (unscanned "
                             "file can flip afe/sound status)")
        # Plain/relabeled merge: redefining a guarded node by name
        # (/ { sound { status="okay"; }; };) or under a fresh label
        # merges into it with no &label for the accounting below to
        # see.  The only legal headers are the one `label: node {`
        # definition and `&label {` board overrides.  Likewise
        # /delete-property/ status inside a plain merge re-enables
        # by absence; no mt6899 DTS uses /delete-*/ at all.
        if re.search(r"/delete-(?:node|property)/", text):
            fails.append(f"{name}: /delete-node//delete-property/ "
                         "forbidden (can drop status=disabled)")
        for label, (node, _compat, _allowed) in NODES.items():
            for m in re.finditer(r"\b" + re.escape(node) + r"\s*\{",
                                 text):
                before = text[:m.start()]
                if before.endswith("&") or re.search(
                        r"(?:^|[\s;{])" + re.escape(label) + r":\s*$",
                        before):
                    continue
                fails.append(f"{name}: unlabeled/relabeled merge of "
                             f"{node!r} forbidden (bypasses &{label} "
                             "accounting, can flip status)")
        low = text.lower()
        for tok in FORBIDDEN:
            if tok in low:
                fails.append(f"{name}: forbidden token {tok!r} "
                             "(zero dai-link/DL0/FS19xx/IPIC/playback)")
        # Encoded compatible: OF matching reads the raw property
        # bytes, so a clone spelling a guarded compatible as a
        # byte array (compatible = [6d 65 ... 00];, i.e.
        # "mediatek,mt6899-sound"), an escaped string, or a macro
        # identifier binds the same driver enabled while the
        # exact-quoted-string count below sees no second copy.
        # Every compatible in the scanned set must therefore be a
        # plain quoted string list with no escapes; anything else
        # (byte/cell array, macro, concatenation) fails closed.
        for m in re.finditer(r"(?<![\w,-])compatible\s*=\s*([^;]+);",
                             text):
            if not re.fullmatch(
                    r'"[^"\\\n]+"(?:\s*,\s*"[^"\\\n]+")*',
                    m.group(1).strip()):
                fails.append(f"{name}: compatible value "
                             f"{m.group(1).strip()!r} is not a plain "
                             "quoted string list (byte-array/escaped/"
                             "macro encoding can clone a guarded "
                             "audio compatible invisibly)")

    # Guarded compatibles are unique: the accounting below is by
    # label and exact node name, so a clone under a fresh label/name
    # (afe-clone@11050000 { compatible = "mediatek,mt6899-sound";
    # status = "okay"; };) binds the same driver while every label,
    # merge and reference count stays legal.  Each guarded
    # compatible must occur exactly once in the scanned set (its
    # disabled definition); a second occurrence anywhere -- clone
    # node, compatible-list fallback, another property -- fails.
    for label, (_node, compat, _allowed) in NODES.items():
        m = re.search(r'"([^"]+)"', compat)
        primary = m.group(1) if m else compat
        count = sum(t.count(f'"{primary}"') for t in texts.values())
        if count != 1:
            fails.append(f"{label}: compatible {primary!r} occurs "
                         f"{count}x in scanned DTS, want exactly 1 "
                         "(clone node under another label/name can "
                         "bind the audio driver enabled)")

    for label, (node, compat, allowed) in NODES.items():
        defs = [(fn, n, b) for fn, t in texts.items()
                for n, b in node_bodies(t, label)]
        if len(defs) != 1 or defs[0][0] != "mt6899.dtsi":
            fails.append(f"{label}: want exactly 1 definition in "
                         f"mt6899.dtsi, got {[(d[0], d[1]) for d in defs]}")
            continue
        _, got_node, body = defs[0]
        if got_node != node or body is None:
            fails.append(f"{label}: node {got_node!r} != {node!r} "
                         "or unbalanced braces")
            continue
        props, children = top_level(body)
        # afe_clk syscon is nested under afe (same vendor base,
        # dtc unique_unit_address); it is checked as its own node.
        want_children = ["afe_clk: syscon@11050000"] if label == "afe" else []
        if children != want_children:
            fails.append(f"{label}: child nodes {children} != {want_children}")
        extra = set(props) - allowed
        if extra:
            fails.append(f"{label}: properties not allowlisted "
                         f"(provider/playback surface): {sorted(extra)}")
        want_compat = compat if compat.startswith('"') else f'"{compat}"'
        if props.get("compatible") != want_compat:
            fails.append(f"{label}: compatible={props.get('compatible')!r}"
                         f", want {compat!r}")
        if props.get("status") != '"disabled"':
            fails.append(f"{label}: status={props.get('status')!r}, "
                         'want exactly "disabled"')
        if label == "sound":
            if props.get("mediatek,platform") != "<&afe>":
                fails.append("sound: mediatek,platform must be <&afe>")
            if props.get("mediatek,ipm") != "<1>":
                fails.append("sound: mediatek,ipm must stay <1> "
                             "(vendor-verbatim, no IPIC)")

        # Board level: exactly one override, status only, disabled.
        overs = re.findall(r"&" + re.escape(label) + r"\s*\{([^{}]*)\}",
                           board)
        if len(overs) != 1:
            fails.append(f"&{label}: want exactly 1 board override, "
                         f"got {len(overs)}")
        else:
            props, children = top_level(overs[0])
            if children or props != {"status": '"disabled"'}:
                fails.append(f"&{label}: board override must be only "
                             f'status="disabled", got {props} {children}')

        # No other consumer reference anywhere (clocks=<&afe_clk>,
        # power-domains, platform phandles, ... would arm the path).
        refs = [(fn, m.start()) for fn, t in texts.items()
                for m in re.finditer(r"&" + re.escape(label) + r"\b", t)]
        want = 2 if label == "afe" else 1  # board + sound platform
        if len(refs) != want:
            fails.append(f"&{label}: {len(refs)} references, want "
                         f"{want} (board override"
                         + (" + sound platform" if label == "afe" else "")
                         + "); extra consumer forbidden")

    defconfig = root / "arch/arm64/configs/rodin_defconfig"
    if not defconfig.is_file() or not defconfig.read_text().strip():
        fails.append("rodin_defconfig missing or empty")
    else:
        lines = [line.strip()
                 for line in defconfig.read_text().splitlines()]
        if lines.count(REQUIRED_OFF) != 1:
            fails.append("defconfig: pin fail-closed ausente ou "
                         f"duplicado, want exatamente 1x: {REQUIRED_OFF}")
        for line in defconfig.read_text().splitlines():
            if BAD_CONFIG.match(line.strip()) or \
                    BAD_FOREIGN.match(line.strip()):
                fails.append(f"defconfig: audio driver enabled: {line}")
    return fails


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(Path(__file__).resolve()
                                          .parents[1]))
    args = ap.parse_args()
    try:
        fails = check(Path(args.root))
    except Exception as exc:  # unreadable input is a failure
        print(f"FAIL: audio-afe check error: {exc}", file=sys.stderr)
        return 1
    for f in fails:
        print(f"FAIL: {f}", file=sys.stderr)
    if fails:
        return 1
    print("verify OK: afe/afe_clk/audio-sram/btcvsd/sound/"
          "snd-audio-dsp disabled (SoC+board), zero dai-link/DL0/"
          "FS19xx/IPIC/playback, no audio driver in defconfig")
    return 0


if __name__ == "__main__":
    sys.exit(main())
