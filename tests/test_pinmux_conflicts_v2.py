#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Tests for check-rodin-pinmux-conflitos-v2.py (NAO-FLASHABLE, HW=0).

Run: python3 test_pinmux_conflicts_v2.py [tree-root]
Default tree: ~/workspace/kernel/73-consolidado-local/repo (read-only;
mutations run on a temp copy, the real tree is never touched).
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else \
    Path(__file__).resolve().parent.parent
CHECKER = Path(__file__).resolve().parent.parent / "scripts" / \
    "check-rodin-pinmux-conflitos-v2.py"
DTS_REL = "arch/arm64/boot/dts/mediatek"


def run(root):
    return subprocess.run([sys.executable, str(CHECKER), str(root)],
                          capture_output=True, text=True)


def mutated(mutate):
    tmp = Path(tempfile.mkdtemp(prefix="pinmux-v2-"))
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


def add_group(tmp, group):
    edit(tmp, "mt6899-pinmux.dtsi", "\tmsdc2_pins:",
         group + "\n\n\tmsdc2_pins:")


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


def test_pio_okay_fails():
    r = mutated(lambda t: edit(t, "mt6899-rodin.dts",
                               '&pio {\n\tstatus = "disabled";',
                               '&pio {\n\tstatus = "okay";'))
    assert r.returncode == 1


def test_a_pcie_claim_143_fails():
    r = mutated(lambda t: add_group(
        t, "\tpcie0_pins: pcie0-pins {\n"
           "\t\tpinmux = <PINMUX_GPIO143__FUNC_GPIO143>;\n\t};"))
    assert r.returncode == 1 and "dups=[143]" in r.stdout


def test_a_pcie_func_173_claim_fails():
    # Claiming pinfunc's real PERSTN pin is still inventing the owner.
    r = mutated(lambda t: add_group(
        t, "\tpcie0_pins: pcie0-pins {\n"
           "\t\tpinmux = <PINMUX_GPIO173__FUNC_PCIE_PERSTN>;\n\t};"))
    assert r.returncode == 1 and "no PCIE_* function" in r.stdout


def test_a_i2c3_okay_fails():
    r = mutated(lambda t: edit(t, "mt6899-rodin.dts",
                               '&i2c3 {\n\tstatus = "disabled";',
                               '&i2c3 {\n\tstatus = "okay";'))
    assert r.returncode == 1


def test_b_antsel_claim_13_fails():
    r = mutated(lambda t: add_group(
        t, "\tantsel_pins: antsel-pins {\n"
           "\t\tpinmux = <PINMUX_GPIO13__FUNC_ANT_SEL20>;\n\t};"))
    assert r.returncode == 1 and "ANT_SEL" in r.stdout


def test_b_antsel_range_180_claim_fails():
    r = mutated(lambda t: add_group(
        t, "\tconnfem_pins: connfem-pins {\n"
           "\t\tpinmux = <PINMUX_GPIO180__FUNC_ANT_SEL7>;\n\t};"))
    assert r.returncode == 1 and "ANT_SEL" in r.stdout


def test_b_connfem_okay_fails():
    r = mutated(lambda t: edit(t, "mt6899-rodin.dts",
                               '&connfem {\n\tstatus = "disabled";',
                               '&connfem {\n\tstatus = "okay";'))
    assert r.returncode == 1


def test_b_spi2_claim_drift_fails():
    r = mutated(lambda t: edit(t, "mt6899-pinmux.dtsi",
                               "PINMUX_GPIO14__FUNC_SPI2_MO",
                               "PINMUX_GPIO14__FUNC_GPIO14"))
    assert r.returncode == 1 and "exact claims" in r.stdout


def test_c_msdc1_claim_73_fails():
    r = mutated(lambda t: add_group(
        t, "\tmsdc1_pins: msdc1-pins {\n"
           "\t\tpinmux = <PINMUX_GPIO73__FUNC_MSDC1_CMD>;\n\t};"))
    assert r.returncode == 1 and "MSDC1" in r.stdout


def test_c_msdc1_dat_claim_74_fails():
    r = mutated(lambda t: add_group(
        t, "\tsd_pins: sd-pins {\n"
           "\t\tpinmux = <PINMUX_GPIO74__FUNC_MSDC1_DAT0>;\n\t};"))
    assert r.returncode == 1 and "MSDC1" in r.stdout


def test_c_mmc1_okay_fails():
    r = mutated(lambda t: edit(t, "mt6899-storage.dtsi",
                               "mmc1: mmc@11240000 {",
                               "mmc1: mmc@11240000 {\n\t\t\tstatus = \"okay\";"))
    assert r.returncode == 1


def test_gpio_phandle_73_fails():
    r = mutated(lambda t: edit(t, "mt6899-touch-focaltech.dtsi",
                               "&goodix_touch {",
                               "&goodix_touch {\n\tavdd-gpios = <&pio 73 0>;"))
    assert r.returncode == 1 and "phandle" in r.stdout


def append(tmp, name, text):
    p = tmp / DTS_REL / name
    p.write_text(p.read_text() + text)


def test_dup_override_okay_fails():
    # DTS later overrides win: first &i2c3 stays disabled, appended
    # second block flips it -- must fail (owner still UNDECIDED).
    r = mutated(lambda t: append(t, "mt6899-rodin.dts",
                                 '\n&i2c3 { status = "okay"; };\n'))
    assert r.returncode == 1 and "duplicate &i2c3" in r.stdout


def test_dup_override_okay_other_fragment_fails():
    r = mutated(lambda t: append(t, "mt6899-connsys.dtsi",
                                 '\n&connfem { status = "okay"; };\n'))
    assert r.returncode == 1 and "duplicate &connfem" in r.stdout


def test_antsel_group_outside_pinmux_fails():
    r = mutated(lambda t: append(
        t, "mt6899-connsys.dtsi",
        "\n&pio { antsel_pins: antsel-pins {"
        " pinmux = <PINMUX_GPIO13__FUNC_ANT_SEL20>; }; };\n"))
    assert r.returncode == 1 and "ANT_SEL" in r.stdout


def test_gpio145_group_outside_pinmux_fails():
    r = mutated(lambda t: append(
        t, "mt6899-pcie.dtsi",
        "\n&pio { pcie_pins: pcie-pins {"
        " pinmux = <PINMUX_GPIO145__FUNC_GPIO145>; }; };\n"))
    assert r.returncode == 1 and "GPIO145" in r.stdout


def test_b_antsel_second_option_111_112_claim_fails():
    # Plain-GPIO claim on the ANT_SEL20/21 second-option pins still
    # invents an owner for the unresolved ANTSEL set.
    r = mutated(lambda t: add_group(
        t, "\tconnfem_pins: connfem-pins {\n"
           "\t\tpinmux = <PINMUX_GPIO111__FUNC_GPIO111>,"
           " <PINMUX_GPIO112__FUNC_GPIO112>;\n\t};"))
    assert r.returncode == 1 and "GPIO111/112" in r.stdout


def test_pinctrl_names_only_fails():
    r = mutated(lambda t: append(
        t, "mt6899-nfc.dtsi",
        '\n&nfc_nxp { pinctrl-names = "default"; };\n'))
    assert r.returncode == 1 and "pinctrl-names" in r.stdout


def test_undecided_doc_deleted_fails():
    r = mutated(lambda t: edit(t, "mt6899-connsys.dtsi",
                               "GPIO111/112 ANT_SEL20/21",
                               "(removed)"))
    assert r.returncode == 1 and "unresolved" in r.stdout


def test_shape_phandle_73_fails():
    # excecao shape e so dvdd GPIO72: 73 no shape reprova
    r = mutated(lambda t: append(
        t, "mt6899-rodin-panel-o10-shape.dts",
        "\n&goodix_touch { avdd-gpios = <&pio 73 0>; };\n"))
    assert r.returncode == 1 and "phandle" in r.stdout


def test_phandle_72_fora_shape_fails():
    # GPIO72 fora dos 2 shape exatos segue proibido
    r = mutated(lambda t: append(
        t, "mt6899-connsys.dtsi",
        "\n&connfem { dvdd-gpios = <&pio 72 0>; };\n"))
    assert r.returncode == 1 and "phandle" in r.stdout


if __name__ == "__main__":
    for name, fn in sorted(dict(globals()).items()):
        if name.startswith("test_"):
            fn()
            print(f"PASS {name}")
    print("all tests passed")
