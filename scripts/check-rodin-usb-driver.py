#!/usr/bin/env python3
"""Checker lane 09: rodin-mt6899-usb objeto compile-only.

NAO-FLASHABLE, HW=0, sem flip. USB rodin = MTU3 + mtk-xhci +
xsphy, NAO DWC3. Exige: probe fail-closed (-ENODEV via
rodin_usb_probe_decide, gates clk/phy=false), wiring
Makefile/Kconfig default n, DTS 5/5 disabled, config MTU3 on /
DWC3 off, objeto ELF aarch64 com undefined so dev_info.
Uso: checker.py [--mutant] [--obj PATH] [--repo PATH]
Mutante (probe return 0 + clk_prepare_enable + compatible DWC3
+ DTS status okay) tem de ser rejeitado: imprime
MUTANT-REJECTED e sai 0; se passar, sai 1.
"""
import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FORBIDDEN = [
    "clk_prepare_enable", "clk_enable", "clk_get", "phy_power_on",
    "phy_init", "phy_get", "regulator_enable", "regulator_get",
    "ioremap", "readl", "writel", "usb_add_hcd", "usb_create_hcd",
    "xhci_plat_probe", "mtu3_probe", "platform_get_resource",
    "devm_", "request_irq", "dma_alloc", "reset_control_deassert",
    "dwc3", "DWC3", "return 0;",
]


def find_repo(arg):
    if arg:
        return Path(arg)
    if os.environ.get("RODIN_REPO"):
        return Path(os.environ["RODIN_REPO"])
    for p in [ROOT, *ROOT.parents]:
        if (p / "arch/arm64/boot/dts/mediatek"
                / "mt6899-usb.dtsi").is_file():
            return p
        cand = p / "rodin-arch-kernel-7.3"
        if (cand / "arch/arm64/boot/dts/mediatek"
                / "mt6899-usb.dtsi").is_file():
            return cand
    return None


def check_src(text, label):
    errs = []
    for tok in ("NAO-FLASHABLE", "HW=0", "mediatek,mt6899-rodin-usb",
                "rodin_usb_probe_decide(enabled, false, false)",
                "module_platform_driver(rodin_usb_driver)",
                'MODULE_LICENSE("GPL")'):
        if tok not in text:
            errs.append(f"{label}: sem {tok!r}")
    for tok in FORBIDDEN:
        if tok in text:
            errs.append(f"{label}: proibido {tok!r} (HW/flip)")
    return errs


def check_dts(text, label):
    errs = []
    ndis = text.count('status = "disabled";')
    if ndis != 5:
        errs.append(f"{label}: status disabled x{ndis} != 5")
    if 'status = "okay";' in text:
        errs.append(f"{label}: status okay = flip proibido")
    for tok in ("mediatek,mt6899-mtu3", "mediatek,mtu3",
                "mediatek,mtk-xhci", "mediatek,xsphy"):
        if tok not in text:
            errs.append(f"{label}: sem compatible {tok} (MTU3)")
    if re.search(r"dwc[23]", text, re.I):
        # comentario explicativo do dtsi cita DWC3; so compatible
        if re.search(r'compatible\s*=[^;]*dwc', text, re.I):
            errs.append(f"{label}: compatible DWC = estrangeiro")
    return errs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mutant", action="store_true")
    ap.add_argument("--obj")
    ap.add_argument("--obj-b64",
                    help="objeto em base64 (shell sem escrita "
                         "binaria na lane; sha no RECIBO)")
    ap.add_argument("--repo")
    a = ap.parse_args()
    repo = find_repo(a.repo)
    errs = []
    if a.mutant:
        src = ROOT / "mutant/rodin-mt6899-usb-mutant.c"
        dts = ROOT / "mutant/mt6899-usb-mutant.dtsi"
        errs += check_src(src.read_text(), "mutant.c")
        errs += check_dts(dts.read_text(), "mutant.dtsi")
        if len(errs) >= 3:
            for e in errs:
                print(f"REJECT: {e}")
            print(f"MUTANT-REJECTED ({len(errs)} erros) "
                  "NAO-FLASHABLE HW=0")
            return 0
        print(f"FAIL: mutante passou ({errs})")
        return 1

    base = repo if repo is not None else ROOT / "src"
    src = base / "drivers/usb/host/rodin-mt6899-usb.c"
    hdr = base / "include/rodin/failclosed_probe.h"
    mk = base / "drivers/usb/host/Makefile"
    kc = base / "drivers/usb/host/Kconfig"
    errs += check_src(src.read_text(), "rodin-mt6899-usb.c")
    h = hdr.read_text()
    if h.count("return -ENODEV;") != 2 or "return 0" in h:
        errs.append("failclosed_probe.h: decide != sempre -ENODEV")
    if "obj-$(CONFIG_RODIN_MT6899_USB) += rodin-mt6899-usb.o" \
            not in mk.read_text():
        errs.append("Makefile: wiring objeto ausente")
    k = kc.read_text()
    if "config RODIN_MT6899_USB" not in k or "\tdefault n" not in k:
        errs.append("Kconfig: RODIN_MT6899_USB default n ausente")
    if repo is None:
        errs.append("repo 7.3 nao encontrado (DTS/config)")
    else:
        dtsi = (repo / "arch/arm64/boot/dts/mediatek"
                / "mt6899-usb.dtsi").read_text()
        errs += check_dts(dtsi, "mt6899-usb.dtsi")
        frag = (repo / "arch/arm64/configs"
                / "rodin-73-usb.config").read_text()
        for want in ("CONFIG_USB_MTU3=y", "CONFIG_USB_XHCI_MTK=m",
                     "CONFIG_PHY_MTK_XSPHY=y"):
            if want not in frag:
                errs.append(f"config: sem {want}")
        if re.search(r"(?m)^CONFIG_USB_DWC3=[ym]", frag):
            errs.append("config: DWC3 ligado (rodin e MTU3)")
        # fonte da lane == fonte do repo (sem divergencia)
        repo_c = (repo / "drivers/usb/host"
                  / "rodin-mt6899-usb.c").read_bytes()
        if repo_c != src.read_bytes():
            errs.append("src .c diverge do repo")
    if a.obj:
        obj = Path(a.obj)
        if not obj.is_file():
            errs.append(f"objeto ausente {obj}")
        else:
            hdr_out = subprocess.run(
                ["readelf", "-h", str(obj)], capture_output=True,
                text=True).stdout
            if "AArch64" not in hdr_out or "REL" not in hdr_out:
                errs.append("objeto nao e ELF REL AArch64")
            syms = subprocess.run(
                ["readelf", "-sW", str(obj)], capture_output=True,
                text=True).stdout
            for s in ("rodin_usb_probe", "rodin_usb_driver"):
                if s not in syms:
                    errs.append(f"objeto sem simbolo {s}")
            undef = sorted(set(re.findall(
                r"UND\s+(\w+)", syms)))
            if undef != ["dev_info"]:
                errs.append(f"undefined {undef} != [dev_info] "
                            "(API de HW vazou)")
            strs = subprocess.run(
                ["strings", str(obj)], capture_output=True,
                text=True).stdout
            for s in ("mediatek,mt6899-rodin-usb",
                      "usb fail-closed"):
                if s not in strs:
                    errs.append(f"objeto sem string {s!r}")
    if a.obj_b64:
        import base64
        import hashlib
        raw = base64.b64decode(
            Path(a.obj_b64).read_text().strip())
        print(f"obj-b64: {len(raw)}B sha256="
              f"{hashlib.sha256(raw).hexdigest()}")
        if raw[:4] != b"\x7fELF" or raw[4] != 2 or \
                int.from_bytes(raw[16:18], "little") != 1 or \
                int.from_bytes(raw[18:20], "little") != 183:
            errs.append("obj-b64 nao e ELF64 REL AArch64")
        for s in (b"rodin_usb_probe", b"rodin_usb_driver",
                  b"dev_info", b"mediatek,mt6899-rodin-usb",
                  b"usb fail-closed"):
            if s not in raw:
                errs.append(f"obj-b64 sem {s!r}")
        for s in (b"clk_prepare_enable", b"phy_power_on",
                  b"usb_add_hcd", b"dwc3"):
            if s in raw:
                errs.append(f"obj-b64 com proibido {s!r}")
    for e in errs:
        print(f"FAIL: {e}")
    if errs:
        return 1
    print("PASS: rodin-mt6899-usb compile-only MTU3 wiring "
          "default-n probe=-ENODEV DTS 5/5 disabled DWC3 off "
          "NAO-FLASHABLE HW=0")
    return 0


if __name__ == "__main__":
    sys.exit(main())
