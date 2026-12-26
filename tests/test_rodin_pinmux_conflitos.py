#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Tests for scripts/check-rodin-pinmux-conflitos.py (NAO-FLASHABLE).

Run from repo root: python3 -m pytest tests/test_rodin_pinmux_conflitos.py
or plain:           python3 tests/test_rodin_pinmux_conflitos.py
Mutations run on a temp copy; the real tree is never touched.
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts/check-rodin-pinmux-conflitos.py"
DTS_REL = "arch/arm64/boot/dts/mediatek"


def run(root):
    return subprocess.run([sys.executable, str(CHECKER), str(root)],
                          capture_output=True, text=True)


def mutated(mutate):
    tmp = Path(tempfile.mkdtemp(prefix="pinmux-conflitos-"))
    try:
        shutil.copytree(ROOT / DTS_REL, tmp / DTS_REL)
        shutil.copytree(ROOT / "include", tmp / "include")
        mutate(tmp)
        return run(tmp)
    finally:
        shutil.rmtree(tmp)


def edit(tmp, name, old, new):
    p = tmp / DTS_REL / name
    text = p.read_text()
    assert old in text, f"anchor missing in {name}: {old!r}"
    p.write_text(text.replace(old, new, 1))


def test_tree_passes():
    r = run(ROOT)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "owner UNDECIDED" in r.stdout


def test_pinctrl0_consumer_fails():
    r = mutated(lambda t: edit(t, "mt6899-nfc.dtsi",
                               'status = "disabled";\n\n\t/* NXP NFCC',
                               'pinctrl-0 = <&i2c3_pins>;\n'
                               '\tstatus = "disabled";\n\n\t/* NXP NFCC'))
    assert r.returncode == 1 and "pinctrl-N" in r.stdout


def test_double_claim_143_fails():
    # PCIe side claiming GPIO143 as plain GPIO = the exact conflict.
    r = mutated(lambda t: edit(
        t, "mt6899-pinmux.dtsi", "\tmsdc2_pins:",
        "\tpcie0_pins: pcie0-pins {\n"
        "\t\tpinmux = <PINMUX_GPIO143__FUNC_GPIO143>;\n\t};\n\n\tmsdc2_pins:"))
    assert r.returncode == 1 and "dups=[143]" in r.stdout


def test_pio_okay_fails():
    r = mutated(lambda t: edit(t, "mt6899-rodin.dts",
                               '&pio {\n\tstatus = "disabled";',
                               '&pio {\n\tstatus = "okay";'))
    assert r.returncode == 1


def test_pcie0_okay_fails():
    r = mutated(lambda t: edit(t, "mt6899-pcie.dtsi",
                               "max-link-speed = <3>;",
                               'max-link-speed = <3>;\n\tstatus = "okay";'))
    # first status= in node wins in checker regex scope; either way the
    # disabled assertion must break
    assert r.returncode == 1


if __name__ == "__main__":
    for name, fn in sorted(dict(globals()).items()):
        if name.startswith("test_"):
            fn()
            print(f"PASS {name}")
    print("all tests passed")
