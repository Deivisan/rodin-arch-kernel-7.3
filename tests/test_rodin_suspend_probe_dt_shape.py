#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Mutant test for check-rodin-suspend-probe-dt-shape.py.

Real tree must pass; each mutant (invented-prop check dropped,
-EINVAL softened to success, actuation added, wiring removed,
status check flipped) must make the checker exit nonzero.
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILES = ["drivers/misc/mediatek/suspend/mt6899-suspend-rodin.c",
         "drivers/misc/mediatek/suspend/mt6899-suspend-gate.h",
         ".github/workflows/ci-guardas.yml",
         "scripts/check-rodin-suspend-probe-dt-shape.py"]


def run(root):
    return subprocess.run(
        [sys.executable,
         str(root / "scripts/check-rodin-suspend-probe-dt-shape.py"),
         "--root", str(root)],
        capture_output=True, text=True, timeout=60).returncode


def main():
    fails = []
    with tempfile.TemporaryDirectory() as td:
        base = Path(td)
        for rel in FILES:
            dst = base / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / rel, dst)
        if run(base) != 0:
            fails.append("real tree must pass checker")
        c_rel, h_rel, y_rel = FILES[0], FILES[1], FILES[2]
        orig = {r: (base / r).read_text() for r in FILES[:3]}
        mutants = [
            ("drop-wakeup-prop", c_rel,
             lambda s: s.replace('"wakeup-source",', "")),
            ("drop-reg-prop", c_rel,
             lambda s: s.replace('"reg", ', "")),
            ("einval-to-success", h_rel,
             lambda s: s.replace("\tif (dt_shape)\n\t\treturn -EINVAL;",
                                 "\tif (dt_shape)\n\t\treturn 0;")),
            ("unknown-bits-accepted", h_rel,
             lambda s: s.replace("MT6899_SUSPEND_DT_KNOWN_MASK",
                                 "MT6899_SUSPEND_DT_KNOWN_MASK_X")),
            ("status-okay-accepted", c_rel,
             lambda s: s.replace('strcmp(status, "disabled")',
                                 'strcmp(status, "okay")')),
            ("actuation-added", c_rel,
             lambda s: s + "\nstatic void x(void){ suspend_set_ops(0); }\n"),
            ("wiring-removed", y_rel,
             lambda s: s.replace(
                 "python3 scripts/check-rodin-suspend-probe-dt-shape.py",
                 "true # removed")),
            ("probe-ignores-shape", c_rel,
             lambda s: s.replace(
                 "return mt6899_suspend_gate_probe(shape);",
                 "return mt6899_suspend_gate_probe(0);")),
        ]
        for name, rel, fn in mutants:
            (base / rel).write_text(fn(orig[rel]))
            if run(base) == 0:
                fails.append(f"mutant {name} was NOT caught")
            (base / rel).write_text(orig[rel])
    if fails:
        for f in fails:
            print(f"FAIL {f}", file=sys.stderr)
        return 1
    print("OK test_rodin_suspend_probe_dt_shape: pass + 8 mutants caught")
    return 0


if __name__ == "__main__":
    sys.exit(main())
