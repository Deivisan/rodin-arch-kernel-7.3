#!/usr/bin/env python3
"""Host test + mutants for mt6899-hwv-seq.h (NAO-FLASHABLE, HW=0).

Compiles tests/host_test_mt6899_hwv_seq.c against the real
domain-table headers and runs it; then recompiles with one
textual mutation of the sequence header at a time and requires
the host test to FAIL each mutant (gate removed, idle poll
skipped, started-ack inverted, EN/STA predicate dropped, settle
skipped, hole accepted, timeout swallowed).  A mutant that
still passes means the host test does not pin that behaviour.

MT6899_HWV_SEQ_INCLUDE_DIRS (colon-separated) and
MT6899_HWV_SEQ_HEADER override the include dirs / header path,
for running against a fixture tree.
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SEQ = Path(os.environ.get(
    "MT6899_HWV_SEQ_HEADER",
    ROOT / "drivers/pmdomain/mediatek/mt6899-hwv-seq.h"))
HOST = Path(os.environ.get(
    "MT6899_HWV_SEQ_HOST",
    ROOT / "tests/host_test_mt6899_hwv_seq.c"))

MUTANTS = {
    # enable gate removed from both public wrappers
    "gate-removido": (
        "\tif (!MT6899_SCPSYS_ENABLE_ALLOWED)\n\t\treturn -EACCES;",
        "\tif (0)\n\t\treturn -EACCES;",
    ),
    # vote cast without waiting for HWV idle (DONE)
    "idle-pulado": (
        "\tret = mt6899_hwv_poll_bit(ops, d->done, mask, mask, poll_tries);",
        "\tret = 0;",
    ),
    # started-ack polarity swapped between SET and CLR
    "started-invertido": (
        "\t\t\t\t  on ? mask : 0, poll_tries);",
        "\t\t\t\t  on ? 0 : mask, poll_tries);",
    ),
    # enable-done no longer requires EN
    "en-ignorado": (
        "\t\t    (!on || (en & mask)))",
        "\t\t    1)",
    ),
    # terminal ACK no longer requires SET_STA/CLR_STA clear
    "sta-ignorado": (
        "\t\tif ((done & mask) && !(sta & mask) &&",
        "\t\tif ((done & mask) && 1 &&",
    ),
    # power-off settle (upstream 100 us) skipped
    "sem-settle": (
        "\tif (!on && ops->settle)",
        "\tif (0 && ops->settle)",
    ),
    # sparse-table hole no longer refused as -ENODATA
    "hole-aceito": (
        "\tif (!d->name)\n\t\treturn -ENODATA;",
        "\tif (0 && !d->name)\n\t\treturn -ENODATA;",
    ),
    # poll timeout reported as success
    "timeout-engolido": (
        "\treturn -ETIMEDOUT;",
        "\treturn 0;",
    ),
}


def include_dirs(extra=None):
    env = os.environ.get("MT6899_HWV_SEQ_INCLUDE_DIRS")
    dirs = env.split(":") if env else [
        str(ROOT / "tests/pmdomain-stub-include"),
        str(ROOT / "drivers/pmdomain/mediatek"),
    ]
    return ([str(extra)] if extra else []) + dirs


def build_and_run(tmp, extra_include=None):
    exe = Path(tmp) / "host_test_mt6899_hwv_seq"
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
            if src.count(old) == 0:
                print(f"FAIL mutant {name}: anchor not found")
                fails += 1
                continue
            mdir = Path(tmp) / name
            mdir.mkdir()
            (mdir / "mt6899-hwv-seq.h").write_text(
                src.replace(old, new), encoding="utf-8")
            rc, out = build_and_run(tmp, extra_include=mdir)
            if rc == 0:
                print(f"FAIL mutant {name}: host test still PASS")
                fails += 1
            else:
                print(f"mutant {name}: killed (rc={rc})")
    total = len(MUTANTS)
    print(f"{'FAIL' if fails else 'PASS'} hwv-seq host+mutants "
          f"{total - fails}/{total} mutants killed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
