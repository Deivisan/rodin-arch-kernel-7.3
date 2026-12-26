#!/usr/bin/env python3
"""Testes negativos do guard CCCI (lane drivers-extra 09).

Fixture sintetica em tmp; nunca toca a arvore real alem de leitura
opcional via RODIN73_ROOT. Rodar: python3 -m pytest <este arquivo>
ou direto (runner proprio, exit !=0 em falha).
"""
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve()
CHECKER = (HERE.parents[1] / "lab/swarm/drivers-extra-09-modem-ccci"
           / "check_modem_ccci_disabled.py")
spec = importlib.util.spec_from_file_location("chk", CHECKER)
chk = importlib.util.module_from_spec(spec)
spec.loader.exec_module(chk)

MODEM = """
mddriver: mddriver@d180000 {
\tcompatible = "mediatek,mddriver";
\treg = <0 0x0d180000 0 0x2000>;
\tstatus = "disabled";
};
ccifdriver: ccifdriver@10209000 {
\tcompatible = "mediatek,ccci_ccif";
\treg = <0 0x10209000 0 0x1000>, <0 0x1020a000 0 0x1000>;
\tinterrupts = <0 878 4>, <0 879 4>;
\tmediatek,sram-size = <512>;
\tstatus = "disabled";
};
dpmaif: dpmaif@10014000 {
\tcompatible = "mediatek,dpmaif";
\treg = <0 0x10014000 0 0>;
\tstatus = "disabled";
};
"""
BOARD = '&mddriver {\n\tstatus = "disabled";\n};\n' \
        '&ccifdriver {\n\tstatus = "disabled";\n};\n' \
        '&dpmaif {\n\tstatus = "disabled";\n};\n'


def fixture(modem=MODEM, board=BOARD, config=None, driver=False):
    root = Path(tempfile.mkdtemp(prefix="ccci09-"))
    d = root / chk.DTS_DIR
    d.mkdir(parents=True)
    (d / "mt6899-modem.dtsi").write_text(modem)
    (d / "mt6899-rodin.dts").write_text(board)
    if config is not None:
        c = root / "arch/arm64/configs"
        c.mkdir(parents=True)
        (c / "rodin_defconfig").write_text(config)
    if driver:
        dv = root / "drivers/misc"
        dv.mkdir(parents=True)
        (dv / "ccci.c").write_text(
            'static const struct of_device_id ids[] = '
            '{{.compatible = "mediatek,ccci_ccif"}};\n')
    return root


def run(root):
    return subprocess.run([sys.executable, str(CHECKER), str(root)],
                          capture_output=True, text=True).returncode


CASES = []


def case(name, expect):
    def deco(fn):
        CASES.append((name, expect, fn))
        return fn
    return deco


@case("positivo-fixture-disabled", 0)
def _():
    return fixture()


@case("flip-ccif-no-dtsi-sem-driver", 1)
def _():
    return fixture(modem=MODEM.replace(
        'mediatek,sram-size = <512>;\n\tstatus = "disabled";',
        'mediatek,sram-size = <512>;\n\tstatus = "okay";'))


@case("flip-board-override", 1)
def _():
    return fixture(board=BOARD.replace(
        '&dpmaif {\n\tstatus = "disabled";',
        '&dpmaif {\n\tstatus = "okay";'))


@case("status-ausente", 1)
def _():
    return fixture(modem=MODEM.replace(
        '\treg = <0 0x0d180000 0 0x2000>;\n\tstatus = "disabled";',
        '\treg = <0 0x0d180000 0 0x2000>;'))


@case("dpmaif-tamanho-inventado", 1)
def _():
    return fixture(modem=MODEM.replace("<0 0x10014000 0 0>",
                                       "<0 0x10014000 0 0x10000>"))


@case("clocks-pendurado", 1)
def _():
    return fixture(modem=MODEM.replace(
        '\tmediatek,sram-size = <512>;',
        '\tmediatek,sram-size = <512>;\n\tclocks = <&infracfg 1>;'))


@case("config-ccci-y", 1)
def _():
    return fixture(config="CONFIG_MTK_CCCI_DEVICES=y\n")


@case("flip-mesmo-com-driver-exige-revisao", 1)
def _():
    return fixture(driver=True, board=BOARD.replace(
        '&ccifdriver {\n\tstatus = "disabled";',
        '&ccifdriver {\n\tstatus = "okay";'))


@case("driver-presente-sem-flip-passa-e-reporta", 0)
def _():
    return fixture(driver=True)


@case("arvore-ausente-fail-closed", 2)
def _():
    return Path(tempfile.mkdtemp(prefix="ccci09-vazio-"))


def main():
    fails = 0
    for name, expect, fn in CASES:
        root = fn()
        try:
            got = run(root)
        finally:
            shutil.rmtree(root, ignore_errors=True)
        ok = got == expect
        fails += not ok
        print(f"{'PASS' if ok else 'FAIL'} {name} exit={got} want={expect}")
    real = os.environ.get("RODIN73_ROOT")
    if real:
        got = run(Path(real))
        ok = got == 0
        fails += not ok
        print(f"{'PASS' if ok else 'FAIL'} base-real-readonly exit={got}")
    print(f"{len(CASES) + bool(real) - fails} ok, {fails} fail")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
