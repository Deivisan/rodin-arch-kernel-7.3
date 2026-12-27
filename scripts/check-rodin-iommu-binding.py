#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Fail-closed gate: MT6899 IOMMU/SMI binding <-> DT (lane F6).

NAO-FLASHABLE, HW=0. Audit of base 895d88a: the 42 disabled
IOMMU/SMI nodes used 7 compatibles with NO binding YAML at all
(no Documentation/devicetree/bindings/iommu/ dir), unlike
i2c/spi/clock/pinctrl. dt-schema could not validate them and a
fallback compatible / vendor prop (clocks, smi-supply, banks)
could be copied in silently, making a node look probe-ready.

This gate pins the closed census: exactly 4 binding files (3 iommu-smi + rv-apummu fase B),
their compatible enum/const set == the 7 compatibles in
mt6899-iommu-smi.dtsi (counts 4 iommu + 3 common + 35 larb),
additionalProperties: false, status const disabled, required
props present, DT compatibles single-string (no fallback),
common-id/larb-id within the enumerated ids, #iommu-cells=<1>
x4 and status="disabled" x42. Missing/extra/duplicate fails,
never skips. Usage: $0 [--root <repo-root>]
"""
import argparse
import re
import sys
from collections import Counter
from pathlib import Path

DTSI = "arch/arm64/boot/dts/mediatek/mt6899-iommu-smi.dtsi"
BINDIR = "Documentation/devicetree/bindings/iommu"
# file -> (compatibles, required props)
BINDINGS = {
    "mediatek,mt6899-iommu.yaml": (
        {"mediatek,mt6899-disp-iommu", "mediatek,mt6899-mdp-iommu",
         "mediatek,mt6899-apu-iommu0", "mediatek,mt6899-apu-iommu1"},
        ["compatible", "reg", "interrupts", '"#iommu-cells"', "status"]),
    "mediatek,mt6899-smi-common.yaml": (
        {"mediatek,mt6899-smi-common", "mediatek,mt6991-smi-common"},
        ["compatible", "reg", "mediatek,common-id", "status"]),
    "mediatek,mt6899-smi-larb.yaml": (
        {"mediatek,mt6899-smi-larb"},
        ["compatible", "reg", '"#mediatek,larb-cells"',
         "mediatek,larb-id", "status"]),
    # fase B providers: apummu do APU (no fora do dtsi iommu-smi)
    "mediatek,rv-apummu-mt6899.yaml": (
        {"mediatek,rv-apummu-mt6899"},
        ["compatible", '"#address-cells"', '"#size-cells"',
         "dma-ranges", "status"]),
}
COUNTS = {"mediatek,mt6899-disp-iommu": 1, "mediatek,mt6899-mdp-iommu": 1,
          "mediatek,mt6899-apu-iommu0": 1, "mediatek,mt6899-apu-iommu1": 1,
          "mediatek,mt6899-smi-common": 2, "mediatek,mt6991-smi-common": 1,
          "mediatek,mt6899-smi-larb": 35}
LARB_IDS = {0, 1, 2, 3, 4, 5, 7, 8, 9, 11, 12, 13, 14, 15, 16, 17, 18,
            19, 20, 21, 22, 23, 25, 26, 27, 28, 29, 30, 32, 33, 34, 35,
            36, 37, 38}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    root = Path(ap.parse_args().root)
    fails = []

    def fail(msg):
        fails.append(msg)

    dtsi_p = root / DTSI
    if not dtsi_p.is_file():
        fail(f"ausente: {DTSI}")
        dtsi = ""
    else:
        dtsi = dtsi_p.read_text()
    # single-string compatible only: a fallback list must fail
    for m in re.finditer(r'compatible\s*=\s*([^;]+);', dtsi):
        if m.group(1).count('"') != 2:
            fail(f"compatible com fallback: {m.group(0).strip()}")
    counts = Counter(re.findall(r'compatible\s*=\s*"([^"]+)"\s*;', dtsi))
    if dict(counts) != COUNTS:
        fail(f"censo DT {dict(counts)} != esperado {COUNTS}")
    if len(re.findall(r'status\s*=\s*"disabled"\s*;', dtsi)) != 42:
        fail('status="disabled" != 42 no dtsi')
    if re.search(r'status\s*=\s*"(?!disabled")', dtsi):
        fail("status nao-disabled no dtsi")
    if len(re.findall(r'#iommu-cells\s*=\s*<1>\s*;', dtsi)) != 4:
        fail("#iommu-cells=<1> != 4")
    # provider data: consumer form is <&smi_larbN port> (1 cell);
    # a missing/extra cell count must fail, never validate loose.
    if len(re.findall(r'#mediatek,larb-cells\s*=\s*<1>\s*;', dtsi)) != 35:
        fail("#mediatek,larb-cells=<1> != 35")
    for prop, allowed, n in (("mediatek,common-id", {0, 1, 2}, 3),
                             ("mediatek,larb-id", LARB_IDS, 35)):
        ids = [int(x) for x in
               re.findall(rf'{re.escape(prop)}\s*=\s*<(\d+)>\s*;', dtsi)]
        if len(ids) != n or set(ids) != allowed or len(set(ids)) != n:
            fail(f"{prop}: ids {sorted(ids)} != censo fechado")

    bindir = root / BINDIR
    present = sorted(p.name for p in bindir.glob("*.yaml")) \
        if bindir.is_dir() else []
    if present != sorted(BINDINGS):
        fail(f"bindings {present} != censo {sorted(BINDINGS)}")
    for name, (compats, required) in BINDINGS.items():
        p = bindir / name
        if not p.is_file():
            continue
        text = p.read_text()
        if f"$id: http://devicetree.org/schemas/iommu/{name}#" not in text:
            fail(f"{name}: $id divergente")
        if not re.search(r'^(additional|unevaluated)Properties: false$',
                         text, re.M):
            fail(f"{name}: fechamento nao e false")
        if not re.search(r'^\s+status:\n\s+const: disabled$', text, re.M):
            fail(f"{name}: status nao e const disabled")
        for c in compats:
            if text.count(c) < 1:
                fail(f"{name}: compatible {c} ausente")
        # no compatible outside the closed set may be claimed
        for c in re.findall(r'^ {6}- (mediatek,[a-z0-9-]+)$', text, re.M):
            if c not in compats:
                fail(f"{name}: compatible estranho {c}")
        m = re.search(r'^required:\n((?:\s+- .+\n)+)', text, re.M)
        req = [ln.strip()[2:] for ln in m.group(1).splitlines()] if m else []
        if req != required:
            fail(f"{name}: required {req} != {required}")
        for banned in ("clocks:", "power-domains:", "smi-supply",
                       "mediatek,larb:", "iommus:"):
            if re.search(rf'^\s+{re.escape(banned)}', text, re.M):
                fail(f"{name}: prop proibida definida {banned}")

    if fails:
        for f in fails:
            print(f"FAIL iommu-binding: {f}", file=sys.stderr)
        return 1
    print("OK iommu-binding: 4 bindings, 8 compatibles, 42 nos disabled")
    return 0


if __name__ == "__main__":
    sys.exit(main())
