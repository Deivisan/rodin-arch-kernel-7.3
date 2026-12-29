#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Fail-closed NFC driver-skeleton audit for rodin (MT6899), 7.3.

NAO-FLASHABLE, HW=0.  Source-level only: reads files, writes
nothing, opens no I2C/SPI device.  Complements
check-rodin-nfc-ese.py (DT/config census fence): this checker pins
the one deliberate exception to its "no driver binds qcom,nq-nci"
rule -- drivers/nfc/nfc-mt6899-rodin.c -- to a skeleton whose
probe() unconditionally refuses with -ENODEV.

Invariants:
  1. Exactly one qcom,nq-nci compatible in the driver, zero
     nxp,p61 (eSE is never bound), probe returns -ENODEV and
     contains no success return.  The identity-gate header
     is part of the driver: it carries neither literal
     (the eSE fence raw-scans drivers/ and allows the NFCC
     literal only in the .c), refuses to compile without
     RODIN_NFC_COMPAT defined by the includer, and has no
     success return.  The .c defines the macro once, before
     the include, and its of_match table consumes the macro
     so bind identity and gate identity cannot diverge.
  2. No hardware/function tokens in the driver: no I2C transfer,
     GPIO, IRQ, clock, regulator, firmware, regmap, NFC/NCI
     allocation, polling or card-emulation API.  A token appearing
     means the skeleton stopped being a skeleton.
  3. Kconfig fragment: NFC_MT6899_RODIN defined once, tristate,
     depends on NFC && I2C && OF, no default y/m.  Makefile
     fragment: exactly the one obj- line.
  4. DTS fragment: nfc_nxp and ese_p61 status="disabled", zero
     "okay"/"ok" anywhere in mt6899-nfc.dtsi.
  5. rodin_defconfig: CONFIG_NFC_MT6899_RODIN pinned off exactly
     once (latent), CONFIG_NFC/NFC_NCI never =y.
  6. scripts/ci/mini-build.sh keeps the latent entry for
     NFC_MT6899_RODIN and the 22-fontes/21-simbolos counts, so the
     skeleton cannot silently stop being audited.
"""
import re
import sys
from pathlib import Path

DRIVER = "drivers/nfc/nfc-mt6899-rodin.c"
GATE = "drivers/nfc/nfc-mt6899-rodin-gate.h"
KCONFIG = "drivers/nfc/Kconfig.mt6899-nfc"
MAKEFILE = "drivers/nfc/Makefile.mt6899-nfc"
DTS = "arch/arm64/boot/dts/mediatek/mt6899-nfc.dtsi"
DEFCONFIG = "arch/arm64/configs/rodin_defconfig"
MINI_BUILD = "scripts/ci/mini-build.sh"

FORBIDDEN = (
    "i2c_transfer", "i2c_smbus", "i2c_master_send", "i2c_master_recv",
    "gpiod_", "gpio_", "request_irq", "devm_request", "clk_get",
    "clk_prepare", "regulator_", "request_firmware", "regmap_",
    "nfc_allocate", "nfc_register", "nci_allocate", "nci_register",
    "nfc_start_poll", "card_emulation", "nxp,p61", "pn557", "pn7150",
    "sn100", "sn220", "st21nfc",
)


def check_texts(texts):
    """texts: {relpath: str}.  Returns list of failure strings."""
    fails = []

    def check(cond, msg):
        if not cond:
            fails.append(msg)

    for rel in (DRIVER, GATE, KCONFIG, MAKEFILE, DTS, DEFCONFIG,
                MINI_BUILD):
        check(bool(texts.get(rel)), f"missing/empty {rel}")
    if fails:
        return fails

    drv = texts[DRIVER]
    # Strip comments: prose may name what the code must not do.
    code = re.sub(r"//[^\n]*", "",
                  re.sub(r"/\*.*?\*/", "", drv, flags=re.S))
    check(code.count('"qcom,nq-nci"') == 1,
          "driver: exactly one qcom,nq-nci compatible")
    bad = [t for t in FORBIDDEN if t in code.lower()]
    check(not bad, f"driver: forbidden token(s) {bad}")
    define = '#define RODIN_NFC_COMPAT "qcom,nq-nci"'
    check(code.count(define) == 1
          and code.index(define)
          < code.index('#include "nfc-mt6899-rodin-gate.h"'),
          "driver: RODIN_NFC_COMPAT defined once, before gate "
          "include")
    check("{ .compatible = RODIN_NFC_COMPAT }" in code,
          "driver: of_match consumes RODIN_NFC_COMPAT macro")

    gate = re.sub(r"//[^\n]*", "",
                  re.sub(r"/\*.*?\*/", "", texts[GATE], flags=re.S))
    check("qcom,nq-nci" not in gate and "nxp,p61" not in gate,
          "gate: no compatible literal in header (sole literal "
          "in the .c, eSE literal nowhere in drivers/)")
    check("#ifndef RODIN_NFC_COMPAT" in gate
          and "#error" in gate,
          "gate: refuses to compile without RODIN_NFC_COMPAT")
    check(not re.search(r"return\s+0\s*;", gate)
          and "return -ENODEV;" in gate
          and "return -EINVAL;" in gate,
          "gate: no success return, -ENODEV/-EINVAL only")
    probe = re.search(r"mt6899_nfc_probe\(.*?\n\{(.*?)\n\}", code, re.S)
    check(bool(probe), "driver: probe function present")
    if probe:
        body = probe.group(1)
        check("return rodin_nfc_identity_gate(&data);" in body
              and '#include "nfc-mt6899-rodin-gate.h"' in code,
              "driver: probe returns identity gate (no success)")
        check(not re.search(r"return\s+0\s*;", body),
              "driver: probe has no success return")
        check(body.count("return") == 1,
              "driver: probe refusal is unconditional (one return)")

    kcfg = texts[KCONFIG]
    check(len(re.findall(r"^config NFC_MT6899_RODIN$", kcfg, re.M)) == 1,
          "kconfig: NFC_MT6899_RODIN defined exactly once")
    check(re.search(r"^\s*tristate ", kcfg, re.M) is not None,
          "kconfig: tristate")
    check("depends on NFC && I2C && OF" in kcfg,
          "kconfig: depends on NFC && I2C && OF")
    check(not re.search(r"^\s*default\s+[ym]\b", kcfg, re.M),
          "kconfig: no default y/m (latent, off)")

    mk = texts[MAKEFILE]
    objs = re.findall(r"^obj-\$\(CONFIG_NFC_MT6899_RODIN\)\s*\+=\s*(\S+)$",
                      mk, re.M)
    check(objs == ["nfc-mt6899-rodin.o"],
          f"makefile: exactly one obj- line (found={objs})")

    dts = re.sub(r"//[^\n]*", "",
                 re.sub(r"/\*.*?\*/", "", texts[DTS], flags=re.S))
    check('"okay"' not in dts and '"ok"' not in dts,
          "dts: zero status=okay/ok in mt6899-nfc.dtsi")
    for label in ("nfc_nxp: nxp@28", "ese_p61: p61@0"):
        m = re.search(re.escape(label) + r" \{(.*?)\n\t+\};", dts, re.S)
        check(bool(m) and 'status = "disabled"' in m.group(1),
              f"dts: {label} status=disabled")

    cfg = texts[DEFCONFIG]
    check(cfg.count("# CONFIG_NFC_MT6899_RODIN is not set") == 1
          and not re.search(r"^CONFIG_NFC_MT6899_RODIN=[ym]$", cfg, re.M),
          "defconfig: CONFIG_NFC_MT6899_RODIN pinned off exactly once")
    check(not re.search(r"^CONFIG_NFC(_NCI)?=y$", cfg, re.M),
          "defconfig: CONFIG_NFC/NFC_NCI never =y")

    mini = texts[MINI_BUILD]
    check('"NFC_MT6899_RODIN|drivers/nfc/Kconfig.mt6899-nfc|'
          'drivers/nfc/Makefile.mt6899-nfc|'
          'drivers/nfc/nfc-mt6899-rodin.c,'
          'drivers/nfc/nfc-mt6899-rodin-gate.h"' in mini,
          "mini-build: latent entry for NFC_MT6899_RODIN present")
    check("latent_esperado_c=27" in mini and "27 fontes" in mini
          and "25 simbolos" in mini
          and "latent_esperado_all=52" in mini
          and "checkpatch_esperado=76" in mini
          and "24 nomeados + 52 latentes" in mini,
          "mini-build: latent counts 27 .c/52 .c+.h, 25 simbolos, "
          "checkpatch 76=24+52")

    return fails


def main(argv):
    root = Path(argv[1]).resolve() if len(argv) > 1 else \
        Path(__file__).resolve().parent.parent
    texts = {}
    for rel in (DRIVER, GATE, KCONFIG, MAKEFILE, DTS, DEFCONFIG,
                MINI_BUILD):
        p = root / rel
        texts[rel] = p.read_text() if p.is_file() else ""
    fails = check_texts(texts)
    for msg in fails:
        print(f"FAIL {msg}")
    if fails:
        print(f"\nFAIL: {len(fails)} check(s) -- NFC skeleton fence broken")
        return 1
    print("verify OK: NFC skeleton latent, probe -ENODEV, node disabled, "
          "eSE unbound, NAO-FLASHABLE HW=0")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
