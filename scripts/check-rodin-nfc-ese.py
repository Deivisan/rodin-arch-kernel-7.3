#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Fail-closed NFC/eSE audit for rodin (MT6899), Linux 7.3.

NAO-FLASHABLE, HW=0. Source-level only: reads DTS/defconfig, writes
nothing, opens no I2C/SPI device. Missing file/pattern is FAIL.

Invariants (any flip needs chip identification + measured power-off
path + Deivison's explicit OK; eSE additionally is never a target):
  1. Exactly one qcom,nq-nci (NFCC, reg 0x28) and one nxp,p61 (eSE,
     reg CS0) in the mediatek DTS tree; chip model NOT identified
     in the fragment header; no chip-model compatible/token in code.
  2. i2c3, nfc_nxp, spi3 carrier and ese_p61 all status="disabled"
     in the fragment AND as rodin board overrides; zero "okay".
  3. No invented wiring on NFCC/eSE children: no gpios, pinctrl,
     clocks, *-supply, interrupts/interrupt-names, resets.
  4. spi3 has a single definition (mt6899-i2c-spi.dtsi); the NFC
     fragment only merges the disabled eSE child into it, so reg/
     IRQ cannot silently diverge between two definitions. spi3 is
     the eSE bus, never fingerprint (that is spi2).
  5. GPIO143/144 owner UNDECIDED: i2c3-pins SCL3/SDA3 is the only
     pinmux claim, mt6899-pcie.dtsi still documents the vendor
     PERSTN/CLKREQN claim, no pcie pinmux group, pcie0 disabled,
     zero pinctrl-N consumers, &pio disabled. Neither side wins
     by assertion here.
  6. Config: core NFC/NCI never =y; no chip-specific NFC driver
     enabled (chip unidentified; qcom,nq-nci has no mainline
     binding, vendor nxp_i2c char device is reference only).
     Applies to rodin_defconfig AND every configs/*.config
     fragment, so a fragment cannot smuggle the driver in.
  7. No fragment anywhere re-enables &i2c3/&nfc_nxp/&spi3/
     &ese_p61/&pio: every such override tree-wide (any spacing,
     balanced body) is explicitly disabled for the NFC chain.
     status="ok" enables exactly like "okay" in
     of_device_is_available(), and /delete-property/ status
     re-enables by absence, so both fail closed. (Checking
     only rodin.dts / only "okay" left other .dtsi open.)
     Path merges (/soc/i2c@11f00000/nxp@28 { status="okay"; })
     and &{/soc/...} phandle-path overrides repeat neither
     label nor compatible, so 7b pins the unit-address node
     census and bans those references outright.
  8. Vendor values do not drift silently: i2c3/spi3 reg+IRQ,
     i2c3 clock-frequency, eSE nxp,nfcc endpoint and
     spi-max-frequency are exact; NFC pin claims are exactly
     GPIO27-30 SPI3 + GPIO37/38/84, with no GPIO36 (vendor
     qcom,nq-firm, commented out) and no GPIO145 claim.
  9. Exactly one driver may bind qcom,nq-nci: the latent
     fail-closed skeleton drivers/nfc/nfc-mt6899-rodin.c, whose
     probe() unconditionally refuses with -ENODEV (pinned by
     check-rodin-nfc-driver.py).  No driver binds nxp,p61, and
     no other qcom,nq-nci binder may appear: a probe path for
     an unidentified NFCC / a secure element must be a
     deliberate, reviewed checker change, not a drive-by
     compatible string.
 10. Foreign NFC census: all 38 non-core NFC symbols of the
     pinned tree (stack + chip drivers + transports, incl.
     hidden select-only) are pinned off, anchored, exactly
     once, in defconfig AND seed-off AND the i2c-spi fragment,
     together with the local latent NFC_MT6899_RODIN skeleton.
     Absence is not off (default/select/seed regeneration
     decides); substring/duplicate/malformed/out-of-census
     lines fail. A kernel pin bump must extend the census.
"""
import re
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else \
    Path(__file__).resolve().parent.parent
DTS = ROOT / "arch/arm64/boot/dts/mediatek"
DEFCONFIG = ROOT / "arch/arm64/configs/rodin_defconfig"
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


def strip_comments(t):
    """Remove /* */ and // comments, string-literal aware.

    A naive regex strip is fail-open: note = "/*"; ... note2 = "*/";
    hides everything between the two strings from the checker while
    dtc still compiles it (e.g. an &nfc_nxp status="okay" override).
    Scan once, tracking "..." literals (with \\ escapes), and only
    treat comment markers outside strings as comments."""
    out, i, n = [], 0, len(t)
    while i < n:
        if t[i] == '"':
            j = i + 1
            while j < n and t[j] != '"':
                j += 2 if t[j] == "\\" else 1
            out.append(t[i:j + 1])
            i = j + 1
        elif t.startswith("/*", i):
            j = t.find("*/", i + 2)
            i = n if j < 0 else j + 2
            out.append(" ")
        elif t.startswith("//", i):
            j = t.find("\n", i)
            i = n if j < 0 else j
        else:
            out.append(t[i])
            i += 1
    return "".join(out)


def override_bodies(txt, label):
    """Balanced bodies of every &label{...} override, any spacing."""
    bodies = []
    for m in re.finditer(rf"&{label}\s*\{{", txt):
        depth, i = 1, m.end()
        while i < len(txt) and depth:
            depth += {"{": 1, "}": -1}.get(txt[i], 0)
            i += 1
        bodies.append(txt[m.end():i - 1] if depth == 0 else txt[m.end():])
    return bodies


def parse_cfg(text):
    """CONFIG dict + malformed NFC lines (value not exactly y/m/n).

    "CONFIG_NFC_NXP_NCI_I2C=m #x" / "CONFIG_NFC=y " must fail
    closed, not parse as a value that is neither y nor m."""
    cfg, malformed = {}, []
    for sym, val in re.findall(r"^(CONFIG_[A-Z0-9_]+)=(.*)$", text, re.M):
        cfg[sym] = val
        if sym.startswith("CONFIG_NFC") and val not in ("y", "m", "n"):
            malformed.append(f"{sym}={val!r}")
    return cfg, malformed


files = sorted(DTS.glob("*.dts")) + sorted(DTS.glob("*.dtsi"))
check(bool(files), f"{len(files)} dts/dtsi files under mediatek/")
raw = {p.name: read(p) for p in files}
code = {n: strip_comments(t) for n, t in raw.items()}
allcode = "\n".join(code.values())
nfc_raw = raw.get("mt6899-nfc.dtsi", "")
nfc = code.get("mt6899-nfc.dtsi", "")
rodin = code.get("mt6899-rodin.dts", "")
pinmux = code.get("mt6899-pinmux.dtsi", "")
pcie_raw = raw.get("mt6899-pcie.dtsi", "")
i2cspi_raw = raw.get("mt6899-i2c-spi.dtsi", "")
i2cspi = code.get("mt6899-i2c-spi.dtsi", "")
defconfig = read(DEFCONFIG)

# 1. identity: exactly one of each, chip unidentified, no model claim.
# Count the quoted literal itself, any spacing / list position:
# counting 'compatible = "qcom,nq-nci"' (exact spacing) let a second
# enabled node through as compatible="qcom,nq-nci" (tight) or as a
# list tail compatible = "vendor,nfc", "qcom,nq-nci".
check(allcode.count('"qcom,nq-nci"') == 1,
      "exactly one qcom,nq-nci NFCC node tree-wide")
check(allcode.count('"nxp,p61"') == 1,
      "exactly one nxp,p61 eSE node tree-wide")
check("chip\n * model NOT identified" in nfc_raw
      or "chip model NOT identified" in nfc_raw.replace("\n * ", " "),
      "fragment header: NFCC chip model NOT identified")
check("never a bring-up target" in nfc_raw,
      "fragment header: eSE never a bring-up target")
models = [m for m in ("pn557", "pn7150", "pn7160", "sn100", "sn220", "st21nfc",
                      "st54", "p73", "s3fwrn5", "nxp,nxp-nci")
          if m in allcode.lower()]
check(not models, f"no chip-model token in DTS code (found={models})")

# 2. disabled in fragment and board overrides, zero okay
for label, pat in (("i2c3", r"i2c3: i2c@11f00000 \{"),
                   ("nfc_nxp", r"nfc_nxp: nxp@28 \{"),
                   ("ese_p61", r"ese_p61: p61@0 \{")):
    m = re.search(pat + r"(.*?)\n\t\};", nfc, re.S)
    check(bool(m) and 'status = "disabled"' in m.group(1)
          and '"okay"' not in m.group(1),
          f"fragment {label} status=disabled")
check('reg = <0x28>' in nfc and "reg = <0>;" in nfc,
      "NFCC reg 0x28 / eSE reg CS0 unchanged")
for label in ("i2c3", "nfc_nxp", "spi3", "ese_p61"):
    m = re.search(rf"&{label} \{{(.*?)\}};", rodin, re.S)
    check(bool(m) and 'status = "disabled"' in m.group(1)
          and '"okay"' not in m.group(1),
          f"rodin override &{label} status=disabled")
check('"okay"' not in nfc and '"ok"' not in nfc,
      "zero status=okay/ok in NFC fragment")

# 3. no invented wiring on the children
for label, pat in (("nfc_nxp", r"nfc_nxp: nxp@28 \{(.*?)\n\t\};"),
                   ("ese_p61", r"ese_p61: p61@0 \{(.*?)\n\t\};")):
    m = re.search(pat, nfc, re.S)
    body = m.group(1) if m else ""
    bad = [p for p in ("gpios", "pinctrl", "clocks", "-supply",
                       "interrupts", "interrupt-names", "resets",
                       "firmware-name", "power-domains", "dmas",
                       "wakeup-source", "spi-cpol", "spi-cpha")
           if p in body]
    check(bool(m) and not bad,
          f"{label}: no invented wiring (found={bad})")

# 4. spi3 single definition, eSE bus not fingerprint
check(len(re.findall(r"spi3: spi@11013800", allcode)) == 1
      and "spi3: spi@11013800" in i2cspi,
      "spi3 defined exactly once, in mt6899-i2c-spi.dtsi")
spi_blk = re.search(r"spi@11013800 \{(.*?)\n\};", nfc, re.S)
check(bool(spi_blk) and "reg =" not in spi_blk.group(1).split("ese_p61")[0]
      and 'status = "disabled"' in spi_blk.group(1),
      "NFC fragment merges eSE child only (no duplicate spi3 reg)")
check("spi3 = fingerprint" not in i2cspi_raw
      and "spi3 fingerprint" not in i2cspi_raw,
      "spi3 not mislabelled fingerprint (fingerprint is spi2)")

# 5. GPIO143/144 fence, owner UNDECIDED
claims = re.findall(r"PINMUX_GPIO(\d+)__FUNC_([A-Z0-9_]+)", pinmux)
extra = [c for c in claims if c[0] in ("143", "144", "145")
         and c not in (("143", "SCL3"), ("144", "SDA3"))]
check(("143", "SCL3") in claims and ("144", "SDA3") in claims
      and not extra,
      f"GPIO143/144 only i2c3 SCL3/SDA3 claim (extra={extra})")
check("GPIO143/144/145" in pcie_raw and "PERSTN/CLKREQN" in pcie_raw,
      "pcie fragment still documents vendor PERSTN/CLKREQN claim")
check("owner UNDECIDED" in nfc_raw,
      "NFC fragment records GPIO143/144 owner UNDECIDED")
check("pcie" not in pinmux.lower(), "no pcie pinmux group described")
consumers = [n for n, t in code.items()
             if re.search(r"\bpinctrl-\d+\s*=", t)]
check(not consumers, f"zero pinctrl-N consumers (found={consumers})")
m = re.search(r"&pio \{(.*?)\n\};", pinmux, re.S)
check(bool(m) and 'status = "disabled"' in m.group(1),
      "&pio disabled (pinmux groups inert, incl. spi3-ese/nfc-gpio)")

# 6. config: core never built-in, no chip driver enabled
cfg, cfg_bad = parse_cfg(defconfig)
check(not cfg_bad, f"defconfig NFC lines well-formed (found={cfg_bad})")
for sym in ("CONFIG_NFC", "CONFIG_NFC_NCI"):
    check(cfg.get(sym) in (None, "m"),
          f"{sym} not =y (={cfg.get(sym, 'not set')})")
chip_drivers = [s for s in cfg if s.startswith("CONFIG_NFC_")
                and s not in ("CONFIG_NFC_NCI",) and cfg[s] in ("y", "m")]
check(not chip_drivers,
      f"no chip-specific NFC driver enabled (found={chip_drivers})")

# 7. no fragment anywhere re-enables the NFC/eSE chain or &pio
for label in ("i2c3", "nfc_nxp", "spi3", "ese_p61", "pio"):
    bad = []
    for n, txt in code.items():
        for body in override_bodies(txt, label):
            statuses = re.findall(r'status\s*=\s*"([^"]*)"', body)
            if (any(s in ("okay", "ok") for s in statuses)
                    or re.search(r"/delete-property/\s*status\b", body)
                    or (label != "pio" and statuses != ["disabled"])):
                bad.append(n)
    check(not bad, f"every &{label} override disabled, no ok/okay/"
                   f"delete-property status (found={bad})")

# 7b. no path-merge / phandle-path re-enable (see invariant 7):
# unit-address node census is exact tree-wide (spi@11013800 = the
# i2c-spi definition + the NFC eSE-child merge, nothing else).
for unit, want in (("nxp@28", 1), ("p61@0", 1),
                   ("i2c@11f00000", 1), ("spi@11013800", 2)):
    got = len(re.findall(rf"\b{re.escape(unit)}\s*\{{", allcode))
    check(got == want,
          f"no path-merge redefinition of {unit} "
          f"(found={got} want={want})")
pathrefs = [n for n, txt in code.items()
            if re.search(r"&\{[^}]*\b(?:nxp@28|p61@0|"
                         r"i2c@11f00000|spi@11013800)\b", txt)
            or re.search(r"/delete-node/\s*&?(?:nfc_nxp|ese_p61|"
                         r"i2c3|spi3)\b", txt)]
check(not pathrefs, "no &{/soc/...} phandle-path override / "
                    f"delete-node on NFC chain (found={pathrefs})")

# 8. vendor values exact; NFC pin claims exact, GPIO36/145 unclaimed
for needle, where, msg in (
        ("reg = <0 0x11f00000 0 0x1000>", nfc, "i2c3 reg"),
        ("interrupts = <GIC_SPI 567 IRQ_TYPE_LEVEL_HIGH>", nfc,
         "i2c3 IRQ 567"),
        ("clock-frequency = <3400000>", nfc, "i2c3 clock-frequency"),
        ('nxp,nfcc = "3-0028"', nfc, "eSE nxp,nfcc endpoint 3-0028"),
        ("spi-max-frequency = <8000000>", nfc, "eSE spi-max-frequency"),
        ("reg = <0 0x11013800 0 0x100>", i2cspi, "spi3 reg"),
        ("interrupts = <0 755 4>", i2cspi, "spi3 IRQ 755")):
    check(needle in where, f"{msg} unchanged ({needle})")
nfc_pins = {("27", "SPI3_CLK"), ("28", "SPI3_CSB"), ("29", "SPI3_MI"),
            ("30", "SPI3_MO"), ("37", "GPIO37"), ("38", "GPIO38"),
            ("84", "GPIO84")}
claimed = [c for c in claims
           if c[0] in ("27", "28", "29", "30", "36", "37", "38", "84",
                       "145")]
check(set(claimed) == nfc_pins and len(claimed) == len(nfc_pins),
      f"NFC/eSE pin claims exactly GPIO27-30/37/38/84, no GPIO36 "
      f"firm, no GPIO145 (found={sorted(claimed)})")

# 9a. only the latent fail-closed skeleton binds the NFCC; eSE never
drivers = ROOT / "drivers"
check(drivers.is_dir(), "drivers/ present (missing tree is FAIL)")
ALLOWED_BINDER = "drivers/nfc/nfc-mt6899-rodin.c"
# The identity gate header deliberately carries NO compatible
# literal (the includer defines it; sole literal lives in the .c),
# so it gets NO exemption from the literal scan below -- only the
# extra bind-free check. A literal appended there fails the fence.
ALLOWED_GATE = "drivers/nfc/nfc-mt6899-rodin-gate.h"
BIND_CONSTRUCTS = ("of_device_id", "i2c_device_id", "of_match_table",
                   "MODULE_DEVICE_TABLE", "i2c_driver", "platform_driver")
binders, ese_binders = [], []
if drivers.is_dir():
    for f in sorted(drivers.rglob("*")):
        if f.is_file() and (f.suffix in (".c", ".h")
                            or f.name in ("Kconfig", "Makefile")):
            txt = f.read_text(encoding="utf-8", errors="strict")
            # C string-literal concatenation binds identically:
            # "qcom," "nq-nci" must not evade the literal scan.
            txt = re.sub(r'"\s+"', "", txt)
            rel = str(f.relative_to(ROOT))
            if rel == ALLOWED_GATE:
                found = [c for c in BIND_CONSTRUCTS if c in txt]
                check(not found,
                      f"{ALLOWED_GATE} stays bind-free (found={found})")
            if "nxp,p61" in txt:
                ese_binders.append(rel)
            if "qcom,nq-nci" in txt and rel != ALLOWED_BINDER:
                binders.append(rel)
check(not binders, f"only {ALLOWED_BINDER} binds qcom,nq-nci "
                   f"(found={binders})")
check(not ese_binders, f"no drivers/ file binds nxp,p61 "
                       f"(found={ese_binders})")

# 9b. config fragments obey the same fence as rodin_defconfig
cfgdir = ROOT / "arch/arm64/configs"
frags = sorted(cfgdir.glob("*.config")) if cfgdir.is_dir() else []
check(bool(frags), f"{len(frags)} config fragments under configs/")
for frag in frags:
    fcfg, fbad = parse_cfg(frag.read_text())
    check(not fbad, f"{frag.name}: NFC lines well-formed (found={fbad})")
    bad = [s for s, v in fcfg.items()
           if (s in ("CONFIG_NFC", "CONFIG_NFC_NCI") and v == "y")
           or (s.startswith("CONFIG_NFC_") and s != "CONFIG_NFC_NCI"
               and v in ("y", "m"))]
    check(not bad, f"{frag.name}: no NFC core =y / chip driver "
                   f"(found={bad})")

# 10. foreign NFC census (see docstring): anchored pins, 3 files
NFC_FOREIGN = (
    "NFC_DIGITAL", "NFC_FDP", "NFC_FDP_I2C",
    "NFC_HCI", "NFC_MEI_PHY", "NFC_MICROREAD",
    "NFC_MICROREAD_I2C", "NFC_MICROREAD_MEI", "NFC_MRVL",
    "NFC_MRVL_I2C", "NFC_MRVL_SPI", "NFC_MRVL_UART",
    "NFC_MRVL_USB", "NFC_NCI_SPI", "NFC_NCI_UART",
    "NFC_NXP_NCI", "NFC_NXP_NCI_I2C", "NFC_PN532_UART",
    "NFC_PN533", "NFC_PN533_I2C", "NFC_PN533_USB",
    "NFC_PN544", "NFC_PN544_I2C", "NFC_PN544_MEI",
    "NFC_PORT100", "NFC_S3FWRN5", "NFC_S3FWRN5_I2C",
    "NFC_S3FWRN82_UART", "NFC_SHDLC", "NFC_SIM",
    "NFC_ST21NFCA", "NFC_ST21NFCA_I2C", "NFC_ST95HF",
    "NFC_ST_NCI", "NFC_ST_NCI_I2C", "NFC_ST_NCI_SPI",
    "NFC_TRF7970A", "NFC_VIRTUAL_NCI",
)
for rel in ("arch/arm64/configs/rodin_defconfig",
            "arch/arm64/configs/seed-off.config",
            "arch/arm64/configs/rodin-73-i2c-spi.config"):
    seen, bad = {}, []
    for line in read(ROOT / rel).splitlines():
        m = re.fullmatch(r"# CONFIG_(NFC[A-Z0-9_]*) is not set", line)
        e = re.fullmatch(r"CONFIG_(NFC[A-Z0-9_]*)=([ymn])", line)
        if m or e:
            sym = (m or e).group(1)
            if sym in seen or (sym not in NFC_FOREIGN
                               and sym not in ("NFC", "NFC_NCI",
                                               "NFC_MT6899_RODIN")):
                bad.append(line)
            seen[sym] = "n" if m else e.group(2)
        elif re.match(r"#? ?CONFIG_NFC", line):
            bad.append(line)  # malformed/substring never counts
    missing = [s for s in NFC_FOREIGN + ("NFC_MT6899_RODIN",)
               if seen.get(s) != "n"]
    check(not bad and not missing,
          f"{rel}: 38 foreign + local skeleton NFC pinned off anchored "
          f"(missing/on={missing} bad={bad})")

if fails:
    print(f"\nFAIL: {len(fails)} check(s) -- NFC/eSE fence broken")
    sys.exit(1)
print("\nverify OK: NFCC qcom,nq-nci + eSE nxp,p61 disabled, chip "
      "unidentified, eSE never target, GPIO143/144 owner UNDECIDED")
