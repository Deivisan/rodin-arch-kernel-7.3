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
Lane05 noite-1050: parsing estrito (returns exatos sem
comentarios, Kconfig defaults==[n] sem select/imply, Makefile
allowlist de 1 linha) -- substring deixava passar return (0);,
return 0 ;, default y antes do n e obj-y sempre built-in.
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
    "return 0;",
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


def strip_c_comments(text):
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    return re.sub(r"//[^\n]*", " ", text)


def returns_of(code):
    """Expressoes de todo `return ...;`, normalizadas.

    Substring nao basta: `return 0 ;` e `return (0);` escapavam
    do proibido literal `return 0;`/`return 0` e ligavam o probe.
    """
    return [re.sub(r"\s+", "", expr)
            for expr in re.findall(r"\breturn\b([^;]*);", code)]


def check_src(text, label):
    errs = []
    for tok in ("NAO-FLASHABLE", "HW=0", "mediatek,mt6899-rodin-usb",
                "rodin_usb_probe_decide(enabled, false, false)",
                "#include <rodin/usb_mtu3_gate.h>",
                "rodin_usb_mtu3_decide(enabled, foreign, present)",
                "for_each_property_of_node(np, prop)",
                "rodin_usb_of_match[0].compatible",
                'of_count_phandle_with_args(np, "clocks", "#clock-cells")',
                'of_count_phandle_with_args(np, "phys", "#phy-cells")',
                'of_parse_phandle(np, "power-domains", 0)',
                'of_parse_phandle(np, "vbus-supply", 0)',
                'of_parse_phandle(np, "usb-role-switch", 0)',
                'strcmp(str, "otg")',
                'strcmp(str, "high-speed")',
                "foreign = !shape_ok;",
                "defined(CONFIG_USB_DWC3)",
                "module_platform_driver(rodin_usb_driver)",
                'MODULE_LICENSE("GPL")'):
        if tok not in text:
            errs.append(f"{label}: sem {tok!r}")
    for tok in FORBIDDEN:
        if tok in text:
            errs.append(f"{label}: proibido {tok!r} (HW/flip)")
    code = strip_c_comments(text)
    # Unico return do esqueleto e o do probe, com o decide fechado.
    if returns_of(code) != ["ret"]:
        errs.append(f"{label}: returns {returns_of(code)} != [ret] "
                    "(probe fail-closed furado)")
    # Token-paste/macro esconderia clk_get/phy_* do FORBIDDEN.
    if "##" in code or re.search(r"(?m)^\s*#\s*define\b", code):
        errs.append(f"{label}: macro/token-paste proibido")
    if code.count(".probe = rodin_usb_probe") != 1:
        errs.append(f"{label}: .probe != rodin_usb_probe x1")
    # Anti-DWC3: so o #error de compilacao pode citar DWC3;
    # compatible DWC no match table = controller estrangeiro.
    if re.search(r'\.compatible\s*=\s*"[^"]*dwc', code, re.I):
        errs.append(f"{label}: compatible DWC (rodin e MTU3)")
    if code.count("CONFIG_USB_DWC3") != 2:
        errs.append(f"{label}: guarda anti-DWC3 != x2 (y+module)")
    # Forma DT inventada: foreign so nasce de !shape_ok; forjar
    # foreign=false apos a validacao reabria a cadeia p/ no fora
    # do pin (lane4 drivers-offline-2143).
    if len(re.findall(r"\bforeign\s*=", code)) != 2 or \
            code.count("foreign = !shape_ok;") != 1:
        errs.append(f"{label}: foreign forjavel (forma DT sem recusa)")
    if code.count("mediatek,mt6899-rodin-usb") != 1:
        errs.append(f"{label}: compatible rodin-usb != x1")
    return errs


def check_header(text):
    errs = []
    code = strip_c_comments(text)
    # Forma exata + sensores + USB + scan DT: returns pinados na
    # ordem. `return (0);` com um `if (0) return -ENODEV;` morto
    # mantinha a contagem antiga e ligava o decide.
    if returns_of(code) != [
            "n_compatible==1&&compatible_exact&&status_disabled"
            "&&!n_foreign_props&&!n_children",
            "-EINVAL", "-ENODEV", "-ENODEV",
            "name_ok&&rodin_dt_shape_exact(n_compatible,"
            "compatible_exact,status_disabled,n_foreign_props,"
            "n_children)"]:
        errs.append("failclosed_probe.h: returns "
                    f"{returns_of(code)} != pin forma/sensores/usb")
    m = re.search(r"rodin_usb_probe_decide\([^)]*\)\s*\{(.*?)\n\}",
                  code, flags=re.S)
    if not m or returns_of(m.group(1)) != ["-ENODEV"]:
        errs.append("failclosed_probe.h: usb decide != -ENODEV unico")
    if "##" in code:
        errs.append("failclosed_probe.h: token-paste proibido")
    defines = re.findall(r"(?m)^\s*#\s*define\s+(\S+)", code)
    if defines != ["RODIN_FAILCLOSED_PROBE_H"]:
        errs.append(f"failclosed_probe.h: defines {defines} "
                    "!= [include guard]")
    return errs


def check_kconfig(text):
    errs = []
    configs = re.findall(r"(?m)^config\s+(\S+)", text)
    if configs != ["RODIN_MT6899_USB"]:
        errs.append(f"Kconfig: configs {configs} "
                    "!= [RODIN_MT6899_USB]")
    # `default y` antes do `default n` vencia no Kconfig e a
    # substring antiga so via o `default n` presente.
    defaults = re.findall(r"(?m)^\tdefault\s+(\S+)", text)
    if defaults != ["n"]:
        errs.append(f"Kconfig: defaults {defaults} != [n] "
                    "(default-n furado)")
    if re.search(r"(?m)^\t(select|imply)\b", text):
        errs.append("Kconfig: select/imply proibido (religa alheio)")
    if not re.search(r"(?m)^\ttristate\b", text):
        errs.append("Kconfig: tristate ausente")
    # Ordem xsphy->mtu3/xhci explicita + anti-DWC3 no depends.
    if not re.search(r"(?m)^\tdepends on OF && USB_MTU3 && "
                     r"USB_XHCI_MTK && PHY_MTK_XSPHY_MT6899 && "
                     r"!USB_DWC3\s*$", text):
        errs.append("Kconfig: depends ordem/anti-DWC3 ausente")
    return errs


def check_makefile(text):
    # Linha extra `obj-y += rodin-mt6899-usb.o` built-in sempre,
    # furando o pin not-set do defconfig e sem gerar .ko (o
    # mini-build so reprova .ko com simbolo off). Allowlist exata.
    lines = [ln.strip() for ln in text.splitlines()
             if ln.strip() and not ln.strip().startswith("#")]
    want = ["obj-$(CONFIG_RODIN_MT6899_USB) += rodin-mt6899-usb.o"]
    if lines != want:
        return [f"Makefile: linhas {lines} != {want} "
                "(obj-y/ccflags furam o pin)"]
    return []


def check_dts(text, label):
    errs = []
    ndis = text.count('status = "disabled";')
    if ndis != 5:
        errs.append(f"{label}: status disabled x{ndis} != 5")
    if 'status = "okay";' in text:
        errs.append(f"{label}: status okay = flip proibido")
    for tok in ("mediatek,mt6899-mtu3", "mediatek,mtu3",
                "mediatek,mtk-xhci", "mediatek,mt6899-xsphy", "mediatek,xsphy"):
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
    errs += check_header(hdr.read_text())
    errs += check_makefile(mk.read_text())
    errs += check_kconfig(kc.read_text())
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
            hdr = subprocess.run(
                ["readelf", "-h", str(obj)], capture_output=True,
                text=True)
            if hdr.returncode != 0:
                errs.append(f"readelf -h rc={hdr.returncode} "
                            f"{hdr.stderr.strip()[:200]}")
            hdr_out = hdr.stdout
            if "AArch64" not in hdr_out or "REL" not in hdr_out:
                errs.append("objeto nao e ELF REL AArch64")
            sym = subprocess.run(
                ["readelf", "-sW", str(obj)], capture_output=True,
                text=True)
            if sym.returncode != 0:
                errs.append(f"readelf -sW rc={sym.returncode} "
                            f"{sym.stderr.strip()[:200]}")
            syms = sym.stdout
            for s in ("rodin_usb_probe", "rodin_usb_driver"):
                if s not in syms:
                    errs.append(f"objeto sem simbolo {s}")
            undef = sorted(set(re.findall(
                r"UND\s+(\w+)", syms)))
            if undef != ["dev_info", "of_property_present"]:
                errs.append(f"undefined {undef} != [dev_info] "
                            "(API de HW vazou)")
            strp = subprocess.run(
                ["strings", str(obj)], capture_output=True,
                text=True)
            if strp.returncode != 0:
                errs.append(f"strings rc={strp.returncode} "
                            f"{strp.stderr.strip()[:200]}")
            strs = strp.stdout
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
