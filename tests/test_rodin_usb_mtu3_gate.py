#!/usr/bin/env python3
"""Host test lane 07: gate ordenado USB MTU3 + mutantes RED/GREEN.

Compila include/rodin/usb_mtu3_gate.h no host (sem kernel) e
varre exaustivamente enabled x foreign x 4096 mascaras:
decide nunca 0, etapa respeita xsphy->mtu3->xhci->impl.
Mutantes (header e arvore) tem que ser REJEITADOS (RED);
arvore limpa tem que PASSAR (GREEN).
Uso: test_rodin_usb_mtu3_gate.py [repo-root]
"""
import importlib.util
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 and \
    Path(sys.argv[1]).is_dir() else Path(__file__).resolve().parents[1]

HARNESS = r"""
#include <stdio.h>
#include "usb_mtu3_gate.h"
int main(void) {
    unsigned m; int en, fo, bad = 0;
    if (RODIN_USB_REQ_XSPHY != 0x00fu) bad++;
    if (RODIN_USB_REQ_MTU3 != 0x1f0u) bad++;
    if (RODIN_USB_REQ_XHCI != 0xe00u) bad++;
    if (RODIN_USB_REQ_ALL != 0xfffu) bad++;
    for (en = 0; en < 2; en++) for (fo = 0; fo < 2; fo++)
    for (m = 0; m < (1u << 12); m++) {
        int r = rodin_usb_mtu3_decide(en, fo, m);
        enum rodin_usb_stage s = rodin_usb_stage_of(en, fo, m);
        u32 miss = rodin_usb_missing_of(en, fo, m);
        if (r == 0) bad++;
        if (!en || fo) { if (s != RODIN_USB_STAGE_DISABLED || r != -ENODEV) bad++; continue; }
        if ((m & RODIN_USB_REQ_XSPHY) != RODIN_USB_REQ_XSPHY) {
            if (s != RODIN_USB_STAGE_WAIT_XSPHY || r != -EPROBE_DEFER) bad++;
            if (miss != (RODIN_USB_REQ_XSPHY & ~m) || !miss) bad++;
        } else if ((m & RODIN_USB_REQ_MTU3) != RODIN_USB_REQ_MTU3) {
            if (s != RODIN_USB_STAGE_WAIT_MTU3 || r != -EPROBE_DEFER) bad++;
            if (miss != (RODIN_USB_REQ_MTU3 & ~m) || !miss) bad++;
        } else if ((m & RODIN_USB_REQ_XHCI) != RODIN_USB_REQ_XHCI) {
            if (s != RODIN_USB_STAGE_WAIT_XHCI || r != -EPROBE_DEFER) bad++;
            if (miss != (RODIN_USB_REQ_XHCI & ~m) || !miss) bad++;
        } else {
            if (s != RODIN_USB_STAGE_WAIT_IMPL || r != -ENODEV || miss) bad++;
        }
    }
    /* bit fora do pin = forma inventada: DISABLED/-ENODEV,
       nunca DEFER (lane4 drivers-offline-2143) */
    {
        unsigned bad_masks[4] = { 1u << 12, 1u << 31,
            RODIN_USB_REQ_ALL | (1u << 12),
            RODIN_USB_REQ_XSPHY | (1u << 20) };
        int k;
        for (k = 0; k < 4; k++) {
            if (rodin_usb_stage_of(1, 0, bad_masks[k])
                    != RODIN_USB_STAGE_DISABLED) bad++;
            if (rodin_usb_mtu3_decide(1, 0, bad_masks[k])
                    != -ENODEV) bad++;
            if (rodin_usb_missing_of(1, 0, bad_masks[k])) bad++;
        }
    }
    /* ordem: mtu3+xhci completos sem xsphy param na etapa 1 */
    if (rodin_usb_stage_of(1, 0, RODIN_USB_REQ_MTU3|RODIN_USB_REQ_XHCI)
            != RODIN_USB_STAGE_WAIT_XSPHY) bad++;
    if (bad) { printf("HARNESS-FAIL bad=%d\n", bad); return 1; }
    printf("HARNESS-OK 16384 combos decide!=0 ordem xsphy<mtu3<xhci<impl\n");
    return 0;
}
"""

FILES = [
    "include/rodin/usb_mtu3_gate.h",
    "drivers/usb/host/rodin-mt6899-usb.c",
    "drivers/usb/host/Kconfig",
    "drivers/phy/mediatek/phy-mtk-xsphy-mt6899.c",
    "drivers/phy/mediatek/Kconfig.mt6899-xsphy",
    "Documentation/devicetree/bindings/usb/mediatek,mt6899-mtu3.yaml",
    "Documentation/devicetree/bindings/usb/mediatek,mt6899-xhci.yaml",
    "Documentation/devicetree/bindings/phy/mediatek,mt6899-xsphy.yaml",
    "arch/arm64/configs/rodin-73-usb.config",
    "arch/arm64/boot/dts/mediatek/mt6899-usb.dtsi",
]


def run_harness(hdr_text, td):
    (td / "usb_mtu3_gate.h").write_text(hdr_text)
    (td / "h.c").write_text(HARNESS)
    cc = shutil.which("cc") or shutil.which("gcc") or shutil.which("clang")
    if not cc:
        return None, "sem compilador host"
    r = subprocess.run([cc, "-std=c11", "-Wall", "-Wextra", "-Werror",
                        "-I", str(td), str(td / "h.c"), "-o", str(td / "h")],
                       capture_output=True, text=True)
    if r.returncode:
        return False, r.stderr[:300]
    r = subprocess.run([str(td / "h")], capture_output=True, text=True)
    return r.returncode == 0, (r.stdout + r.stderr).strip()


def load_checker():
    spec = importlib.util.spec_from_file_location(
        "gate", ROOT / "scripts/check-rodin-usb-mtu3-gate.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    fails = []
    hdr = (ROOT / "include/rodin/usb_mtu3_gate.h").read_text()
    with tempfile.TemporaryDirectory() as t:
        td = Path(t)
        ok, msg = run_harness(hdr, td)
        print(("GREEN " if ok else "RED   ") + f"harness limpo: {msg}")
        if not ok:
            fails.append("harness limpo")
        mutants = {
            "ordem mtu3 antes de xsphy": hdr.replace(
                "RODIN_USB_REQ_XSPHY) != RODIN_USB_REQ_XSPHY",
                "RODIN_USB_REQ_MTU3) != RODIN_USB_REQ_MTU3", 1),
            "vbus fora do REQ_MTU3": hdr.replace(
                "RODIN_USB_DEP_MTU3_VBUS |", "", 1),
            "decide retorna 0 no impl": hdr.replace(
                "default:\n\t\treturn -ENODEV;\n\t}\n}\n\n#endif",
                "default:\n\t\treturn 0;\n\t}\n}\n\n#endif"),
            "bit inventado aceito": hdr.replace(
                "(present & ~RODIN_USB_REQ_ALL)",
                "0", 1),
            "foreign aceito": hdr.replace(
                "if (!enabled || foreign_controller ||",
                "if (!enabled || (foreign_controller && 0) ||", 1),
        }
        for name, mut in mutants.items():
            if mut == hdr:
                print(f"RED   mutante nao aplicado: {name}")
                fails.append(name)
                continue
            ok, msg = run_harness(mut, td)
            print(("GREEN " if not ok else "RED   ") +
                  f"mutante header rejeitado [{name}]: {msg[:90]}")
            if ok:
                fails.append(f"mutante header passou: {name}")

    checker = load_checker()
    errs = checker.validate(ROOT)
    print(("GREEN " if not errs else "RED   ") +
          f"checker arvore limpa: {errs or 'sem erros'}")
    if errs:
        fails.append("checker limpo")

    tree_mutants = [
        ("DTS flip okay", "arch/arm64/boot/dts/mediatek/mt6899-usb.dtsi",
         'status = "disabled";', 'status = "okay";'),
        ("binding mtu3 sem vbus no gate",
         "Documentation/devicetree/bindings/usb/mediatek,mt6899-mtu3.yaml",
         "        - vbus-supply\n", ""),
        ("binding xsphy sem vusb33 no gate",
         "Documentation/devicetree/bindings/phy/mediatek,mt6899-xsphy.yaml",
         "        - vusb33-supply\n", ""),
        ("config DWC3 ligado", "arch/arm64/configs/rodin-73-usb.config",
         "# CONFIG_USB_DWC3 is not set", "CONFIG_USB_DWC3=y"),
        ("Kconfig default y", "drivers/usb/host/Kconfig",
         "\tdefault n", "\tdefault y"),
        ("Kconfig sem anti-DWC3", "drivers/usb/host/Kconfig",
         " && !USB_DWC3", ""),
        ("xsphy fallback disputado",
         "drivers/phy/mediatek/phy-mtk-xsphy-mt6899.c",
         '{ .compatible = "mediatek,mt6899-xsphy" },',
         '{ .compatible = "mediatek,mt6899-xsphy" },\n'
         '\t{ .compatible = "mediatek,xsphy" },'),
        ("probe compatible DWC3",
         "drivers/usb/host/rodin-mt6899-usb.c",
         '{ .compatible = "mediatek,mt6899-rodin-usb" },',
         '{ .compatible = "snps,dwc3" },'),
    ]
    for name, rel, old, new in tree_mutants:
        with tempfile.TemporaryDirectory() as t:
            td = Path(t)
            for f in FILES:
                dst = td / f
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(ROOT / f, dst)
            p = td / rel
            txt = p.read_text()
            if old not in txt:
                print(f"RED   mutante nao aplicado: {name}")
                fails.append(name)
                continue
            p.write_text(txt.replace(old, new, 1))
            errs = checker.validate(td)
            print(("GREEN " if errs else "RED   ") +
                  f"mutante arvore rejeitado [{name}]: "
                  f"{errs[0][:90] if errs else 'PASSOU'}")
            if not errs:
                fails.append(f"mutante arvore passou: {name}")

    if fails:
        print(f"FAIL: {fails}")
        return 1
    print("PASS: gate MTU3 host exaustivo + 13 mutantes RED, "
          "limpo GREEN NAO-FLASHABLE HW=0")
    return 0


import unittest


class UsbMtu3Gate(unittest.TestCase):
    def test_gate_exaustivo_e_mutantes(self):
        self.assertEqual(main(), 0)


if __name__ == "__main__":
    sys.exit(main())
