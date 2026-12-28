#!/usr/bin/env python3
"""Lane 52 checker: xiaomi,rodin-o10 binding amendment.

Fail-closed, source-real: binding must describe exactly
what the series DT carries (panel@0 reset41/enable64 from
0021/0098 context in 0121, dvdd72 + vio18/vibr30 added by
0121, both compatibles + GPIO/supply description from
0018, core meta-schema from 0067) plus the lane 50 ports
contract (dsi port@1 <-> panel port@0). Nothing else:
no timings, no DSC parameters, no ESD interrupts, no
singular port, status required and only "disabled",
unevaluatedProperties: false kept. check_texts() is pure
so negative tests mutate in memory.
"""
import argparse
import pathlib
import re
import sys

COMPATS = ["xiaomi,rodin-o10-42-02-0a",
           "xiaomi,rodin-o10-36-02-0b"]
# Exact panel strings: must be in patch 0121 (context or
# added lines) and verbatim in the shape. The compatible
# line itself is above the 0121 hunk (pre-existing node);
# it is grounded in 0018's enum + lane 50 shape instead.
PANEL_EXACT = [
    "reg = <0>;",
    "reset-gpios = <&pio 41 0>;",
    "enable-gpios = <&pio 64 0>;",
    "dvdd-gpios = <&pio 72 0>;",
    "vio18-supply = <&mt6368_vio28>;",
    "vibr30-supply = <&mt6368_vibr>;",
]
REQUIRED = ["compatible", "reg", "reset-gpios",
            "enable-gpios", "dvdd-gpios", "vio18-supply",
            "vibr30-supply", "ports", "status"]
# Timings/DSC/init must not be invented (0018: not
# extracted). display-timings may only appear as the
# explicit `display-timings: false` ban in the binding.
BANNED = ["hactive", "vactive", "hfront-porch",
          "vfront-porch", "hsync-len", "vsync-len",
          "pixel-clock", "clock-frequency", "dsi-lanes",
          "slice-width", "slice-height", "dsc-version",
          "bits-per-pixel", "init-sequence", "interrupts",
          "data-lanes", "lane-polarities", "clock-lane",
          "data-clock-lane", "link-frequencies", "num-lanes"]


def check_texts(bind, shape, p0018, p0067, p0121, lane50):
    """Return (0, pass-msg) or (1, fail-msg)."""
    # --- Source grounding: 0018 description/enum, 0067
    # meta-schema fix, 0121 panel additions, lane50 graph.
    for needle in ("reset GPIO41", "pm-enable GPIO64",
                   "dvdd GPIO72", "vio28/vibr",
                   "unevaluatedProperties: false",
                   "reset-gpios:", "enable-gpios:",
                   "vio18-supply:", "vibr30-supply:"):
        if needle not in p0018:
            return 1, f"0018 sem {needle!r}"
    for compat in COMPATS:
        if compat not in p0018:
            return 1, f"compatible {compat} fora de 0018"
    # The bug being fixed: dvdd described in prose (0018)
    # and used in DT (0121) but absent as a property.
    if "dvdd-gpios:" in p0018:
        return 1, "0018 ja tinha dvdd-gpios: (premissa lane52 caiu)"
    if "http://devicetree.org/meta-schemas/core.yaml#" not in p0067:
        return 1, "0067 sem meta-schema core"
    for needle in PANEL_EXACT:
        if needle not in p0121:
            return 1, f"0121 sem {needle!r}"
        if needle not in shape:
            return 1, f"shape diverge da fonte: {needle!r}"
    if 'compatible = "xiaomi,rodin-o10-42-02-0a"' not in lane50 \
            or 'compatible = "xiaomi,rodin-o10-42-02-0a"' \
            not in shape:
        return 1, "compatible 42 fora de lane50/shape"
    for needle in ("panel_in: endpoint",
                   "remote-endpoint = <&dsi_out>;",
                   "dsi_out: endpoint",
                   "remote-endpoint = <&panel_in>;"):
        if needle not in lane50:
            return 1, f"lane50 sem contrato {needle!r}"
        if needle not in shape:
            return 1, f"shape sem grafo lane50 {needle!r}"

    # --- Shape: exactly one panel, GPIOs 41/64/72, graph
    # reciprocal, 2 disabled (dsi container + panel).
    if shape.count('compatible = "') != 1:
        return 1, "shape: esperado 1 compatible (panel)"
    gpios = sorted(int(g) for g in
                   re.findall(r"<&pio (\d+) 0>", shape))
    if gpios != [41, 64, 72]:
        return 1, f"shape GPIOs {gpios} != [41, 64, 72] fonte"
    if shape.count("remote-endpoint = ") != 2:
        return 1, "shape: esperado 2 remote-endpoint (1 par)"
    if 'status = "okay"' in shape or 'status = "okay"' in bind:
        return 1, "flip detectado (status okay)"
    if len(re.findall(r'(?m)^\s+status = "disabled";',
                      shape)) != 2:
        return 1, "shape: esperado 2 disabled (dsi+panel)"
    # Panel ports: port@0 only, inside panel@0 block.
    panel = shape[shape.index("panel@0 {"):]
    if "port@0 {" not in panel or "port@1 {" in panel:
        return 1, "panel ports != port@0 unico (lane50)"

    # --- Binding: enum exact, dvdd+ports described,
    # fail-closed status/required/unevaluated.
    # Forma meta-schema (lote B): compatible items: [- enum: [...]]
    # (enum solto mistura escalar/array, igual display-ports).
    enum = re.search(r"compatible:\n    items:\n      - enum:\n"
                     r"((?:          - .+\n)+)", bind)
    got_enum = re.findall(r"- (\S+)", enum.group(1)) \
        if enum else []
    if got_enum != COMPATS:
        return 1, f"binding enum {got_enum} != {COMPATS}"
    # Retarget lane10 noite-2112: binding atual descreve
    # port@0 literal em ports.properties (nao pattern
    # "^port@0$") + patternProperties false p/ port@>=1;
    # forma equivalente-ou-mais-forte, checker acompanha.
    for needle in ("dvdd-gpios:", "ports:",
                   "      port@0:\n",
                   '"^port@[1-9][0-9]*$": false',
                   "remote-endpoint", "port: false",
                   "display-timings: false", "backlight: false",
                   "unevaluatedProperties: false",
                   "$ref: panel-common.yaml#",
                   "http://devicetree.org/meta-schemas/"
                   "core.yaml#"):
        if needle not in bind:
            return 1, f"binding sem {needle!r}"
    if "unevaluatedProperties: true" in bind or \
            "additionalProperties: true" in bind:
        return 1, "binding aberto (properties true)"
    # status: enum only disabled.
    st = re.search(r"\n  status:\n    enum:\n"
                   r"((?:      - .+\n)+)", bind)
    got_st = re.findall(r"- (\S+)", st.group(1)) if st else []
    if got_st != ["disabled"]:
        return 1, f"binding status enum {got_st} != [disabled]"
    req = re.search(r"\nrequired:\n((?:  - .+\n)+)", bind)
    got_req = re.findall(r"- (\S+)", req.group(1)) \
        if req else []
    if got_req != REQUIRED:
        return 1, f"binding required {got_req} != {REQUIRED}"
    # Example carries the full disabled panel + graph.
    for needle in PANEL_EXACT + [
            'compatible = "xiaomi,rodin-o10-42-02-0a"',
            "panel_in: endpoint", "port@0 {"]:
        if needle not in bind:
            return 1, f"binding exemplo sem {needle!r}"
    if 'status = "disabled";' not in bind:
        return 1, "binding exemplo sem disabled"

    # --- Nothing invented: timings/DSC/IRQ in shape or
    # binding example/properties (prose mentions of DSC/
    # ESD in description are source text from 0018).
    for banned in BANNED:
        if banned in shape:
            return 1, f"shape com {banned} inventado"
        if re.search(rf"(?m)^  {re.escape(banned)}:", bind):
            return 1, f"binding descreve {banned} (nao extraido)"
    if "display-timings {" in shape or \
            "display-timings:" in bind.replace(
                "display-timings: false", ""):
        return 1, "display-timings descrito (nao extraido)"
    return 0, ("panel-o10: dvdd-gpios+ports port@0 no binding, "
               "GPIO 41/64/72 e supplies verbatim 0121, "
               "disabled-only, zero timings/DSC inventado")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--patches", required=True,
                    help="dir with 0018/0067/0121 patches")
    ap.add_argument("--lane50-shape", required=True)
    a = ap.parse_args()
    root, patches = pathlib.Path(a.root), \
        pathlib.Path(a.patches)
    rc, msg = check_texts(
        (root / "Documentation/devicetree/bindings/display/"
         "panel/xiaomi,rodin-o10.yaml").read_text(),
        (root / "arch/arm64/boot/dts/mediatek/"
         "mt6899-rodin-panel-o10-shape.dts").read_text(),
        next(patches.glob("0018*.patch")).read_text(),
        next(patches.glob("0067*.patch")).read_text(),
        next(patches.glob("0121*.patch")).read_text(),
        pathlib.Path(a.lane50_shape).read_text())
    print(("PASS " if rc == 0 else "FAIL: ") + msg)
    return rc


if __name__ == "__main__":
    sys.exit(main())
