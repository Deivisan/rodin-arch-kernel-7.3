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
     disabled, NAO-FLASHABLE, NO ENROLL) and no contradictory
     promotion claim (bare FLASHABLE, HW>=1, status okay);
     missing/drift/contradiction fails.  Pins alone are
     substrings: keeping them while flipping the verdict in
     prose must not promote the cell.
  2. No blob/firmware file anywhere: any *.ko/*.o/*.a/*.so/*.ta/
     *.elf (incl. compressed .xz/.gz/.zst/.lz4 -- a renamed/
     compressed vendor module, or a prebuilt object/archive/TEE
     applet linked via obj-y, is still a blob; this source tree
     ships zero of any of them), any
     *xiaomi_spi_tee*, and fingerprint/goodix/xiaomi-fp
     firmware (*.bin/*.fw).  Renaming the blob does not arm it.
  3. No vendor module source: fp[-_](driver|netlink|platform)
     or xiaomi[-_]fp, with any suffix, anywhere in the tree.
  4. No xiaomi[_-]spi[_-]tee token anywhere in the tree except
     lab/ (historical) and the allowlist: a surface list missed
     sound/, init/, data/, tests/, root Makefile and
     Documentation/, and any new top dir would reopen the hole.
     The spec is the token's only prose home.
     Allowlist (exact rel paths): the spec, this checker, its
     test, and scripts/ci/check-builtin-objects.py (its ban
     pattern names the object).  Naming this checker file in
     CI is not the token and is stripped before matching.
     Token-only allowlist (exact rel paths, TOKEN_ALLOWLIST):
     the sibling fingerprint checker and its test name the
     token in comments and mutation fixtures that ban it;
     only the token rule is exempt there -- blob/source,
     config, Kconfig and teei/510 scans still apply, and the
     token anywhere else (incl. any other checker) fails.
     The two doc-index links to the spec are the only other
     exception, and only as the exact whole line in the exact
     file, at most once each (DOC_LINK_LINES): the link target
     filename itself matches the token regex, but any other
     token line in those files, the same line elsewhere, a
     duplicate, or an edited link line still fails.  Code,
     config and DTS keep the total ban.
  5. CONFIG_XIAOMI_FINGERPRINT=y|m / CONFIG_FP_MTK_PLATFORM in
     any config fragment/defconfig, a (menu)config definition
     of either symbol in any Kconfig* (default y/m arms it
     with no defconfig line), and teei/510
     references anywhere scanned, fail.
  6. Missing drivers/ or arch/arm64/configs/ fails (unprovable).
     lab/ is historical swarm material and is not scanned for
     content, but blob/source filenames there still fail (2/3);
     promoting lab material into patches//drivers/ re-enters
     the scanned surfaces.

Usage: check_xiaomi_spi_tee_gate.py [repo-root]
Exit: 0 PASS, 1 FAIL, 2 usage error.
"""
import re
import sys
from pathlib import Path

SPEC = "docs/subsystems/fingerprint-xiaomi-spi-tee.md"
ALLOWLIST = {SPEC,
             "scripts/check_xiaomi_spi_tee_gate.py",
             "tests/test_check_xiaomi_spi_tee_gate.py",
             "scripts/ci/check-builtin-objects.py"}
# Sibling checker/test ban the token by name (comments and
# mutation fixtures); exempt from the token rule only, never
# from the blob/source/config/Kconfig/teei scans below.
TOKEN_ALLOWLIST = {"scripts/check_fingerprint_disabled.py",
                   "tests/test_check_fingerprint_disabled.py"}
DOC_LINK_LINES = {
    "docs/README.md":
        "| Fingerprint (Xiaomi SPI/TEE) | "
        "[subsystems/fingerprint-xiaomi-spi-tee.md]"
        "(subsystems/fingerprint-xiaomi-spi-tee.md) |",
    "docs/subsystems/README.md":
        "- [fingerprint-xiaomi-spi-tee.md]"
        "(fingerprint-xiaomi-spi-tee.md) \u2014",
}
PINS = ["xiaomi_spi_tee", "xiaomi,xiaomi-fp", "8000000",
        "netlink-event = <29>", 'status = "disabled"',
        "NAO-FLASHABLE", "NO ENROLL", "HW=0"]
BLOB_RE = re.compile(
    r"(?i)(xiaomi[_-]spi[_-]tee|"
    r"\.(ko|o|a|so|ta|elf)(\.\d+)?(\.(xz|gz|zst|lz4))?$|"
    r"(fingerprint|goodix|xiaomi[-_]fp|fp[-_]tee|tee[-_]fp)"
    r".*\.(bin|fw)$|"
    r"goodix_firmware.*\.bin$|goodix_cfg.*\.bin$)")
SPEC_FORBIDDEN_RE = re.compile(
    r"(?i)(?<!NAO-)FLASHABLE|\bHW\s*[:=]\s*0*[1-9]|"
    r"status\s*=\s*[\"'](okay|ok)[\"']")
SOURCE_RE = re.compile(
    r"(?i)^(fp[-_](driver|netlink|platform)|"
    r"xiaomi[-_](fp|fingerprint))[-_a-z0-9]*\.")
TOKEN_RE = re.compile(r"(?i)xiaomi[_-]spi[_-]tee")
CONFIG_RE = re.compile(
    r"^CONFIG_(XIAOMI_FINGERPRINT|FP_MTK_PLATFORM)(=[ym])?$")
# bare teei/510: a relative obj-y in drivers/tee/Makefile
# arms it without ever spelling the full path.
TEEI_RE = re.compile(r"teei/510")
# Content scan is tree-wide minus lab/ (see rule 4); no dir list.
UNSCANNED_DIRS = ("lab",)
TEXT_SUFFIXES = {".c", ".h", ".rs", ".dts", ".dtsi", ".config",
                 ".txt", ".md", ".yaml", ".yml", ".load", "",
                 ".sh", ".py", ".mk", ".bp", ".bzl", ".rc",
                 ".prop", ".xml", ".conf", ".json", ".patch",
                 ".diff", ".s", ".lds", ".inc", ".rst", ".csv",
                 ".toml", ".ini", ".cfg", ".service", ".rules"}
KCONFIG_SYMBOL_RE = re.compile(
    r"^\s*(menu)?config\s+(XIAOMI_FINGERPRINT|"
    r"FP_MTK_PLATFORM)\b")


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
        text = spec.read_text(encoding="utf-8", errors="replace")
        for pin in PINS:
            if pin not in text:
                errors.append(f"{SPEC}: pin missing/drifted: {pin!r}")
        for m in SPEC_FORBIDDEN_RE.finditer(text):
            errors.append(f"{SPEC}: contradictory promotion claim "
                          f"{m.group(0)!r}, fail closed")
    seen_doc_links = set()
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
        in_lab = any(rel == d or rel.startswith(d + "/")
                     for d in UNSCANNED_DIRS)
        is_load = bool(re.search(
            r"(?i)^modules\.|modules[._-]load", f.name))
        if rel in ALLOWLIST or (in_lab and not is_load):
            continue
        if f.suffix.lower() not in TEXT_SUFFIXES and not (
                f.name.startswith(("Kconfig", "Makefile", "Kbuild"))
                or is_load):
            continue
        try:
            # replace, not strict: the token is ASCII and a
            # latin-1 text file must not false-FAIL the gate.
            lines = f.read_text(encoding="utf-8",
                                errors="replace").splitlines()
        except (OSError, UnicodeDecodeError) as exc:
            errors.append(f"{rel}: unreadable, fail closed: {exc}")
            continue
        for lineno, line in enumerate(lines, 1):
            if f.name.startswith("Kconfig") and \
                    KCONFIG_SYMBOL_RE.match(line):
                errors.append(f"{rel}:{lineno}: vendor fingerprint "
                              f"Kconfig symbol defined (default "
                              f"y/m arms it): {line.strip()}")
            # Naming this checker (CI invocation) is not arming.
            probe = line.replace("check_xiaomi_spi_tee_gate", "")
            if TOKEN_RE.search(probe) and \
                    rel not in TOKEN_ALLOWLIST:
                if line.strip() == DOC_LINK_LINES.get(rel) and \
                        rel not in seen_doc_links:
                    seen_doc_links.add(rel)
                else:
                    errors.append(f"{rel}:{lineno}: xiaomi_spi_tee "
                                  f"token: {line.strip()}")
            if ("/configs/" in rel or rel.endswith(
                    (".config", "defconfig"))) and \
                    CONFIG_RE.match(line.strip()):
                errors.append(f"{rel}:{lineno}: vendor fingerprint "
                              f"config armed: {line.strip()}")
            if TEEI_RE.search(line):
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
