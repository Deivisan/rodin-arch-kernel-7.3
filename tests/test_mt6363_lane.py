#!/usr/bin/env python3
"""Negative tests for lane 04 MT6363 checker.  Every mutation of
the real DTS / guard must FAIL; the unmutated inputs must PASS."""
import pathlib
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent.parent
CHECK = HERE / "scripts/check-mt6363-lane.py"
DTS = HERE / "arch/arm64/boot/dts/mediatek/mt6899-mt6363.dtsi"
GUARD = HERE / "lab/metodologia-73/04-mt6363/drivers/mfd/mt6363-rodin-guard.c"
BINDING = (HERE / "lab/metodologia-73/04-mt6363/Documentation/"
           "devicetree/bindings/mfd/mediatek,mt6363.yaml")


def run(dts_text=None, guard_text=None):
    with tempfile.TemporaryDirectory() as td:
        td = pathlib.Path(td)
        d, g = td / "x.dtsi", td / "x.c"
        d.write_text(DTS.read_text() if dts_text is None else dts_text)
        g.write_text(GUARD.read_text() if guard_text is None
                     else guard_text)
        r = subprocess.run([sys.executable, str(CHECK), str(d),
                            str(g), str(BINDING)],
                           capture_output=True, text=True, timeout=30)
        return r.returncode, r.stdout + r.stderr


def main():
    dts, guard = DTS.read_text(), GUARD.read_text()
    cases = [
        ("baseline real DTS+guard PASS", {}, 0),
        ("enable node", {"dts_text": dts.replace(
            'status = "disabled";', 'status = "okay";', 1)}, 1),
        ("drop status", {"dts_text": dts.replace(
            'status = "disabled";', "", 1)}, 1),
        ("always-on rail", {"dts_text": dts.replace(
            'regulator-name = "mt6363_vemc";',
            'regulator-name = "mt6363_vemc";\n'
            "\t\t\t\tregulator-always-on;", 1)}, 1),
        ("boot-on rail", {"dts_text": dts.replace(
            'regulator-name = "mt6363_vio18";',
            'regulator-name = "mt6363_vio18";\n'
            "\t\t\t\tregulator-boot-on;", 1)}, 1),
        ("wrong SPMI slave", {"dts_text": dts.replace(
            "reg = <0x4 0>;", "reg = <0x5 0>;", 1)}, 1),
        ("vendor interrupts restored", {"dts_text": dts.replace(
            "reg = <0x4 0>;", "reg = <0x4 0>;\n\t\tinterrupts = <4>;",
            1)}, 1),
        ("supply wired", {"dts_text": dts.replace(
            "regulators@30 {",
            "vcc-supply = <&mt6363_vemc>;\n\t\tregulators@30 {",
            1)}, 1),
        ("rail dropped", {"dts_text": dts.replace(
            "mt6363_vemc: vemc {", "mt6363_vemc_x: vemc {", 1)}, 1),
        ("empty DTS", {"dts_text": ""}, 1),
        ("false DTS", {"dts_text": "false\n"}, 1),
        ("guard probe succeeds", {"guard_text": guard.replace(
            "return -ENODEV;", "return 0;")}, 1),
        ("guard registers regulator", {"guard_text": guard.replace(
            "return -ENODEV;",
            "devm_regulator_register(0, 0, 0);\n\treturn -ENODEV;")},
         1),
        ("guard writes regmap", {"guard_text": guard.replace(
            "return -ENODEV;",
            "regmap_write(0, 0, 0);\n\treturn -ENODEV;")}, 1),
        ("guard wrong compatible", {"guard_text": guard.replace(
            '"mediatek,mt6363"', '"mediatek,mt6368"')}, 1),
        ("empty guard", {"guard_text": ""}, 1),
    ]
    bad = 0
    for name, kw, want in cases:
        rc, out = run(**kw)
        ok = (rc == 0) == (want == 0)
        print(f"{'PASS' if ok else 'FAIL'}: {name} rc={rc}")
        if not ok:
            bad += 1
            print(out)
    print(f"{len(cases) - bad}/{len(cases)} cases ok")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
