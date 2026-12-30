#!/usr/bin/env python3
"""Coerencia cruzada lane 07: gate ordenado USB MTU3 rodin.

NAO-FLASHABLE, HW=0, sem flip. Amarra o que os checkers por
arquivo nao veem juntos: mascaras de include/rodin/
usb_mtu3_gate.h (xsphy -> mtu3 -> mtk-xhci -> impl) x gate
okay/disabled dos 3 bindings x props lidas no probe x ordem
nos Kconfig x anti-DWC3 no fragmento. Divergencia = FAIL.
Uso: check-rodin-usb-mtu3-gate.py [repo-root]
"""
import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    print("FAIL: PyYAML unavailable")
    sys.exit(1)

# etapa -> (bits no header, props no binding okay-gate)
STAGES = [
    ("XSPHY", "Documentation/devicetree/bindings/phy/"
     "mediatek,mt6899-xsphy.yaml",
     {"clocks", "clock-names", "power-domains", "vusb33-supply"}),
    ("MTU3", "Documentation/devicetree/bindings/usb/"
     "mediatek,mt6899-mtu3.yaml",
     {"clocks", "clock-names", "phys", "phy-names",
      "power-domains", "vbus-supply", "usb-role-switch"}),
    ("XHCI", "Documentation/devicetree/bindings/usb/"
     "mediatek,mt6899-xhci.yaml",
     {"clocks", "clock-names", "phys", "phy-names",
      "power-domains"}),
]


def gate_sets(doc):
    okay, forbidden = set(), set()
    for rule in doc.get("allOf") or []:
        cond = ((rule.get("if") or {}).get("properties") or {})
        status = (cond.get("status") or {}).get("const")
        if status == "okay":
            okay = set((rule.get("then") or {}).get("required") or [])
        elif status == "disabled":
            for sub in ((rule.get("then") or {}).get("not") or {}
                        ).get("anyOf") or []:
                # So singleton proibe a prop sozinha: agrupar
                # required:[a,b] em not/anyOf so veda a+b juntos
                # e deixava no disabled meio-ligado passar.
                req = sub.get("required") or []
                if len(req) == 1:
                    forbidden |= set(req)
    return okay, forbidden


def validate(root):
    root = Path(root)
    errs = []

    def read(rel):
        p = root / rel
        if not p.is_file():
            errs.append(f"ausente: {rel}")
            return ""
        return p.read_text()

    hdr = read("include/rodin/usb_mtu3_gate.h")
    # Ordem textual das etapas no decide/stage: xsphy<mtu3<xhci<impl.
    stage_fn = hdr[hdr.find("rodin_usb_stage_of"):]
    pos = [stage_fn.find(f"RODIN_USB_STAGE_WAIT_{s}")
           for s in ("XSPHY", "MTU3", "XHCI", "IMPL")]
    if -1 in pos or pos != sorted(pos):
        errs.append(f"header: ordem de etapas {pos} != xsphy<mtu3<xhci<impl")
    for bit in ("XSPHY_VUSB33", "MTU3_VBUS", "MTU3_ROLE",
                "XHCI_PHYS", "REQ_ALL"):
        if f"RODIN_USB_{'DEP_' if bit != 'REQ_ALL' else ''}{bit}" \
                not in hdr:
            errs.append(f"header: sem bit {bit}")
    decide = hdr[hdr.find("rodin_usb_mtu3_decide"):]
    if re.search(r"\breturn\s+\(?0\)?\s*;", decide):
        errs.append("header: decide return 0 (fail-closed furado)")

    for stage, rel, want in STAGES:
        text = read(rel)
        if not text:
            continue
        try:
            doc = yaml.safe_load(text)
        except Exception as e:  # noqa: BLE001
            errs.append(f"{rel}: YAML invalido: {e}")
            continue
        okay, forbidden = gate_sets(doc)
        if okay != want or forbidden != want:
            errs.append(f"{stage} binding gate okay={sorted(okay)} "
                        f"disabled-forbidden={sorted(forbidden)} "
                        f"!= {sorted(want)}")
        if set((doc.get("properties") or {})) < want:
            errs.append(f"{stage} binding: props nao cobrem o gate")

    drv = read("drivers/usb/host/rodin-mt6899-usb.c")
    for prop in ("clocks", "phys", "power-domains", "vbus-supply",
                 "usb-role-switch"):
        if f'of_property_present(np, "{prop}")' not in drv:
            errs.append(f"probe: nao le prop real {prop!r}")
    if "defined(CONFIG_USB_DWC3)" not in drv:
        errs.append("probe: sem guarda anti-DWC3 de compilacao")
    if re.search(r'\.compatible\s*=\s*"[^"]*dwc', drv, re.I):
        errs.append("probe: compatible DWC (rodin e MTU3)")

    phy = read("drivers/phy/mediatek/phy-mtk-xsphy-mt6899.c")
    if 'of_property_present(np, "vusb33-supply")' not in \
            re.sub(r"\s+", " ", phy):
        errs.append("xsphy probe: nao le vusb33-supply do binding")
    code = re.sub(r"/\*.*?\*/", " ", phy, flags=re.S)
    if '"mediatek,xsphy"' in code:
        errs.append("xsphy: fallback disputado com upstream")

    kc = read("drivers/usb/host/Kconfig")
    if "depends on OF && USB_MTU3 && USB_XHCI_MTK && " \
            "PHY_MTK_XSPHY_MT6899 && !USB_DWC3" not in kc:
        errs.append("Kconfig USB: ordem/anti-DWC3 ausente")
    if re.findall(r"(?m)^\tdefault\s+(\S+)", kc) != ["n"]:
        errs.append("Kconfig USB: default != [n]")
    kcp = read("drivers/phy/mediatek/Kconfig.mt6899-xsphy")
    if "depends on OF && !PHY_MTK_XSPHY" not in kcp:
        errs.append("Kconfig xsphy: sem exclusao do upstream")

    cfg = read("arch/arm64/configs/rodin-73-usb.config")
    if re.search(r"(?m)^CONFIG_USB_DWC[23]=[ym]", cfg):
        errs.append("config: DWC ligado (rodin e MTU3)")
    for pin in ("# CONFIG_RODIN_MT6899_USB is not set",
                "# CONFIG_PHY_MTK_XSPHY_MT6899 is not set",
                "# CONFIG_USB_DWC3 is not set"):
        if pin not in cfg.splitlines():
            errs.append(f"config: sem pin {pin!r}")

    dts = read("arch/arm64/boot/dts/mediatek/mt6899-usb.dtsi")
    body = re.sub(r"/\*.*?\*/", " ", dts, flags=re.S)
    if body.count('status = "disabled";') != 5 or \
            'status = "okay";' in body:
        errs.append("dts: != 5 disabled / tem okay (flip)")
    return errs


def main(argv):
    root = Path(argv[1]) if len(argv) > 1 else \
        Path(__file__).resolve().parents[1]
    errs = validate(root)
    for e in errs:
        print(f"FAIL: {e}")
    if errs:
        return 1
    print("PASS: gate USB ordenado xsphy->mtu3->xhci->impl, "
          "bindings/probe/Kconfig/config coerentes, DWC3 off, "
          "DTS 5/5 disabled NAO-FLASHABLE HW=0")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
