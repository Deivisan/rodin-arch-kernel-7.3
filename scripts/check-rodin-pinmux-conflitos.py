#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Fail-closed pinmux conflict audit for rodin (MT6899), Linux 7.3.

NAO-FLASHABLE, HW=0. Source-level only: reads DTS/pinfunc, writes nothing.

Usage: check-rodin-pinmux-conflitos.py [tree-root]   (default: repo root
two levels above this script, i.e. scripts/ -> root)

Passes only if ALL hold (missing file/pattern is FAIL, never skip):
  1. Zero pinctrl-N properties outside comments in every mediatek
     .dts/.dtsi (no consumer references a pinmux group).
  2. &pio stays status="disabled" in mt6899.dtsi (node), in
     mt6899-pinmux.dtsi and in mt6899-rodin.dts; no &pio "okay".
  3. No pin is claimed by two pinmux groups (PINMUX_GPIO<n> unique
     across mt6899-pinmux.dtsi) and every macro used exists in
     include/dt-bindings/pinctrl/mt6899-pinfunc.h.
  4. GPIO143/144 conflict stays fenced, owner UNDECIDED:
     - i2c3-pins claims 143=SCL3 / 144=SDA3 (NFC bus);
     - mt6899-pcie.dtsi still documents the vendor claim
       GPIO143/144/145 = pcie0 PERSTN/CLKREQN (+ IRQ145 wake);
     - pinfunc offers NO PERSTN/CLKREQN function on 143/144/145
       (vendor use would be plain-GPIO func0 -- unverified);
     - no pcie pinmux group and no second claim on 143/144/145;
     - pcie0/pcie1/pciephy0/pciephy1/pcie-eint, i2c3 and nfc_nxp
       all status="disabled" (incl. rodin board overrides).
     Flipping either side to "okay" or adding the other side's
     group must fail here until the board owner is measured on
     vendor DTS/hardware and recorded -- do not invent an owner.
  5. Known latent double-claims stay omitted: no msdc1 group
     (GPIO73 = touch avdd), no ANTSEL group (GPIO11-14 =
     fingerprint SPI2), no i2c10 group (two pinfunc options,
     board choice unmeasured).
"""
import re
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else \
    Path(__file__).resolve().parent.parent
DTS = ROOT / "arch/arm64/boot/dts/mediatek"
PINFUNC = ROOT / "include/dt-bindings/pinctrl/mt6899-pinfunc.h"

fails = []


def check(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond:
        fails.append(msg)


def read(p):
    if not p.is_file():
        check(False, f"missing {p.relative_to(ROOT)}")
        return ""
    return p.read_text()


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


files = sorted(DTS.glob("*.dts")) + sorted(DTS.glob("*.dtsi"))
check(bool(files), f"{len(files)} dts/dtsi files under mediatek/")
raw = {p.name: read(p) for p in files}
code = {n: strip_comments(t) for n, t in raw.items()}
pinfunc = read(PINFUNC)
pinmux_raw = raw.get("mt6899-pinmux.dtsi", "")
pinmux = code.get("mt6899-pinmux.dtsi", "")
pcie_raw = raw.get("mt6899-pcie.dtsi", "")
pcie = code.get("mt6899-pcie.dtsi", "")
rodin = code.get("mt6899-rodin.dts", "")

# 1. zero pinctrl-N consumers
consumers = [n for n, t in code.items()
             if re.search(r"\bpinctrl-\d+\s*=", t)]
check(not consumers, f"zero pinctrl-N properties (found: {consumers})")

# 2. pio disabled everywhere it is touched
for name in ("mt6899.dtsi", "mt6899-pinmux.dtsi", "mt6899-rodin.dts"):
    m = re.search(r"(?:pio:\s*pinctrl@10005000|&pio)\s*\{(.*?)\n\};",
                  code.get(name, ""), re.S)
    check(bool(m) and 'status = "disabled"' in m.group(1)
          and '"okay"' not in m.group(1),
          f"{name}: pio status=disabled")
check(not any(re.search(r"&pio\s*\{[^}]*status\s*=\s*\"okay\"", t, re.S)
              for t in code.values()), "no &pio status=okay anywhere")

# 3. no double-claim among pinmux groups; macros exist
claims = re.findall(r"PINMUX_GPIO(\d+)__FUNC_([A-Z0-9_]+)", pinmux)
pins = [int(n) for n, _ in claims]
dups = sorted({n for n in pins if pins.count(n) > 1})
groups = re.findall(r"^\t(\w+): [\w-]+ \{", pinmux, re.M)
check(not dups, f"no pin in two groups ({len(groups)} groups, "
                f"{len(pins)} pins, dups={dups})")
missing = [f"GPIO{n}_{f}" for n, f in claims
           if f"#define PINMUX_GPIO{n}__FUNC_{f} " not in pinfunc]
check(not missing, f"every pinmux macro defined in pinfunc (missing={missing})")

# 4. GPIO143/144 i2c3-NFC x PCIe PERSTN/CLKREQN fence
check(("143", "SCL3") in claims and ("144", "SDA3") in claims,
      "i2c3-pins claims GPIO143=SCL3 GPIO144=SDA3 (NFC side, described)")
check("GPIO143/144/145" in pcie_raw and "PERSTN/CLKREQN" in pcie_raw,
      "pcie fragment still documents vendor GPIO143/144/145 PERSTN/CLKREQN claim")
check(not re.search(r"PINMUX_GPIO14[345]__FUNC_\w*(PERST|CLKREQ)", pinfunc),
      "pinfunc has no PERSTN/CLKREQN func on 143/144/145 (GPIO-func0 unverified)")
extra = [c for c in claims if c[0] in ("143", "144", "145")
         and c not in (("143", "SCL3"), ("144", "SDA3"))]
check(not extra, f"no second claim on GPIO143/144/145 (extra={extra})")
check("pcie" not in pinmux.lower(), "no pcie pinmux group described")
for label in ("pcie0", "pcie1", "pciephy0", "pciephy1"):
    m = re.search(rf"{label}: [\w@]+ \{{(.*?)\n\}};", pcie, re.S)
    check(bool(m) and 'status = "disabled"' in m.group(1)
          and '"okay"' not in m.group(1),
          f"{label} status=disabled")
check('compatible = "mediatek,pcie-eint-wake"' in pcie
      and pcie.count('status = "disabled"') >= 5,
      "pcie-eint (IRQ145 wake) status=disabled")
for label in ("i2c3", "nfc_nxp"):
    m = re.search(rf"&{label} \{{(.*?)\}};", rodin, re.S)
    check(bool(m) and 'status = "disabled"' in m.group(1)
          and '"okay"' not in m.group(1),
          f"rodin override &{label} status=disabled")

# 5. latent double-claims stay omitted
for bad in ("msdc1", "antsel", "i2c10"):
    check(bad not in pinmux.lower(),
          f"no {bad} pinmux group (latent double-claim stays omitted)")

if fails:
    print(f"\nFAIL: {len(fails)} check(s) -- pinmux conflict fence broken")
    sys.exit(1)
print("\nverify OK: zero pinctrl-N, pio disabled, no double-claim; "
      "GPIO143/144 owner UNDECIDED (i2c3-NFC described, PCIe fenced off)")
