#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Fail-closed gate: xiaomi_spi_tee blob/module never enters 7.3.

NAO-FLASHABLE / HW=0 / NO ENROLL.  The vendor fingerprint module
(xiaomi_spi_tee.ko, alias xiaomi,xiaomi-fp) is oracle data only
(spec: docs/subsystems/fingerprint-xiaomi-spi-tee.md); importing
the blob, its vendor sources, its config symbols or a modules.load
entry arms the biometric path without a reviewed driver+TEE lane
and Deivison's explicit OK.  This complements
check_fingerprint_disabled.py (DT disabled/props/skeleton/TEE
pins), which does not scan binary blobs or modules.load files.

Rules, all must hold or exit 1:
  1. Spec present with exact pins (alias, 8 MHz, netlink 29,
     disabled, NAO-FLASHABLE, NO ENROLL); missing/drift fails.
  2. No blob/firmware file: *xiaomi_spi_tee*, *goodix*fp*.ko,
     goodix_firmware*.bin, goodix_cfg*.bin anywhere in the tree.
  3. No vendor module source: fp_driver.*, fp_netlink.*,
     fp_platform.*, xiaomi_fp.* anywhere in the tree.
  4. No xiaomi[_-]spi[_-]tee token in drivers/, include/,
     arch/arm64/{configs,boot/dts}/ or modules.load* files.
     Allowlist (exact rel paths): the spec, this checker, its test.
  5. CONFIG_XIAOMI_FINGERPRINT=y|m / CONFIG_FP_MTK_PLATFORM in
     arch/arm64/configs/, and drivers/tee/teei/510 references in
     drivers/input/, fail.
  6. Missing drivers/ or arch/arm64/configs/ fails (unprovable).
     lab/ is historical swarm material and is not scanned for
     content, but blob/source filenames there still fail (2/3).

Usage: check_xiaomi_spi_tee_gate.py [repo-root]
Exit: 0 PASS, 1 FAIL, 2 usage error.
"""
import re
import sys
from pathlib import Path

SPEC = "docs/subsystems/fingerprint-xiaomi-spi-tee.md"
ALLOWLIST = {SPEC,
             "scripts/check_xiaomi_spi_tee_gate.py",
             "tests/test_check_xiaomi_spi_tee_gate.py"}
PINS = ["xiaomi_spi_tee", "xiaomi,xiaomi-fp", "8000000",
        "netlink-event = <29>", 'status = "disabled"',
        "NAO-FLASHABLE", "NO ENROLL", "HW=0"]
BLOB_RE = re.compile(
    r"(?i)(xiaomi[_-]spi[_-]tee|goodix.*fp.*\.ko$|"
    r"goodix_firmware.*\.bin$|goodix_cfg.*\.bin$)")
SOURCE_RE = re.compile(
    r"(?i)^(fp_driver|fp_netlink|fp_platform|xiaomi_fp)\.")
TOKEN_RE = re.compile(r"(?i)xiaomi[_-]spi[_-]tee")
CONFIG_RE = re.compile(
    r"^CONFIG_(XIAOMI_FINGERPRINT|FP_MTK_PLATFORM)(=[ym])?$")
TEEI_RE = re.compile(r"drivers/tee/teei/510")
SCAN_DIRS = ("drivers", "include", "arch/arm64/configs",
             "arch/arm64/boot/dts")
TEXT_SUFFIXES = {".c", ".h", ".rs", ".dts", ".dtsi", ".config",
                 ".txt", ".md", ".yaml", ".yml", ".load", ""}


def check(root):
    errors = []
    root = Path(root)
    if not (root / "drivers").is_dir():
        errors.append("drivers/ missing: unprovable, fail closed")
    if not (root / "arch/arm64/configs").is_dir():
        errors.append("arch/arm64/configs/ missing: unprovable, "
                      "fail closed")
    spec = root / SPEC
    if not spec.is_file():
        errors.append(f"{SPEC}: missing, spec unprovable, fail closed")
    else:
        text = spec.read_text(encoding="utf-8", errors="strict")
        for pin in PINS:
            if pin not in text:
                errors.append(f"{SPEC}: pin missing/drifted: {pin!r}")
    for f in sorted(root.rglob("*")):
        if ".git" in f.parts or "__pycache__" in f.parts or \
                f.suffix == ".pyc" or not f.is_file():
            continue
        rel = f.relative_to(root).as_posix()
        if BLOB_RE.search(f.name) and rel not in ALLOWLIST:
            errors.append(f"{rel}: fingerprint blob/firmware file, "
                          "fail closed (oracle data, never import)")
        if SOURCE_RE.match(f.name):
            errors.append(f"{rel}: vendor xiaomi_spi_tee source "
                          "name, fail closed")
        in_scan = any(rel == d or rel.startswith(d + "/")
                      for d in SCAN_DIRS)
        is_load = f.name.startswith("modules.load") or \
            f.name.endswith(".modules.load")
        if rel in ALLOWLIST or not (in_scan or is_load):
            continue
        if f.suffix not in TEXT_SUFFIXES and not (
                f.name.startswith(("Kconfig", "Makefile")) or is_load):
            continue
        try:
            lines = f.read_text(encoding="utf-8",
                                errors="strict").splitlines()
        except (OSError, UnicodeDecodeError) as exc:
            errors.append(f"{rel}: unreadable, fail closed: {exc}")
            continue
        for lineno, line in enumerate(lines, 1):
            if TOKEN_RE.search(line):
                errors.append(f"{rel}:{lineno}: xiaomi_spi_tee "
                              f"token: {line.strip()}")
            if rel.startswith("arch/arm64/configs/") and \
                    CONFIG_RE.match(line.strip()):
                errors.append(f"{rel}:{lineno}: vendor fingerprint "
                              f"config armed: {line.strip()}")
            if rel.startswith("drivers/input/") and \
                    TEEI_RE.search(line):
                errors.append(f"{rel}:{lineno}: teei/510 TEE path "
                              f"before TEE lane: {line.strip()}")
    return errors


def main(argv):
    if len(argv) > 2 or (len(argv) == 2 and argv[1] in ("-h", "--help")):
        print("usage: check_xiaomi_spi_tee_gate.py [repo-root]",
              file=sys.stderr)
        return 2
    root = Path(argv[1]) if len(argv) == 2 else \
        Path(__file__).resolve().parent.parent
    if not root.is_dir():
        print(f"FAIL: root not a directory: {root}")
        return 1
    try:
        errors = check(root)
    except (OSError, UnicodeDecodeError) as exc:
        print(f"FAIL: cannot scan {root}: {exc}")
        return 1
    if errors:
        for err in errors:
            print(f"FAIL: {err}")
        return 1
    print("PASS: xiaomi_spi_tee spec pins exact, zero blob/vendor "
          "source/config/modules.load token, NAO-FLASHABLE HW=0")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
