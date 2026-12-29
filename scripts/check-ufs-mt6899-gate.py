#!/usr/bin/env python3
"""Fail-closed checker for the UFS MT6899 skeleton (HW=0).

PASS only if: probe is gated to -ENODEV, DT node is disabled, Kconfig
defaults n, compile-time locks are 0, and no hardware/command/write
API token appears anywhere in the skeleton sources. Any mutation that
enables a device or a write/format path must FAIL (exit 1).
Usage: check-ufs-mt6899-gate.py [tree_root]
"""
import re
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else "tree")
fails = []
checks = 0

def check(name, ok, detail=""):
    global checks
    checks += 1
    print(f"{'PASS' if ok else 'FAIL'} {name}" + (f" {detail}" if detail else ""))
    if not ok:
        fails.append(name)

def read(rel):
    p = root / rel
    return p.read_text() if p.is_file() else None

gate = read("drivers/ufs/host/ufs-mt6899-gate.h")
drv = read("drivers/ufs/host/ufs-mt6899.c")
# No real ja existe em mt6899-storage.dtsi (ufshci disabled);
# mt6899-ufs-gate.dtsi nunca existiu -- checker apontava p/ orfao.
dtsi = read("arch/arm64/boot/dts/mediatek/mt6899-storage.dtsi")
kcfg = read("drivers/ufs/host/Kconfig.ufs-mt6899")

check("files-present", None not in (gate, drv, dtsi, kcfg))
if None in (gate, drv, dtsi, kcfg):
    print(f"RESULT FAIL {checks - len(fails)}/{checks}")
    sys.exit(1)

# Compile-time locks must be exactly 0 (mutation: 0->1 fails here + #error).
for lock in ("UFS_MT6899_WRITE_ENABLED", "UFS_MT6899_DEVICE_ENABLED"):
    m = re.search(rf"#define\s+{lock}\s+(\S+)", gate)
    check(f"lock-{lock}=0", bool(m) and m.group(1) == "0",
          f"(found {m.group(1) if m else 'missing'})")
    check(f"lock-{lock}-has-error", f"#if {lock}" in gate and "#error" in gate)

check("probe-gate-enodev", "ufs_mt6899_probe_gate" in gate
      and re.search(r"ufs_mt6899_probe_gate\(void\)\s*\{\s*return -ENODEV;", gate) is not None)
check("driver-probe-uses-gate",
      "return ufs_mt6899_probe_gate_ctx(&ctx);" in drv)
# Context gate: incomplete DT/providers -EINVAL, complete still
# -ENODEV; no context may succeed while HW=0 (issue #39).
check("probe-ctx-gate",
      "return ufs_mt6899_validate_probe_ctx(ctx) ? -EINVAL : -ENODEV;"
      in gate)
# \b: token com sufixo (OP_POWER_MODEX) nao prova o op/bit exato.
check("probe-ctx-validation-bits",
      all(re.search(rf"\bUFS_MT6899_MISSING_{bit}\b", gate)
          for bit in
          ("NODE_AVAILABLE", "REG", "IRQS", "PHYS", "PHY_NAME",
           "CLOCKS", "RESETS", "PHY_PROVIDER", "CLOCK_PROVIDER",
           "RESET_PROVIDER", "SUPPLY_PROVIDER")))
# Exact binding values in the gate, not just cell counts: a node
# at the PHY window / foreign SPIs / short clock-names must read
# as missing. Patterns are code-shaped so prose cannot satisfy.
check("gate-reg-exact",
      re.search(r"reg_addr\s*!=\s*0x112b0000", gate) is not None
      and re.search(r"reg_size\s*!=\s*0x2a00", gate) is not None)
check("gate-spi-exact-set",
      re.search(r"707,\s*716,\s*717,\s*718,\s*719,\s*720,"
                r"\s*721,\s*722,\s*723", gate) is not None)
check("gate-clock-names-13",
      re.search(r"clock_names\s*!=\s*13", gate) is not None)
check("driver-decodes-exact-values",
      all(tok in drv for tok in
          ('of_property_read_u32_array(node, "reg"',
           'of_property_read_u32_array(node, "interrupts"',
           'of_property_count_strings(node, "clock-names")')))
check("driver-probe-no-success-return",
      re.search(r"ufs_mt6899_probe\(.*?^\}", drv, re.S | re.M) is not None
      and "return 0" not in drv)
check("gate-rejects-mutating-ops",
      all(re.search(rf"\bUFS_MT6899_OP_{op}\b", gate) for op in
          ("WRITE", "FORMAT", "ERASE", "DISCARD", "FLUSH",
           "POWER_MODE", "LINK_START", "PROVISION"))
      and "return -EPERM;" in gate)
# Checks escopados ao bloco ufshci (storage.dtsi tem outros nos/reg
# e "okay" citado em comentario de cabecalho).
_nc = re.sub(r"//[^\n]*", "", re.sub(r"/\*.*?\*/", "", dtsi, flags=re.S))
_m = re.search(r"ufshci:\s*ufshci@112b0000\s*\{(.*?)\n\t\t\};", _nc, re.S)
_blk = _m.group(1) if _m else ""
check("dts-ufshci-block", _m is not None)
check("dts-disabled", 'status = "disabled";' in _blk)
check("dts-not-okay", '"okay"' not in _blk and '"ok"' not in _blk)
check("dts-compatible", 'compatible = "mediatek,mt6899-ufshci";' in _blk)
check("dts-reg-exact", "reg = <0 0x112b0000 0 0x2a00>;" in _blk)
check("kconfig-default-n", re.search(r"^\s*default n\s*$", kcfg, re.M) is not None)

# No hardware access, host registration, or command/write path anywhere.
FORBIDDEN = [
    "ufshcd_init", "ufshcd_alloc_host", "ufshcd_queuecommand",
    "scsi_add_host", "scsi_scan_host", "scsi_execute",
    "blk_mq_alloc_tag_set", "submit_bio", "blkdev_issue",
    "ioremap", "of_iomap", "platform_get_resource",
    "writel", "writeb", "writew", "writeq", "readl",
    "WRITE_10", "WRITE_16", "FORMAT_UNIT", "ERASE_",
    "REQ_OP_WRITE", "BLK_OP_WRITE", ".queuecommand",
    "allow_write", "write_enabled = 1", "write_enabled=true",
]
src = gate + drv + dtsi + kcfg
# Strip block/line comments so prose explaining the ban is not a hit.
src_nc = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
src_nc = re.sub(r"//[^\n]*", "", src_nc)
src_nc = re.sub(r"#[^\n]*", "", src_nc) if False else src_nc
for tok in FORBIDDEN:
    check(f"forbidden-absent:{tok}", tok not in src_nc)

print(f"RESULT {'PASS' if not fails else 'FAIL'} {checks - len(fails)}/{checks}"
      + (f" fails={','.join(fails)}" if fails else ""))
sys.exit(1 if fails else 0)
