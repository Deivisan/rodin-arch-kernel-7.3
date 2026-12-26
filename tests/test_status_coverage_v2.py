#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Tests for check-rodin-status-coverage-v2.py (NAO-FLASHABLE, HW=0).

Mutations run on a temp copy of the mediatek DTS dir; the real tree
is never edited.  Key negatives flip nodes OUTSIDE the fixed path
list in scripts/build-rodin-dtb.sh (mdla, smi_larb0, a regulator
child under a disabled PMIC) -- total coverage must still catch
them.  Usage: test_status_coverage_v2.py [base-tree-root]
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
CHECKER = HERE.parent / "scripts" / "check-rodin-status-coverage-v2.py"
DEFAULT_BASE = HERE.parent
DTS_REL = Path("arch/arm64/boot/dts/mediatek")
HDR_REL = Path("include/dt-bindings/pinctrl/mt6899-pinfunc.h")


def make_tree(base, tmp):
    root = Path(tmp)
    dst = root / DTS_REL
    dst.mkdir(parents=True)
    for f in (base / DTS_REL).glob("mt6899*.dts*"):
        shutil.copy2(f, dst / f.name)
    hdr = root / HDR_REL
    hdr.parent.mkdir(parents=True)
    shutil.copy2(base / HDR_REL, hdr)
    return root


def run(root):
    r = subprocess.run([sys.executable, str(CHECKER), str(root)],
                       capture_output=True, text=True, timeout=55)
    return r.returncode, (r.stdout + r.stderr).strip()


def append_rodin(root, text):
    with open(root / DTS_REL / "mt6899-rodin.dts", "a") as f:
        f.write(text)


def edit(root, name, old, new, count=1):
    p = root / DTS_REL / name
    t = p.read_text()
    assert old in t, f"{old!r} not in {name}"
    p.write_text(t.replace(old, new, count))


# (name, mutation or None, want_rc, want_substr)
CASES = [
    ("arvore-real-passa", None, 0, "PASS: 409 merged nodes = 1 okay"),
    # --- flips OUTSIDE the build script's fixed list ---
    ("flip-mdla-fora-da-lista",
     lambda r: append_rodin(r, '\n&mdla {\n\tstatus = "okay";\n};\n'),
     1, "/mdla: status \"okay\""),
    ("flip-smi-larb0-fora-da-lista",
     lambda r: append_rodin(r, '\n&smi_larb0 {\n\tstatus = "okay";\n};\n'),
     1, "smi-larb0@1440c000: status \"okay\""),
    ("flip-regulador-filho-de-pai-disabled",
     lambda r: append_rodin(
         r, '\n&mt6368_vant18 {\n\tstatus = "okay";\n};\n'),
     1, "vant18: status \"okay\""),
    ("flip-uart1-na-lista",
     lambda r: append_rodin(r, '\n&uart1 {\n\tstatus = "okay";\n};\n'),
     1, "serial@11002000: status \"okay\""),
    # --- lane07 re-baseline flips: newly explicit nodes ---
    ("flip-connfem-nofem-okay-fail",
     lambda r: append_rodin(r, '\n&nofem {\n\tstatus = "okay";\n};\n'),
     1, "connfem/nofem: status \"okay\""),
    ("flip-ssusb-okay-fail",
     lambda r: append_rodin(r, '\n&ssusb {\n\tstatus = "okay";\n};\n'),
     1, "usb0@11201000: status \"okay\""),
    ("remover-status-connfem-drift-fail",
     lambda r: edit(r, "mt6899-connsys.dtsi",
                    '\t\tnofem: nofem {\n\t\t\tvid = <0>;\n'
                    '\t\t\tpid = <0>;\n\t\t\tstatus = "disabled";\n',
                    '\t\tnofem: nofem {\n\t\t\tvid = <0>;\n'
                    '\t\t\tpid = <0>;\n'),
     1, "pinned disabled-explicit=164, measured 163"),
    ("remover-override-usb-rodin-drift-fail",
     lambda r: edit(r, "mt6899-rodin.dts",
                    '&ssusb {\n\tstatus = "disabled";\n};\n', ''),
     1, "pinned status-assignments=230, measured 229"),
    ("okay-depois-disabled-continua-fail",
     lambda r: append_rodin(
         r, '\n&mdla {\n\tstatus = "okay";\n};\n'
            '&mdla {\n\tstatus = "disabled";\n};\n'),
     1, "/mdla: status \"okay\""),
    ("status-ok-alias-fail",
     lambda r: append_rodin(r, '\n&mdla {\n\tstatus = "ok";\n};\n'),
     1, "status 'ok'"),
    ("status-fail-valor-fail",
     lambda r: append_rodin(r, '\n&mdla {\n\tstatus = "fail";\n};\n'),
     1, "status 'fail'"),
    ("status-nao-string-fail",
     lambda r: append_rodin(r, '\n&mdla {\n\tstatus = <1>;\n};\n'),
     1, "non-string status"),
    # --- implicit (no status) fail-closed ---
    ("no-novo-sem-status-implicito-fail",
     lambda r: append_rodin(
         r, '\n/ {\n\tsoc {\n\t\tevil@12340000 {\n'
            '\t\t\tcompatible = "evil,device";\n\t\t};\n\t};\n};\n'),
     1, "implicitly enabled non-structural"),
    ("remover-status-de-disabled-fail",
     lambda r: edit(r, "mt6899-apu-root.dtsi",
                    'mdla: mdla {\n', 'mdla: mdla {\n', 1) or
     edit(r, "mt6899-rodin.dts", '&gpu {\n\tstatus = "disabled";\n};',
          '&gpu {\n};') or
     edit(r, "mt6899-gpu.dtsi", '\tstatus = "disabled";', ''),
     1, "gpu@13000000: no status"),
    ("no-novo-disabled-drift-de-contagem-fail",
     lambda r: append_rodin(
         r, '\n/ {\n\tsoc {\n\t\tnewdev@12340000 {\n'
            '\t\t\tcompatible = "new,device";\n'
            '\t\t\tstatus = "disabled";\n\t\t};\n\t};\n};\n'),
     1, "pinned total=409, measured 410"),
    # --- uart0 itself ---
    ("uart0-disabled-fail",
     lambda r: append_rodin(r, '\n&uart0 {\n\tstatus = "disabled";\n};\n'),
     1, "uart0 /soc/serial@11001000 is not the okay node"),
    # --- parser fail-closed ---
    ("label-desconhecido-fail",
     lambda r: append_rodin(r, '\n&nao_existe {\n\tstatus = "disabled";\n};\n'),
     1, "unknown label"),
    ("delete-node-fail",
     lambda r: append_rodin(r, '\n/ {\n\tsoc {\n\t\t/delete-node/ gpu@13000000;\n\t};\n};\n'),
     1, "unmodelled directive"),
    ("include-ausente-fail",
     lambda r: append_rodin(r, '\n#include "mt6899-nao-existe.dtsi"\n'),
     1, "missing include"),
    ("chave-desbalanceada-fail",
     lambda r: append_rodin(r, '\n&mdla {\n\tstatus = "disabled";\n'),
     1, "unbalanced braces"),
    ("comentario-okay-nao-dispara",
     lambda r: append_rodin(
         r, '\n/* &mdla { status = "okay"; }; */\n'),
     0, "PASS: 409 merged nodes"),
]


def main():
    base = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_BASE
    passed = failed = 0
    for name, mutate, want_rc, want in CASES:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_tree(base, tmp)
            if mutate:
                mutate(root)
            rc, out = run(root)
        ok = rc == want_rc and want in out
        print(f"{'PASS' if ok else 'FAIL'} {name}: rc={rc} :: "
              f"{out.splitlines()[0] if out else ''}")
        passed, failed = passed + ok, failed + (not ok)
    print(f"{passed}/{passed + failed} testes PASS")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
