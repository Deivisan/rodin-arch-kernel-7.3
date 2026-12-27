#!/usr/bin/env python3
# Fail closed: MT6899 UFS skeleton must stay wired-but-disabled.
# NAO-FLASHABLE, HW=0, zero escrita UFS. Passing authorises no
# flash, reboot, slot flip or storage access of any kind.
#
# Pins the compile-only wiring so the object cannot silently
# become a real driver: Makefile fragment builds ufs-mt6899.o
# only under CONFIG_SCSI_UFS_MT6899_GATE, Kconfig defaults n
# with no select of the UFS/SCSI stack, the rodin config
# fragment keeps the symbol explicitly not set, the gate locks
# stay 0, probe only returns the gate, and no MMIO/host/command
# surface exists outside comments. The storage DTS is pinned
# too: ufshci/ufsphy stay status = "disabled" and no node in
# the file may flip to "okay" (noite-0753 lane05: this checker
# and its mutant test were orphans -- neither mini-build nor
# run-lane-tests invoked them, so a gate/probe/config flip
# passed CI green; mini-build now runs both before the fetch).
#
# Usage: check-rodin-ufs-mt6899-driver.py [--root <repo-root>]
# Missing/empty files and any forbidden surface are failures.
import argparse
import re
import sys
from pathlib import Path

DRV = "drivers/ufs/host/ufs-mt6899.c"
GATE = "drivers/ufs/host/ufs-mt6899-gate.h"
KCFG = "drivers/ufs/host/Kconfig.ufs-mt6899"
MK = "drivers/ufs/host/Makefile.ufs-mt6899"
CFG = "arch/arm64/configs/rodin-73-ufs-mt6899.config"
DTS = "arch/arm64/boot/dts/mediatek/mt6899-storage.dtsi"
FILES = (DRV, GATE, KCFG, MK, CFG, DTS)
OBJ_LINE = "obj-$(CONFIG_SCSI_UFS_MT6899_GATE) += ufs-mt6899.o"
# No hardware touch, no host/command surface -- outside comments.
FORBIDDEN = (
    "ioremap", "readl", "writel", "readw", "writew", "regmap",
    "ufshcd_", "ufs_hba", "scsi_add_host", "scsi_host_alloc",
    "blk_mq", "platform_get_resource", "devm_", "clk_get",
    "regulator_get", "request_irq", "dma_", "rpmb",
    "return 0",
)


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    return re.sub(r"//[^\n]*", " ", text)


def check_texts(texts):
    """texts: {relpath: str}. Returns list of failure strings."""
    fails = []
    for rel in FILES:
        if not texts.get(rel, "").strip():
            fails.append(f"{rel}: missing or empty")
    if fails:
        return fails
    drv = strip_comments(texts[DRV])
    gate = strip_comments(texts[GATE])
    kcfg, mk, cfg = texts[KCFG], texts[MK], texts[CFG]
    dts = strip_comments(texts[DTS])

    for name, text in ((DRV, drv), (GATE, gate)):
        low = text.lower()
        for tok in FORBIDDEN:
            if tok in low:
                fails.append(f"{name}: forbidden surface {tok!r} "
                             "(zero MMIO/host/command, probe refuses)")
    if drv.count('"mediatek,mt6899-ufs"') != 1:
        fails.append("driver: want exactly 1 of_match compatible")
    for want in ("return ufs_mt6899_probe_gate();",
                 "module_platform_driver(ufs_mt6899_driver)",
                 "MODULE_DEVICE_TABLE(of, ufs_mt6899_of_match)",
                 'MODULE_LICENSE("GPL")'):
        if want not in drv:
            fails.append(f"driver: missing {want!r}")
    for lock in ("UFS_MT6899_WRITE_ENABLED 0",
                 "UFS_MT6899_DEVICE_ENABLED 0"):
        if f"#define {lock}" not in gate:
            fails.append(f"gate: lock {lock!r} flipped or missing")
    if gate.count("#error") < 2:
        fails.append("gate: want #error on both lock flips")
    if "return -ENODEV;" not in gate or "return -EPERM;" not in gate:
        fails.append("gate: probe/read -ENODEV and mutating -EPERM")

    obj_lines = [ln.strip() for ln in mk.splitlines()
                 if ln.strip().startswith("obj-")]
    if obj_lines != [OBJ_LINE]:
        fails.append(f"Makefile: want exactly [{OBJ_LINE!r}], "
                     f"got {obj_lines!r} (no obj-y, no extra object)")
    if "config SCSI_UFS_MT6899_GATE" not in kcfg:
        fails.append("Kconfig: symbol SCSI_UFS_MT6899_GATE missing")
    if not re.search(r"^\s*default n\s*$", kcfg, flags=re.M):
        fails.append("Kconfig: want explicit 'default n'")
    if "depends on OF || COMPILE_TEST" not in kcfg:
        fails.append("Kconfig: want 'depends on OF || COMPILE_TEST'")
    if re.search(r"^\s*select\s", kcfg, flags=re.M):
        fails.append("Kconfig: select forbidden (must not pull "
                     "SCSI_UFSHCD or any provider stack)")
    if "# CONFIG_SCSI_UFS_MT6899_GATE is not set" not in cfg:
        fails.append("config fragment: symbol must stay explicitly "
                     "not set in rodin config (mini-build =m is "
                     "isolated, never this fragment)")
    if re.search(r"^CONFIG_SCSI_UFS_MT6899_GATE=[ym]", cfg, flags=re.M):
        fails.append("config fragment: symbol flipped on")

    # DTS: no storage node may come up. "okay" anywhere outside
    # comments, or a ufshci/ufsphy block without exactly one
    # status = "disabled", is a fail -- enabling needs its own
    # authorised lane, never a status flip riding along.
    if re.search(r'status\s*=\s*"okay"', dts):
        fails.append('DTS: status = "okay" in storage dtsi '
                     "(ufshci/ufsphy must stay disabled, HW=0)")
    for label, node, compat in (
            ("ufshci", "ufshci@112b0000", "mediatek,mt6899-ufshci"),
            ("ufsphy", "ufsphy@112a0000", "mediatek,mt6899-ufsphy")):
        m = re.search(rf"{label}:\s*{re.escape(node)}\s*\{{(.*?)\n\t\t\}};",
                      dts, flags=re.S)
        if not m:
            fails.append(f"DTS: {label} node {node} missing")
            continue
        block = m.group(1)
        if f'compatible = "{compat}"' not in block:
            fails.append(f"DTS: {label} compatible want {compat!r}")
        if block.count('status = "disabled"') != 1:
            fails.append(f'DTS: {label} want exactly one '
                         'status = "disabled"')
    return fails


def check(root):
    texts = {}
    for rel in FILES:
        f = Path(root) / rel
        texts[rel] = f.read_text(errors="strict") if f.is_file() else ""
    return check_texts(texts)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    args = ap.parse_args(argv)
    fails = check(args.root)
    for fail in fails:
        print(f"FAIL: {fail}")
    if fails:
        return 1
    print("check-rodin-ufs-mt6899-driver: PASS "
          "(wired compile-only, HW=0, zero escrita UFS)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
