#!/usr/bin/env python3
"""Lane 50 checker: display pipeline ports vs series 0119-0121.

Fail-closed, source-real: asserts the binding + shape DTS
carry exactly the compatibles/reg/IRQ/clock/power/iommu/
larb values of patches 0119-0121 (nothing invented, no
rdma/color/aal/gamma/merge/dither), every node disabled,
and the ports graph ovl -> dsc -> dsi -> panel reciprocal.
Mutex has no ports; dsc has no power-domains (0120 shape).
check_texts() is pure so negative tests mutate in memory.
"""
import argparse
import pathlib
import re
import sys

COMPATS = ["mediatek,mt6899-disp-mutex",
           "mediatek,mt6899-disp-ovl",
           "mediatek,mt6899-disp-dsc"]
ALLOWED_COMPATS = set(COMPATS + ["mediatek,mt6899-dsi",
                                 "xiaomi,rodin-o10-42-02-0a"])
# Exact source strings: (patch index, needle in patch,
# needle in shape). Patch lines carry a leading '+'.
EXACT = [
    (1, "disp1_mutex0: disp1-mutex0@14201000"),
    (1, "reg = <0x0 0x14001000 0x0 0x1000>"),
    (1, "<0x0 0x14201000 0x0 0x1000>"),
    (1, "<0x0 0x14401000 0x0 0x1000>"),
    (1, "interrupts = <0 475 4>, <0 442 4>, <0 678 4>"),
    (1, "clocks = <&dispsys_config_clk 3>"),
    (1, "<&dispsys1_config_clk 3>"),
    (1, "<&ovlsys_config_clk 7>"),
    (1, "power-domains = <&hfrpsys 21>"),
    (1, "disp_ovl0_2l: disp-ovl0-2l@14402000"),
    (1, "reg = <0x0 0x14402000 0x0 0x1000>"),
    (1, "interrupts = <0 679 4>"),
    (1, "clocks = <&ovlsys_config_clk 9>"),
    (1, "power-domains = <&hfrpsys 22>"),
    (1, "iommus = <&disp_iommu 1>, <&disp_iommu 0>"),
    (1, "mediatek,larb = <&smi_larb0 1>, <&smi_larb1 32>"),
    (1, "disp_dsc_wrap0: disp1-dsc-wrap0@14206000"),
    (1, "reg = <0x0 0x14206000 0x0 0x1000>"),
    (1, "interrupts = <0 481 4>"),
    (1, "clocks = <&dispsys1_config_clk 21>"),
    (2, "interrupts = <0 488 4>"),
    (2, "clocks = <&dispsys1_config_clk 29>"),
    (2, "<&dispsys1_config_clk 53>, <&dsiphy0>"),
    (2, 'clock-names = "engine", "digital", "hs"'),
    (2, 'phys = <&dsiphy0>; phy-names = "dphy"'),
    (2, "dvdd-gpios = <&pio 72 0>"),
    (2, "vio18-supply = <&mt6368_vio28>"),
    (2, "vibr30-supply = <&mt6368_vibr>"),
]
# Reciprocal endpoint pairs, chain order ovl->dsc->dsi->panel.
PAIRS = [("ovl_out", "dsc_in"), ("dsc_out", "dsi_in"),
         ("dsi_out", "panel_in")]
BANNED_BLOCKS = ["disp-rdma", "disp-color", "disp-aal",
                 "disp-gamma", "disp-merge", "disp-dither",
                 "mt6899-disp-rdma", "mt6899-disp-color"]


def node_block(shape, label):
    """Return text from 'label:' to the next top node label."""
    m = re.search(rf"\b{label}:\s", shape)
    if not m:
        return ""
    rest = shape[m.start():]
    nxt = re.search(r"\n\t\w[\w-]*:\s[\w-]+@", rest[1:])
    return rest[:nxt.start() + 1] if nxt else rest


def check_texts(bind, shape, p119, p120, p121):
    """Return (0, pass-msg) or (1, fail-msg)."""
    patches = [p119, p120, p121]
    # Providers referenced by the shape exist in 0119.
    for label in ("dispsys_config_clk", "dispsys1_config_clk",
                  "ovlsys_config_clk", "hfrpsys"):
        if f"{label}:" not in p119:
            return 1, f"0119 sem provider {label}"
    for idx, needle in EXACT:
        if needle not in patches[idx]:
            return 1, f"fonte patch {idx} sem {needle!r}"
        # phys line is split in the shape; check both halves.
        if needle.startswith("phys ="):
            ok = "phys = <&dsiphy0>;" in shape and \
                'phy-names = "dphy";' in shape
        else:
            ok = needle in shape
        if not ok:
            return 1, f"shape diverge da fonte: {needle!r}"

    got = set(re.findall(r'compatible = "([^"]+)"', shape))
    if got != ALLOWED_COMPATS:
        return 1, f"compatibles shape {sorted(got)} != permitido"
    for banned in BANNED_BLOCKS:
        if banned in shape or banned in bind:
            return 1, f"bloco inventado {banned} (ausente em 0120)"
    # Clock ids in shape == ids consumed in 0120/0121.
    ids = sorted(int(i) for i in re.findall(
        r"<&(?:dispsys_config_clk|dispsys1_config_clk|"
        r"ovlsys_config_clk) (\d+)>", shape))
    if ids != [3, 3, 7, 9, 21, 29, 53]:
        return 1, f"clock ids shape {ids} != fonte [3,3,7,9,21,29,53]"
    irqs = sorted(int(i) for i in re.findall(
        r"interrupts = <0 (\d+) 4>", shape) +
        [i for grp in re.findall(r"interrupts = ([^;]+);", shape)
         for i in re.findall(r"<0 (\d+) 4>", grp)[1:]])
    if irqs != [442, 475, 481, 488, 678, 679]:
        return 1, f"IRQs shape {irqs} != fonte"

    if 'status = "okay"' in shape or 'status = "okay"' in bind:
        return 1, "flip detectado (status okay)"
    if len(re.findall(r'(?m)^\s+status = "disabled";', shape)) != 5:
        return 1, "shape: esperado 5 nos disabled " \
                  "(mutex/ovl/dsc/dsi/panel)"
    if 'status = "disabled"' not in bind:
        return 1, "binding exemplo sem disabled"

    # Graph: each endpoint defined once, reciprocal pairs.
    for a, b in PAIRS:
        for src, dst in ((a, b), (b, a)):
            if shape.count(f"{src}: endpoint") != 1:
                return 1, f"endpoint {src} ausente/duplicado"
            if f"remote-endpoint = <&{dst}>;" not in shape:
                return 1, f"grafo quebrado: {src} nao aponta {dst}"
    if shape.count("remote-endpoint") != 6:
        return 1, "shape: esperado 6 remote-endpoint (3 pares)"
    mutex = node_block(shape, "disp1_mutex0")
    if re.search(r"(?m)^\s+ports\s*\{", mutex):
        return 1, "mutex com ports (sync-only, fora do grafo)"
    dsc = node_block(shape, "disp_dsc_wrap0")
    if "power-domains" in dsc:
        return 1, "dsc com power-domains (ausente em 0120)"
    for label, ports in (("disp_ovl0_2l", ["port@0"]),
                         ("disp_dsc_wrap0", ["port@0", "port@1"]),
                         ("dsi0", ["port@0", "port@1"])):
        block = node_block(shape, label)
        for port in ports:
            if f"{port} {{" not in block:
                return 1, f"{label} sem {port}"

    enum = re.search(r"compatible:\n    enum:\n((?:      - .+\n)+)",
                     bind)
    got_enum = re.findall(r"- (\S+)", enum.group(1)) if enum else []
    if got_enum != COMPATS:
        return 1, f"binding enum {got_enum} != {COMPATS}"
    for compat in COMPATS:
        if compat not in p120:
            return 1, f"compatible {compat} fora de 0120"
    if "additionalProperties: true" in bind:
        return 1, "binding aberto (additionalProperties: true)"
    for needle in ("additionalProperties: false",
                   "mediatek,larb", "iommus", "power-domains",
                   '"^port@[0-9]+$"', "remote-endpoint",
                   "ports: false", "power-domains: false",
                   "- disabled"):
        if needle not in bind:
            return 1, f"binding sem {needle!r}"
    return 0, ("display-ports: mutex/ovl/dsc binding+shape, "
               "grafo ovl->dsc->dsi->panel reciproco, "
               "5 disabled, zero reg/IRQ/clock inventado")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--patches", required=True,
                    help="dir with 0119/0120/0121 patches")
    a = ap.parse_args()
    root, patches = pathlib.Path(a.root), pathlib.Path(a.patches)
    rc, msg = check_texts(
        (root / "Documentation/devicetree/bindings/display/"
         "mediatek,mt6899-disp-pipeline.yaml").read_text(),
        (root / "arch/arm64/boot/dts/mediatek/"
         "mt6899-rodin-display-ports-shape.dts").read_text(),
        next(patches.glob("0119*.patch")).read_text(),
        next(patches.glob("0120*.patch")).read_text(),
        next(patches.glob("0121*.patch")).read_text())
    print(("PASS " if rc == 0 else "FAIL: ") + msg)
    return rc


if __name__ == "__main__":
    sys.exit(main())
