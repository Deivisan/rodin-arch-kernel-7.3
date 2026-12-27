#!/usr/bin/env python3
"""Host test + mutants for mt6899-bp-seq.h (NAO-FLASHABLE, HW=0).

Compiles tests/host_test_mt6899_bp_seq.c against the real
registry headers and runs it; then recompiles with one textual
mutation of the sequence header at a time and requires the host
test to FAIL each mutant (inverted order, timeout swallowed,
gate removed, IGN inverted, rollback removed, sta read error
swallowed as ack, poll_delay dropped).  A mutant that
still passes means the host test does not pin that behaviour.

MT6899_BP_SEQ_INCLUDE_DIRS (colon-separated) overrides the
include dirs, for running against a fixture tree.
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SEQ = ROOT / "drivers/pmdomain/mediatek/mt6899-bp-seq.h"
HOST = ROOT / "tests/host_test_mt6899_bp_seq.c"

MUTANTS = {
    # protect/unprotect iterate the domain steps backwards
    "ordem-invertida": (
        "for (i = 0; i < n; i++) {\n\t\tconst struct mt6899_bp_step *s = steps[i];",
        "for (i = n; i-- > 0;) {\n\t\tconst struct mt6899_bp_step *s = steps[i];",
    ),
    # poll timeout reported as success
    "timeout-engolido": (
        "\treturn -ETIMEDOUT;",
        "\treturn 0;",
    ),
    # enable gate removed from both public wrappers
    "gate-removido": (
        "\tif (!MT6899_SCPSYS_ENABLE_ALLOWED)\n\t\treturn -EACCES;",
        "\tif (0)\n\t\treturn -EACCES;",
    ),
    # BUS_PROT_IGN honoured backwards on unprotect
    "ign-invertido": (
        "if (!ret && (protect || !s->ignore_clr_ack))",
        "if (!ret && (protect || s->ignore_clr_ack))",
    ),
    # failed protect leaves earlier steps set (no rollback)
    "sem-rollback": (
        "unsigned int j = write_landed ? i + 1 : i;",
        "unsigned int j = 0;",
    ),
    # sta read error swallowed as if the ack had landed
    "erro-read-engolido": (
        "\t\tif (ret)\n\t\t\treturn ret;",
        "\t\tif (ret)\n\t\t\treturn 0;",
    ),
    # busy-poll: no poll_delay between sta poll tries
    "sem-poll-delay": (
        "\t\tif (ops->poll_delay && i + 1 < poll_tries)",
        "\t\tif (0)",
    ),
}


def include_dirs(extra=None):
    env = os.environ.get("MT6899_BP_SEQ_INCLUDE_DIRS")
    dirs = env.split(":") if env else [
        str(ROOT / "tests/pmdomain-stub-include"),
        str(ROOT / "drivers/pmdomain/mediatek"),
    ]
    return ([str(extra)] if extra else []) + dirs


def build_and_run(tmp, extra_include=None):
    exe = Path(tmp) / "host_test_mt6899_bp_seq"
    cmd = ["cc", "-Wall", "-Wextra", "-Werror"]
    for d in include_dirs(extra_include):
        cmd += ["-I", d]
    cmd += [str(HOST), "-o", str(exe)]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    if r.returncode != 0:
        return r.returncode, r.stdout + r.stderr
    r = subprocess.run([str(exe)], capture_output=True, text=True,
                       timeout=30)
    return r.returncode, r.stdout + r.stderr


def main():
    src = SEQ.read_text(encoding="utf-8")
    fails = 0
    with tempfile.TemporaryDirectory() as tmp:
        rc, out = build_and_run(tmp)
        print(out.strip())
        if rc != 0:
            print(f"FAIL host test rc={rc}")
            return 1
        for name, (old, new) in sorted(MUTANTS.items()):
            count = src.count(old)
            if count == 0:
                print(f"FAIL mutant {name}: anchor not found")
                fails += 1
                continue
            mdir = Path(tmp) / name
            mdir.mkdir()
            (mdir / "mt6899-bp-seq.h").write_text(
                src.replace(old, new), encoding="utf-8")
            rc, out = build_and_run(tmp, extra_include=mdir)
            if rc == 0:
                print(f"FAIL mutant {name}: host test still PASS")
                fails += 1
            else:
                print(f"mutant {name}: killed (rc={rc})")
    total = len(MUTANTS)
    print(f"{'FAIL' if fails else 'PASS'} bp-seq host+mutants "
          f"{total - fails}/{total} mutants killed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
