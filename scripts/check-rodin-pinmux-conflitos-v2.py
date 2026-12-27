#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Fail-closed pinmux conflict audit v2, rodin MT6899, Linux 7.3.

NAO-FLASHABLE, HW=0. Source-level only: reads DTS/pinfunc, writes nothing.
Supersedes scripts/check-rodin-pinmux-conflitos.py (v1) by pinning the
exact claims and disabled nodes behind each latent conflict, instead of
only checking that a group-name string is absent:

  A. GPIO143/144 (+145): i2c3 SCL3/SDA3 (NFC bus, described) x vendor
     pcie0 PERSTN/CLKREQN claim on GPIO143/144/145 (documented in
     mt6899-pcie.dtsi, NOT described as a group). Owner UNDECIDED: the
     vendor claim does not say which pin is PERSTN vs CLKREQN, pinfunc
     offers no PERSTN/CLKREQN function on 143/144/145 (plain-GPIO func0
     would be unverified), and pinfunc's only PCIE_* functions sit on
     GPIO173/174/175 -- also unclaimed here. Do not invent an owner or
     a pin->signal mapping; flipping either side to "okay" or adding
     the other side's group must fail until measured on vendor DTS/HW.
  B. ANTSEL x spi2 fingerprint: GPIO11-14 described as SPI2_CLK/CSB/
     MI/MO; pinfunc also offers ANT_SEL18-21 (func4) on the same pins
     and vendor connfem ANTSEL groups touched GPIO13/14 + 173-186
     (mt6899-connsys.dtsi header). No ANT_SEL function may be claimed,
     GPIO173-186 stay unclaimed, connfem/consys/wifi/bt and
     spi2/fingerprint nodes stay disabled. Owner of ANTSEL on rodin
     is NOT decided here (fingerprint described, ANTSEL omitted).
  C. GPIO73 touch avdd x msdc1: GPIO73 described as plain GPIO73
     (touch avdd), GPIO72 as GPIO72 (display) -- pinfunc MSDC1_CLK/
     CMD sit on exactly 72/73, MSDC1_DAT0-3 on 74-77. No MSDC1
     function may be claimed, 74-77 stay unclaimed, mmc1/mmc2 and
     touch nodes stay disabled. msdc1 owner NOT decided (vendor mmc1
     is disabled there too; touch described, msdc1 omitted).

Global fences: zero pinctrl-N/pinctrl-names properties outside comments
in every mediatek .dts/.dtsi, &pio status="disabled" in mt6899.dtsi,
mt6899-pinmux.dtsi and mt6899-rodin.dts, no pin in two pinmux groups
(claims are scanned in EVERY fragment, not only mt6899-pinmux.dtsi --
a rival group appended to mt6899-pcie/connsys.dtsi must fail too),
every macro used exists in pinfunc, and no <&pio N ...> GPIO phandle
in code for any conflict pin (comment mentions do not count).
Disabled fences cover EVERY occurrence of a node/override, in every
fragment: DTS applies later overrides over earlier ones, so a second
&i2c3/&connfem/... { status = "okay"; } appended anywhere (the classic
mutation) must fail even though the first block stays disabled.
GPIO111/112 (pinfunc ANT_SEL20/21 second option, connsys header) stay
unclaimed like GPIO173-186 until the ANTSEL pin set is measured; the
UNDECIDED documentation itself is fenced (deleting it fails).

Usage: check-rodin-pinmux-conflitos-v2.py [tree-root]
Missing file/pattern is FAIL, never skip.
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


def blocks(code, header_re):
    """Brace-counted bodies of ALL nodes matching header_re."""
    out = []
    for m in re.finditer(header_re + r"\s*\{", code):
        depth, i = 1, m.end()
        while i < len(code) and depth:
            depth += {"{": 1, "}": -1}.get(code[i], 0)
            i += 1
        out.append(code[m.end():i - 1] if depth == 0 else None)
    return out


def disabled(code, header_re, label):
    bodies = blocks(code, header_re)
    check(bool(bodies) and all(
        b is not None and 'status = "disabled"' in b
        and '"okay"' not in b for b in bodies),
        f"{label} status=disabled (all {len(bodies)} block(s))")


files = sorted(DTS.glob("*.dts")) + sorted(DTS.glob("*.dtsi"))
check(bool(files), f"{len(files)} dts/dtsi files under mediatek/")
raw = {p.name: read(p) for p in files}
code = {n: strip_comments(t) for n, t in raw.items()}
pinfunc = read(PINFUNC)
pinmux = code.get("mt6899-pinmux.dtsi", "")
rodin = code.get("mt6899-rodin.dts", "")

# Global: zero pinctrl-N consumers, pio disabled, no double-claim.
consumers = [n for n, t in code.items()
             if re.search(r"\bpinctrl-(?:\d+|names)\s*=", t)]
check(not consumers,
      f"zero pinctrl-N/pinctrl-names properties (found: {consumers})")
# Later DTS overrides win: no fenced label may be flipped to okay by a
# duplicate &label block in ANY fragment, not only its home file.
FENCED_LABELS = ("pio", "i2c3", "nfc_nxp", "pcie0", "pcie1", "pciephy0",
                 "pciephy1", "pcie_eint", "consys", "wifi", "bt",
                 "connfem", "xiaomi_fingerprint", "goodix_fp", "spi2",
                 "spi1", "goodix_touch", "mmc1", "mmc2")
for label in FENCED_LABELS:
    flipped = [n for n, t in code.items()
               for b in blocks(t, rf"&{label}(?![\w-])")
               if b is None or '"okay"' in b]
    check(not flipped,
          f"no duplicate &{label} override to okay anywhere "
          f"(found: {flipped})")
disabled(code.get("mt6899.dtsi", ""), r"pio:\s*pinctrl@10005000",
         "mt6899.dtsi pio")
disabled(pinmux, r"&pio", "mt6899-pinmux.dtsi &pio")
disabled(rodin, r"&pio", "mt6899-rodin.dts &pio")
check(not any(re.search(r"&pio\s*\{[^}]*status\s*=\s*\"okay\"", t, re.S)
              for t in code.values()), "no &pio status=okay anywhere")

# Claims in every fragment: a rival group hidden outside
# mt6899-pinmux.dtsi is still a claim on the pin.
claims = [(n, f) for t in code.values()
          for n, f in re.findall(r"PINMUX_GPIO(\d+)__FUNC_([A-Z0-9_]+)", t)]
pin_groups = [g for t in code.values()
              for g in re.findall(r"\b\w+:\s*([\w-]*-pins)\s*\{", t)]
claim_set = {(int(n), f) for n, f in claims}
pins = [int(n) for n, _ in claims]
dups = sorted({n for n in pins if pins.count(n) > 1})
groups = re.findall(r"^\t(\w+): [\w-]+ \{", pinmux, re.M)
check(not dups, f"no pin in two groups ({len(groups)} groups, "
                f"{len(pins)} pins, dups={dups})")
missing = [f"GPIO{n}_{f}" for n, f in claims
           if f"#define PINMUX_GPIO{n}__FUNC_{f} " not in pinfunc]
check(not missing, f"every pinmux macro defined in pinfunc (missing={missing})")

conflict_pins = ({11, 12, 13, 14, 72, 73, 74, 75, 76, 77, 111, 112,
                  143, 144, 145} | set(range(173, 187)))
# Excecao exata (noite-0753 caca3b lane04): os 2 shape DTS de
# staging p/ dtc (panel disabled, stub pio local, fora da serie e
# de Makefile) copiam o dvdd-gpios=<&pio 72 0> do patch 0121.
# So (arquivo,pin) exatos; outro pin no shape ou 72 fora dele
# segue FAIL -- a cerca nao afrouxa p/ a arvore real.
SHAPE_DVDD = {("mt6899-rodin-display-ports-shape.dts", 72),
              ("mt6899-rodin-panel-o10-shape.dts", 72)}
phandles = [(n, int(p)) for n, t in code.items()
            for p in re.findall(r"<&pio\s+(\d+)\b", t)
            if int(p) in conflict_pins
            and (n, int(p)) not in SHAPE_DVDD]
check(not phandles, f"no <&pio N> phandle on conflict pins (found: {phandles})")


def exact_claims(expected, label):
    got = {(n, f) for n, f in claim_set if n in expected}
    check(got == {(n, f) for n, f in expected.items()},
          f"{label}: exact claims {sorted(expected.items())} (got {sorted(got)})")


def unclaimed(pin_set, label):
    got = sorted(pin_set & set(pins))
    check(not got, f"{label}: pins {sorted(pin_set)} unclaimed (got {got})")


# A. GPIO143/144/145 i2c3-NFC x PCIe PERSTN/CLKREQN, owner UNDECIDED.
exact_claims({143: "SCL3", 144: "SDA3"}, "A i2c3-pins")
unclaimed({145}, "A GPIO145 (pcie wake side)")
pcie_raw = raw.get("mt6899-pcie.dtsi", "")
check("GPIO143/144/145" in pcie_raw and "PERSTN/CLKREQN" in pcie_raw,
      "A pcie fragment still documents vendor GPIO143/144/145 claim")
check(not re.search(r"PINMUX_GPIO14[345]__FUNC_\w*(PERST|CLKREQ)", pinfunc),
      "A pinfunc has no PERSTN/CLKREQN func on 143/144/145")
pcie_funcs = sorted(re.findall(r"#define (PINMUX_GPIO\d+__FUNC_PCIE_\w+)",
                               pinfunc))
check(pcie_funcs == ["PINMUX_GPIO173__FUNC_PCIE_PERSTN",
                     "PINMUX_GPIO174__FUNC_PCIE_WAKEN",
                     "PINMUX_GPIO175__FUNC_PCIE_CLKREQN"],
      f"A pinfunc PCIE_* funcs only on 173/174/175 (got {pcie_funcs})")
check(not any(f.startswith("PCIE_") for _, f in claim_set),
      "A no PCIE_* function claimed in pinmux")
check(not any("pcie" in g for g in pin_groups),
      f"A no pcie pinmux group described (groups={pin_groups})")
pcie = code.get("mt6899-pcie.dtsi", "")
for label in ("pcie0", "pcie1", "pciephy0", "pciephy1"):
    disabled(pcie, rf"{label}: [\w@]+", f"A {label}")
disabled(pcie, r"pcie_eint: pcie-eint", "A pcie-eint (IRQ145 wake)")
nfc = code.get("mt6899-nfc.dtsi", "")
disabled(nfc, r"i2c3: i2c@11f00000", "A i2c3 fragment")
disabled(nfc, r"nfc_nxp: nxp@28", "A nfc_nxp fragment")
for label in ("i2c3", "nfc_nxp"):
    disabled(rodin, rf"&{label}", f"A rodin override &{label}")

# B. ANTSEL x spi2 fingerprint GPIO11-14.
exact_claims({11: "SPI2_CLK", 12: "SPI2_CSB", 13: "SPI2_MI",
              14: "SPI2_MO"}, "B spi2-fingerprint-pins")
for n, sel in ((11, 18), (12, 19), (13, 20), (14, 21)):
    check(f"#define PINMUX_GPIO{n}__FUNC_ANT_SEL{sel} " in pinfunc,
          f"B pinfunc ANT_SEL{sel} alternate exists on GPIO{n} (capability)")
check(not any(f.startswith("ANT_SEL") for _, f in claim_set),
      "B no ANT_SEL function claimed in pinmux")
check(not any("antsel" in g for g in pin_groups),
      "B no antsel pinmux group in any fragment")
unclaimed(set(range(173, 187)), "B vendor connfem ANTSEL range")
# Second ANTSEL option in pinfunc/connsys header: also UNDECIDED, so
# GPIO111/112 stay unclaimed in any function, not only ANT_SEL*.
for n, sel in ((111, 20), (112, 21)):
    check(f"#define PINMUX_GPIO{n}__FUNC_ANT_SEL{sel} " in pinfunc,
          f"B pinfunc ANT_SEL{sel} alternate exists on GPIO{n} (capability)")
unclaimed({111, 112}, "B ANTSEL second option GPIO111/112")
connsys_raw = raw.get("mt6899-connsys.dtsi", "")
check("ANTSEL" in connsys_raw and "GPIO111/112" in connsys_raw
      and "unresolved" in connsys_raw,
      "B connsys header still documents ANTSEL set as unresolved")
pinmux_raw = raw.get("mt6899-pinmux.dtsi", "")
check("owner NOT decided" in pinmux_raw and "ANTSEL" in pinmux_raw,
      "pinmux header still documents owner NOT decided (UNDECIDED)")
connsys = code.get("mt6899-connsys.dtsi", "")
for label, hdr in (("consys", r"consys: consys@18000000"),
                   ("wifi", r"wifi: wifi@18000000"),
                   ("bt", r"bt: bt@18800000"),
                   ("connfem", r"connfem: connfem")):
    disabled(connsys, hdr, f"B {label} fragment")
    disabled(rodin, rf"&{label}", f"B rodin override &{label}")
fprint = code.get("mt6899-fingerprint.dtsi", "")
disabled(fprint, r"xiaomi_fingerprint: xiaomi-fingerprint@0",
         "B xiaomi_fingerprint fragment")
disabled(fprint, r"goodix_fp: fingerprint", "B goodix_fp fragment")
disabled(fprint, r"spi2: spi@11012800", "B spi2 fragment")
for label in ("xiaomi_fingerprint", "spi2"):
    disabled(rodin, rf"&{label}", f"B rodin override &{label}")

# C. GPIO73 touch avdd x msdc1 (GPIO72 display = MSDC1_CLK pin too).
exact_claims({72: "GPIO72", 73: "GPIO73"}, "C touch/display GPIO")
unclaimed({74, 75, 76, 77}, "C MSDC1_DAT0-3")
for n, f in ((72, "MSDC1_CLK"), (73, "MSDC1_CMD"), (74, "MSDC1_DAT0"),
             (75, "MSDC1_DAT1"), (76, "MSDC1_DAT2"), (77, "MSDC1_DAT3")):
    check(f"#define PINMUX_GPIO{n}__FUNC_{f} " in pinfunc,
          f"C pinfunc {f} alternate exists on GPIO{n} (capability)")
check(not any(f.startswith("MSDC1_") for _, f in claim_set),
      "C no MSDC1_* function claimed in pinmux")
check(not any("msdc1" in g for g in pin_groups),
      "C no msdc1 pinmux group in any fragment")
storage = code.get("mt6899-storage.dtsi", "")
disabled(storage, r"mmc1: mmc@11240000", "C mmc1 (msdc1) fragment")
disabled(storage, r"mmc2: mmc@11242000", "C mmc2 fragment")
disabled(code.get("mt6899-touch-goodix.dtsi", ""), r"goodix_touch: touch@0",
         "C goodix_touch fragment")
disabled(code.get("mt6899-touch-focaltech.dtsi", ""), r"&goodix_touch",
         "C focaltech override")
for label in ("spi1", "goodix_touch"):
    disabled(rodin, rf"&{label}", f"C rodin override &{label}")

if fails:
    print(f"\nFAIL: {len(fails)} check(s) -- pinmux conflict fence broken")
    sys.exit(1)
print("\nverify OK v2: zero pinctrl-N, pio disabled, no double-claim; "
      "GPIO143/144 owner UNDECIDED, ANTSEL and msdc1 omitted "
      "(spi2 fingerprint / touch GPIO73 described, all disabled)")
