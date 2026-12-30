#!/usr/bin/env python3
"""Guard lane 24: MTU3 + mtk-xhci role/VBUS/PHY fail-closed.

NAO-FLASHABLE, HW=0, sem flip, sem credito novo (teto parcial
usb:driver/build). Exige, no esqueleto existente (sem segundo
driver MTU3/xHCI): gate rodin_usb_role_decide com os 6 gates
fechados antes do unico return, zero MMIO/IRQ/DMA/VBUS/role/
gadget/clk/phy/regulator, DTS 5/5 disabled sem provider props,
objeto itemizado rodin-mt6899-usb.o no Makefile, Kconfig
default n e fragmento MTU3/xhci-mtk sem DWC3/RODIN ligados.
Objeto compilado so com --obj (readelf); sem --obj imprime
OBJETO-NAO-PROVADO e nao alega build.
Uso: check-rodin-usb-mtu3-xhci-guard.py [--repo PATH] [--obj PATH]
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

FORBIDDEN = [
    "ioremap", "readl", "writel", "request_irq", "dma_alloc",
    "clk_get", "clk_prepare_enable", "clk_enable", "phy_get",
    "phy_init", "phy_power_on", "regulator_get",
    "regulator_enable", "usb_role_switch_register",
    "usb_role_switch_set_role", "extcon", "gpio_set_value",
    "usb_add_hcd", "usb_create_hcd", "xhci_plat_probe",
    "mtu3_probe", "usb_gadget_register_driver",
    "platform_get_resource", "devm_", "reset_control_deassert",
]
GATE_CALL = ("rodin_usb_role_decide(enabled, false, false, false,\n"
             "\t\t\t\t    false, false)")


def strip_c(text):
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    return re.sub(r"//[^\n]*", " ", text)


def returns_of(code):
    return [re.sub(r"\s+", "", e)
            for e in re.findall(r"\breturn\b([^;]*);", code)]


def check(repo):
    errs = []
    src = (repo / "drivers/usb/host/rodin-mt6899-usb.c").read_text()
    hdr = (repo / "include/rodin/usb_role_gate.h").read_text()
    dts = (repo / "arch/arm64/boot/dts/mediatek"
           / "mt6899-usb.dtsi").read_text()
    mk = (repo / "drivers/usb/host/Makefile").read_text()
    kc = (repo / "drivers/usb/host/Kconfig").read_text()
    cfg = (repo / "arch/arm64/configs"
           / "rodin-73-usb.config").read_text()

    code = strip_c(src)
    if src.count(GATE_CALL) != 1:
        errs.append("probe: gate role/VBUS exato x1 ausente "
                    "(provider assumido ou gate removido)")
    if "#include <rodin/usb_mtu3_gate.h>" not in src:
        errs.append("probe: sem include usb_mtu3_gate.h (ordem)")
    if src.count("rodin_usb_mtu3_decide(enabled, foreign, present)") != 1:
        errs.append("probe: decide ordenado xsphy->mtu3->xhci != x1")
    if "#include <rodin/usb_role_gate.h>" not in src:
        errs.append("probe: sem include usb_role_gate.h")
    if returns_of(code) != ["ret"]:
        errs.append(f"probe: returns {returns_of(code)} != [ret]")
    gate_at = code.find("rodin_usb_role_decide")
    ret_at = code.find("return ret;")
    if gate_at < 0 or ret_at < 0 or gate_at > ret_at:
        errs.append("probe: gate depois do return (ordem furada)")
    for tok in FORBIDDEN:
        if tok in code:
            errs.append(f"probe: proibido {tok} antes/sem provider")
    if "##" in code or re.search(r"(?m)^\s*#\s*define\b", code):
        errs.append("probe: macro/token-paste proibido")
    if code.count("mediatek,mt6899-rodin-usb") != 1:
        errs.append("probe: compatible esqueleto != x1 (duplicado?)")
    for dup in ("mediatek,mt6899-mtu3", "mediatek,mtk-xhci"):
        if dup in code:
            errs.append(f"probe: {dup} no esqueleto = segundo "
                        "driver controller proibido")

    hcode = strip_c(hdr)
    if returns_of(hcode) != ["-ENODEV"]:
        errs.append(f"usb_role_gate.h: returns "
                    f"{returns_of(hcode)} != [-ENODEV]")
    params = re.search(r"rodin_usb_role_decide\(([^)]*)\)\s*\{",
                       hcode)
    want = ["enabled", "has_clk", "has_phy", "has_vbus",
            "has_role", "has_power"]
    got = (re.findall(r"bool\s+(\w+)", params.group(1))
           if params else [])
    if got != want:
        errs.append(f"usb_role_gate.h: params {got} != {want}")
    for tok in FORBIDDEN:
        if tok in hcode:
            errs.append(f"usb_role_gate.h: proibido {tok}")

    dcode = strip_c(dts)
    if dcode.count('status = "disabled";') != 5:
        errs.append("dts: disabled != 5")
    if 'status = "okay";' in dcode:
        errs.append("dts: status okay = flip proibido")
    for tok in ("mediatek,mt6899-mtu3", "mediatek,mtu3",
                "mediatek,mtk-xhci", "mediatek,mt6899-xsphy", "mediatek,xsphy"):
        if tok not in dcode:
            errs.append(f"dts: sem compatible {tok}")
    for prop in ("phys =", "clocks =", "power-domains =",
                 "vbus-supply", "usb-role-switch", "extcon"):
        if prop in dcode:
            errs.append(f"dts: provider prop {prop!r} com no "
                        "disabled (meio-ligado)")

    lines = [ln.strip() for ln in mk.splitlines()
             if ln.strip() and not ln.strip().startswith("#")]
    if lines != ["obj-$(CONFIG_RODIN_MT6899_USB) += "
                 "rodin-mt6899-usb.o"]:
        errs.append(f"makefile: objeto itemizado {lines} != "
                    "[rodin-mt6899-usb.o gated]")
    if re.findall(r"(?m)^\tdefault\s+(\S+)", kc) != ["n"]:
        errs.append("kconfig: defaults != [n]")
    for want in ("CONFIG_USB_MTU3=y", "CONFIG_USB_XHCI_MTK=m",
                 "# CONFIG_RODIN_MT6899_USB is not set"):
        if want not in cfg.splitlines():
            errs.append(f"config: sem linha exata {want!r}")
    if re.search(r"(?m)^CONFIG_USB_DWC[23]=[ym]", cfg):
        errs.append("config: DWC ligado (rodin e MTU3/xhci)")
    return errs


def check_obj(obj):
    errs = []
    hdr = subprocess.run(["readelf", "-h", str(obj)],
                         capture_output=True, text=True)
    if hdr.returncode or "AArch64" not in hdr.stdout \
            or "REL" not in hdr.stdout:
        errs.append("obj: nao e ELF REL AArch64")
    sym = subprocess.run(["readelf", "-sW", str(obj)],
                         capture_output=True, text=True)
    for s in ("rodin_usb_probe", "rodin_usb_driver"):
        if s not in sym.stdout:
            errs.append(f"obj: sem simbolo exato {s}")
    undef = sorted(set(re.findall(r"UND\s+(\w+)", sym.stdout)))
    if undef != ["dev_info", "of_property_present"]:
        errs.append(f"obj: undefined {undef} != "
                    "[dev_info, of_property_present]")
    return errs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=".")
    ap.add_argument("--obj")
    a = ap.parse_args()
    errs = check(Path(a.repo))
    if a.obj:
        errs += check_obj(Path(a.obj))
    else:
        print("OBJETO-NAO-PROVADO: sem --obj, build nao alegada")
    for e in errs:
        print(f"FAIL: {e}")
    if errs:
        return 1
    print("PASS: mtu3/xhci role/VBUS/PHY gate fechado, DTS 5/5 "
          "disabled, objeto itemizado rodin-mt6899-usb.o, "
          "NAO-FLASHABLE HW=0 teto parcial sem credito")
    return 0


if __name__ == "__main__":
    sys.exit(main())
