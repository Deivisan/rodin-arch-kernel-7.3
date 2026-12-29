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
    # The skeleton must claim the ufshci node's own compatible.
    # It previously claimed "mediatek,mt6899-ufs", a string no
    # node carries (DTS/binding/patch 0015 all say -ufshci, and
    # the Kconfig help already claimed -ufshci), so the audit
    # claim was void: only the real ufs-mediatek driver could
    # ever bind the boot-storage node. Pin the exact of_match
    # list and cross-check it against DTS and Kconfig so the
    # three cannot drift apart again.
    drv_compats = re.findall(r'\.compatible\s*=\s*"([^"]+)"', drv)
    if drv_compats != ["mediatek,mt6899-ufshci"]:
        fails.append("driver: of_match compatibles want exactly "
                     f"['mediatek,mt6899-ufshci'], got {drv_compats!r} "
                     "(must claim the ufshci node, not a look-alike)")
    if '"mediatek,mt6899-ufs"' in drv:
        fails.append("driver: stale look-alike compatible "
                     "'mediatek,mt6899-ufs' (no DTS node carries it)")
    if drv_compats and \
            f'compatible = "{drv_compats[0]}"' not in dts:
        fails.append("cross-check: driver compatible "
                     f"{drv_compats[0]!r} not carried by any "
                     "storage DTS node")
    if "mediatek,mt6899-ufshci" not in kcfg:
        fails.append("cross-check: Kconfig help must name the "
                     "claimed compatible mediatek,mt6899-ufshci")
    for want in ("return ufs_mt6899_probe_gate_ctx(&ctx);",
                 "ufs_mt6899_validate_probe_ctx(&ctx)",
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
    # Probe-context validation (#39): every requirement bit and
    # the complete-context-still-refuses rule stay pinned, so
    # dropping a provider check is a checker failure, not a
    # quieter gate. Validation is diagnostic; it never succeeds.
    for bit in ("NODE_AVAILABLE", "REG", "IRQS", "PHYS",
                "PHY_NAME", "CLOCKS", "RESETS", "PHY_PROVIDER",
                "CLOCK_PROVIDER", "RESET_PROVIDER",
                "SUPPLY_PROVIDER"):
        if f"UFS_MT6899_MISSING_{bit}" not in gate:
            fails.append(f"gate: missing-requirement bit {bit} "
                         "dropped from probe validation")
    # Exact binding values (gate) + read-only DT decode (driver):
    # counts-only validation let a wrong-window/foreign-SPI node
    # read as complete. Comments are stripped above, so prose
    # naming the values cannot satisfy these pins.
    for tok in ("reg_addr != 0x112b0000", "reg_size != 0x2a00",
                "707, 716, 717, 718, 719, 720, 721, 722, 723",
                "clock_names != 13"):
        if tok not in gate:
            fails.append(f"gate: exact-value pin {tok!r} dropped")
    for tok in ('of_property_read_u32_array(node, "reg"',
                'of_property_read_u32_array(node, "interrupts"',
                'of_property_count_strings(node, "clock-names")'):
        if tok not in drv:
            fails.append(f"driver: exact-value decode {tok!r} dropped")
    for op in ("POWER_MODE", "LINK_START", "PROVISION"):
        if f"case UFS_MT6899_OP_{op}:" not in gate:
            fails.append(f"gate: op {op} must stay -EPERM")
    # Exact preprocessor/return surface (noite-1109-c3 lane07):
    # substring pins alone let "#define ENODEV 0" turn the gate
    # return into success, "#undef"+redefine flip a lock after
    # its #error, and "if (0) return gate(); return (0);" evade
    # the "return 0" ban. No macro may hide a forbidden token.
    for name, text, want_defs, want_rets in (
            (DRV, drv, [],
             ["return ufs_mt6899_probe_gate_ctx(&ctx);"]),
            (GATE, gate,
             ["#define _UFS_MT6899_GATE_H",
              "#define UFS_MT6899_WRITE_ENABLED 0",
              "#define UFS_MT6899_DEVICE_ENABLED 0"],
             ["return -ENODEV;", "return missing;",
              "return -ENODEV;", "return -EPERM;",
              "return ufs_mt6899_validate_probe_ctx(ctx) "
              "? -EINVAL : -ENODEV;"])):
        defs = [ln.strip() for ln in text.splitlines()
                if re.match(r"\s*#\s*(define|undef)\b", ln)]
        if defs != want_defs:
            fails.append(f"{name}: #define/#undef want "
                         f"{want_defs!r}, got {defs!r}")
        if "##" in text:
            fails.append(f"{name}: token paste ## forbidden")
        rets = re.findall(r"\breturn\b[^;]*;", text)
        if rets != want_rets:
            fails.append(f"{name}: returns want {want_rets!r}, "
                         f"got {rets!r}")
    if drv.count(".probe") != 1 or \
            drv.count("module_platform_driver(") != 1:
        fails.append("driver: want exactly 1 .probe and 1 "
                     "module_platform_driver")

    # Allowlist, not obj- substring: a leading
    # "CONFIG_SCSI_UFS_MT6899_GATE := y" (or lib-y/ccflags-y)
    # line built the object in despite the not-set pin.
    active = [ln.strip() for ln in mk.splitlines()
              if ln.strip() and not ln.strip().startswith("#")]
    if active != [OBJ_LINE]:
        fails.append(f"Makefile: want exactly [{OBJ_LINE!r}], "
                     f"got {active!r} (no obj-y, no extra object, "
                     "no CONFIG assignment)")
    # Exactly one config/default: a first "default y" wins over
    # a later "default n", "imply" pulls the stack like select,
    # and a second "config PHY_MTK_UFS / default y" redefines a
    # provider symbol -- all passed the substring pins before.
    # B15 merge L3+L6 (sem colisao): L6 detecta config indentado
    # e fecha o namespace do fragmento; L3 exige a diretiva
    # inteira normalizada "default n" (sem condicional). As duas
    # intencoes valem juntas, nenhuma substitui a outra.
    configs = re.findall(r"^\s*(?:menu)?config\s+(\S+)\s*$",
                         kcfg, flags=re.M)
    if configs != ["SCSI_UFS_MT6899_GATE"]:
        fails.append(f"Kconfig: configs want exactly "
                     f"['SCSI_UFS_MT6899_GATE'], got {configs!r}")
    defaults = [" ".join(ln.split()) for ln in kcfg.splitlines()
                if re.match(r"\s*default\b", ln)]
    if defaults != ["default n"]:
        fails.append(f"Kconfig: defaults want exactly "
                     f"['default n'], got {defaults!r} "
                     "(no conditional default, B15 L3)")
    depends = [" ".join(ln.split()) for ln in kcfg.splitlines()
               if re.match(r"\s*depends\b", ln)]
    if depends != ["depends on OF || COMPILE_TEST"]:
        fails.append(f"Kconfig: depends want exactly "
                     f"['depends on OF || COMPILE_TEST'], "
                     f"got {depends!r} (exact line, B15 L6)")
    if len(re.findall(r"^\s*tristate\s", kcfg, flags=re.M)) != 1:
        fails.append("Kconfig: want exactly 1 tristate")
    if re.search(r"^\s*(select|imply|def_bool|def_tristate)\s",
                 kcfg, flags=re.M):
        fails.append("Kconfig: select/imply/def_* forbidden "
                     "(must not pull SCSI_UFSHCD or any stack)")
    # Every pin in the fragment, not just the gate: flipping
    # MEDIATEK/BSG/PHY/BLK_DEV_SD here merges over the defconfig
    # off pins (same OFF set check-rodin-ufs-binding.py pins).
    for sym in ("CONFIG_SCSI_UFS_MEDIATEK", "CONFIG_SCSI_UFS_BSG",
                "CONFIG_PHY_MTK_UFS", "CONFIG_BLK_DEV_SD",
                "CONFIG_SCSI_UFS_MT6899_GATE"):
        if cfg.count(f"# {sym} is not set") != 1:
            fails.append(f"config fragment: {sym} must stay "
                         "explicitly not set exactly once")
        if re.search(rf"^{sym}=[ym]", cfg, flags=re.M):
            fails.append(f"config fragment: {sym} flipped on")
    # Closed namespace (B15 L6): the fragment is off-only. Any
    # CONFIG_* assignment other than =n -- CDNS/DWC host,
    # CHR_DEV_SG, BLK_DEV_BSG or any unnamed symbol -- reopens
    # a storage path the pins above do not name. Extra
    # "# CONFIG_* is not set" pins (e.g. CDNS/DWC) stay legal.
    for sym, val in re.findall(r"^\s*(CONFIG_[A-Z0-9_]+)=(\S+)\s*$",
                               cfg, flags=re.M):
        if val != "n":
            fails.append(f"config fragment: closed namespace, "
                         f"{sym}={val} forbidden (off-only, "
                         "CDNS/DWC/CHR_DEV_SG/BLK_DEV_BSG "
                         "included, B15 L6)")

    # DTS: no storage node may come up. "okay" anywhere outside
    # comments, or a ufshci/ufsphy block without exactly one
    # status = "disabled", is a fail -- enabling needs its own
    # authorised lane, never a status flip riding along.
    if re.search(r'status\s*=\s*"okay"', dts):
        fails.append('DTS: status = "okay" in storage dtsi '
                     "(ufshci/ufsphy must stay disabled, HW=0)")
    # "ok" is a valid enabled status too, and a duplicated
    # status property lets the last one win in the DTB.
    statuses = re.findall(r'status\s*=\s*"([^"]*)"', dts)
    if not statuses or any(s != "disabled" for s in statuses):
        fails.append(f"DTS: every status must be disabled, "
                     f"got {statuses!r}")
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
