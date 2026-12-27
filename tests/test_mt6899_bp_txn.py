#!/usr/bin/env python3
"""Host test + mutants for mt6899-bp-txn.h (NAO-FLASHABLE, HW=0).

Compiles tests/host_test_mt6899_bp_txn.c against the real
registry/sequence headers and runs it; then recompiles with one
textual mutation of the transaction header at a time and
requires the host test to FAIL each mutant (gate removed, no
transaction rollback, partial rollback, no-steps validation
removed, duplicate targets allowed, unprotect re-protects).
A mutant that still passes means the host test does not pin
that behaviour.
"""
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TXN = ROOT / "drivers/pmdomain/mediatek/mt6899-bp-txn.h"
HOST = ROOT / "tests/host_test_mt6899_bp_txn.c"

MUTANTS = {
    # enable gate removed from both public wrappers
    "gate-removido": (
        "\tif (!MT6899_SCPSYS_ENABLE_ALLOWED)\n\t\treturn -EACCES;",
        "\tif (0)\n\t\treturn -EACCES;",
    ),
    # failed protect leaves earlier domains protected
    "sem-rollback": (
        "\t\t\twhile (i-- > 0)",
        "\t\t\twhile (0)",
    ),
    # rollback releases only the last protected domain
    "rollback-parcial": (
        "\t\t\twhile (i-- > 0)",
        "\t\t\tif (i-- > 0)",
    ),
    # no-steps target discovered only mid-transaction
    "sem-validacao-enodata": (
        "if (!mt6899_bp_target_has_steps(t[i].ctrl, t[i].domain)) {",
        "if (0) {",
    ),
    # duplicate target accepted
    "dup-permitido": (
        "t[j].domain == t[i].domain) {",
        "0) {",
    ),
    # failed unprotect re-protects earlier domains
    "unprotect-reprotege": (
        "\t\tif (protect) {",
        "\t\tif (1) {",
    ),
}


def build_and_run(tmp, extra_include=None):
    exe = Path(tmp) / "host_test_mt6899_bp_txn"
    cmd = ["cc", "-Wall", "-Wextra", "-Werror"]
    dirs = ([str(extra_include)] if extra_include else []) + [
        str(ROOT / "tests/pmdomain-stub-include"),
        str(ROOT / "drivers/pmdomain/mediatek"),
    ]
    for d in dirs:
        cmd += ["-I", d]
    cmd += [str(HOST), "-o", str(exe)]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    if r.returncode != 0:
        return r.returncode, r.stdout + r.stderr
    r = subprocess.run([str(exe)], capture_output=True, text=True,
                       timeout=30)
    return r.returncode, r.stdout + r.stderr


def main():
    src = TXN.read_text(encoding="utf-8")
    fails = 0
    with tempfile.TemporaryDirectory() as tmp:
        rc, out = build_and_run(tmp)
        print(out.strip())
        if rc != 0:
            print(f"FAIL host test rc={rc}")
            return 1
        for name, (old, new) in sorted(MUTANTS.items()):
            if src.count(old) == 0:
                print(f"FAIL mutant {name}: anchor not found")
                fails += 1
                continue
            mdir = Path(tmp) / name
            mdir.mkdir()
            (mdir / "mt6899-bp-txn.h").write_text(
                src.replace(old, new), encoding="utf-8")
            rc, out = build_and_run(tmp, extra_include=mdir)
            if rc == 0:
                print(f"FAIL mutant {name}: host test still PASS")
                fails += 1
            else:
                print(f"mutant {name}: killed (rc={rc})")
    total = len(MUTANTS)
    print(f"{'FAIL' if fails else 'PASS'} bp-txn host+mutants "
          f"{total - fails}/{total} mutants killed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
