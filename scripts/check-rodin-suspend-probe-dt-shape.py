#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Pin rodin MT6899 suspend probe DT-shape refusal (HW=0, NAO-FLASHABLE).

The pinned binding allows exactly compatible + status="disabled".
Probe must refuse invented DT shape (reg/interrupts/clocks/
wakeup-source/power-domains/resets/dmas/iommus/phys, child node,
extra compatible, status != "disabled", unknown shape bits) with
-EINVAL, and the exact pinned shape with -EOPNOTSUPP. No hardware
actuation may appear in the skeleton. Fails closed (exit 1) on
any missing file, token or ci-guardas wiring.

Usage: check-rodin-suspend-probe-dt-shape.py [--root DIR]
"""
import argparse
import re
import sys
from pathlib import Path

C_REL = "drivers/misc/mediatek/suspend/mt6899-suspend-rodin.c"
H_REL = "drivers/misc/mediatek/suspend/mt6899-suspend-gate.h"
GUARDAS = ".github/workflows/ci-guardas.yml"
FORBIDDEN_PROPS = ["reg", "interrupts", "clocks", "wakeup-source",
                   "power-domains", "resets", "dmas", "iommus", "phys"]
FLAGS = ["MT6899_SUSPEND_DT_STATUS_NOT_DISABLED",
         "MT6899_SUSPEND_DT_EXTRA_COMPATIBLE",
         "MT6899_SUSPEND_DT_CHILD_NODE",
         "MT6899_SUSPEND_DT_FORBIDDEN_PROP"]
ACTUATION = ["suspend_set_ops", "of_iomap", "devm_ioremap",
             "clk_get", "request_irq", "device_init_wakeup",
             "enable_irq_wake", "psci_ops", "cpu_suspend",
             "cpuidle_register", "regulator_get", "writel", "readl"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    root = Path(ap.parse_args().root)
    errs = []

    def read(rel):
        p = root / rel
        if not p.is_file():
            errs.append(f"missing {rel}")
            return ""
        return p.read_text(errors="replace")

    c, h, y = read(C_REL), read(H_REL), read(GUARDAS)
    # strip C comments so decoy tokens in comments do not count
    c_live = re.sub(r"/\*.*?\*/", "", c, flags=re.S)
    h_live = re.sub(r"/\*.*?\*/", "", h, flags=re.S)

    for flag in FLAGS:
        if f"#define {flag}" not in h_live:
            errs.append(f"gate.h missing flag {flag}")
        if flag not in c_live:
            errs.append(f"skeleton .c never sets {flag}")
    if not re.search(r"\bMT6899_SUSPEND_DT_KNOWN_MASK\b", h_live):
        errs.append("gate.h missing known-mask (unknown bits must fail)")
    if not re.search(r"mt6899_suspend_gate_probe\(unsigned int dt_shape\)"
                     r"\s*\{[^}]*-EINVAL;[^}]*-EINVAL;[^}]*-EOPNOTSUPP\s*;\s*\}",
                     h_live, flags=re.S):
        errs.append("gate_probe(dt_shape) must -EINVAL invented shape "
                    "and -EOPNOTSUPP the pinned shape, never succeed")
    if re.search(r"mt6899_suspend_gate_probe\(void\)", h_live):
        errs.append("old unconditional gate_probe(void) must be gone")
    if "return mt6899_suspend_gate_probe(shape);" not in c_live:
        errs.append("probe must propagate gate_probe(shape)")
    for prop in FORBIDDEN_PROPS:
        if f'"{prop}"' not in c_live:
            errs.append(f"probe does not refuse invented prop {prop!r}")
    for token in ('of_property_read_string(np, "status"',
                  'strcmp(status, "disabled")',
                  'of_property_count_strings(np, "compatible") != 1',
                  "of_get_child_count(np)",
                  "of_property_present(np,"):
        if token not in c_live:
            errs.append(f"probe missing DT inspection: {token}")
    for bad in ACTUATION:
        if re.search(rf"\b{bad}\s*\(", c_live):
            errs.append(f"hardware actuation in skeleton: {bad}(")
    for wire in ("test -s scripts/check-rodin-suspend-probe-dt-shape.py",
                 "python3 scripts/check-rodin-suspend-probe-dt-shape.py",
                 "test -s tests/test_rodin_suspend_probe_dt_shape.py",
                 "python3 tests/test_rodin_suspend_probe_dt_shape.py"):
        if wire not in y:
            errs.append(f"ci-guardas wiring missing: {wire}")
    if errs:
        for e in errs:
            print(f"FAIL suspend-probe-dt-shape: {e}", file=sys.stderr)
        return 1
    print("OK suspend-probe-dt-shape: invented=-EINVAL pinned=-EOPNOTSUPP "
          "HW=0 NAO-FLASHABLE")
    return 0


if __name__ == "__main__":
    sys.exit(main())
