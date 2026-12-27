#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Teste do gate anti merge-por-caminho MT6363 (HW=0).

Fixture sintetica minima: fragmento com main-pmic@4/regulators@30
1x + placa com &mt6363 disabled-only. Mutantes tem de reprovar;
mutante comentado e override de outro PMIC tem de passar.
"""
import importlib.util
import pathlib
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location(
    "path_merge",
    ROOT / "scripts/check-rodin-mt6363-spmi-path-merge.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

FRAG = """&spmi {
\tmt6363: main-pmic@4 {
\t\tcompatible = "mediatek,mt6363";
\t\tstatus = "disabled";
\t\tregulators@30 {
\t\t\tcompatible = "mediatek,mt6363-regulator";
\t\t\tstatus = "disabled";
\t\t\tmt6363_vbuck1: vbuck1 {
\t\t\t\tregulator-name = "mt6363_vbuck1";
\t\t\t\tregulator-min-microvolt = <300000>;
\t\t\t\tregulator-max-microvolt = <1193750>;
\t\t\t};
\t\t};
\t};
};
"""
BOARD = '&mt6363 {\n\tstatus = "disabled";\n};\n'

MUTANTS = {
    "spmi-path-merge": (
        "&spmi {\n\tmain-pmic@4 {\n\t\tregulators@30 {\n"
        "\t\t\tvbuck1 {\n"
        "\t\t\t\tregulator-max-microvolt = <3500000>;\n"
        "\t\t\t\tregulator-allowed-modes = <0 1 2 3>;\n"
        "\t\t\t\tregulator-allow-set-load;\n"
        "\t\t\t};\n\t\t};\n\t};\n};\n"),
    "path-ref": (
        "&{/soc/spmi@1cc04000/main-pmic@4/regulators@30/"
        "vbuck1} {\n\tregulator-max-microvolt = <3500000>;\n};\n"),
    "overlay-target": (
        "fragment@0 {\n\ttarget = <&mt6363_vbuck1>;\n"
        "\t__overlay__ {\n"
        "\t\tregulator-max-microvolt = <3500000>;\n\t};\n};\n"),
    "overlay-target-path": (
        'fragment@0 {\n\ttarget-path = "/soc/spmi@1cc04000/'
        'main-pmic@4/regulators@30/vbuck1";\n'
        "\t__overlay__ {\n"
        "\t\tregulator-max-microvolt = <3500000>;\n\t};\n};\n"),
    "delete-node": "&spmi {\n\t/delete-node/ main-pmic@4;\n};\n",
    "dup-regulators": (
        "&mt6363 {\n\tregulators@30 {\n\t\tvbuck1 {\n"
        "\t\t\tregulator-max-microvolt = <3500000>;\n"
        "\t\t};\n\t};\n};\n"),
}
def run(board):
    with tempfile.TemporaryDirectory() as td:
        dts = (pathlib.Path(td)
               / "arch/arm64/boot/dts/mediatek")
        dts.mkdir(parents=True)
        (dts / "mt6899-mt6363.dtsi").write_text(FRAG)
        (dts / "mt6899-rodin.dts").write_text(board)
        return mod.check(pathlib.Path(td))


def main():
    fails = run(BOARD)
    assert not fails, f"limpo reprovou: {fails}"
    commented = BOARD + "/*\n" + MUTANTS["spmi-path-merge"] + "*/\n"
    assert not run(commented), "mutante comentado reprovou"
    other = BOARD + ("&spmi {\n\tsecond-pmic@5 {\n"
                     "\t\tregulators@1c {\n\t\t};\n\t};\n};\n")
    assert not run(other), "outro PMIC (mt6368) reprovou"
    for name, mutant in MUTANTS.items():
        got = run(BOARD + mutant)
        assert got, f"mutante {name} PASSOU (gate aberto)"
        print(f"mutante {name}: FAIL ok ({got[0][:70]}...)")
    print(f"PASS: path-merge mt6363 limpo ok, "
          f"{len(MUTANTS)} mutantes reprovados, comentado/outro "
          "PMIC ok (NAO-FLASHABLE HW=0)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
