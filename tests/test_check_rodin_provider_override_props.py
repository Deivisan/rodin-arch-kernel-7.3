#!/usr/bin/env python3
"""Mutantes do gate de override scpsys/mt6363 (noite-0842/08).

Arvore sintetica minima: override so com status="disabled" passa;
mutacao de propriedade sem flip (tensao, supply, cells, reg de
dominio, delete-*, status okay) reprova. NAO-FLASHABLE, HW=0.
"""
import pathlib
import subprocess
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent.parent
CHECK = HERE / "scripts/check-rodin-provider-override-props.py"
DTS = "arch/arm64/boot/dts/mediatek"


def run(board):
    with tempfile.TemporaryDirectory() as td:
        d = pathlib.Path(td) / DTS
        d.mkdir(parents=True)
        (d / "mt6899-mt6363.dtsi").write_text("/* frag */\n")
        (d / "mt6899-scpsys.dtsi").write_text("/* frag */\n")
        (d / "mt6899-rodin.dts").write_text(board)
        p = subprocess.run([sys.executable, str(CHECK), td],
                           capture_output=True, text=True)
        return p.returncode, p.stdout + p.stderr


class OverrideProps(unittest.TestCase):
    def test_status_disabled_passa(self):
        rc, out = run('&mt6363 {\n\tstatus = "disabled";\n};\n')
        self.assertEqual(rc, 0, out)

    def test_sem_override_passa(self):
        rc, out = run("/* placa sem override de provider */\n")
        self.assertEqual(rc, 0, out)

    def test_mutantes_reprovam(self):
        mutants = {
            "max-microvolt": "&mt6363_vbuck2 {\n"
                "\tregulator-max-microvolt = <5000000>;\n};\n",
            "vin-supply aninhado": "&mt6363 {\n\tregulators@30 {\n"
                "\t\tvbuck2 { vin-supply = <&mt6368_vbuck1>; };\n"
                "\t};\n};\n",
            "initial-mode": "&mt6363_vemc {\n"
                "\tregulator-initial-mode = <2>;\n};\n",
            "power-domain-cells": "&scpsys {\n"
                "\t#power-domain-cells = <2>;\n};\n",
            "reg dominio": "&hfrpsys {\n\tpower-domain@2 {\n"
                "\t\treg = <3>;\n\t};\n};\n",
            "path base": "&{/soc/power-controller@1c001000} {\n"
                "\treg = <0 0x1c001000 0 0x2000>;\n};\n",
            "delete-property": "&mt6363 {\n"
                "\t/delete-property/ status;\n};\n",
            "status okay": '&scpsys {\n\tstatus = "okay";\n};\n',
            "disabled+mutacao": "&mt6363 {\n"
                '\tstatus = "disabled";\n'
                "\tinterrupts = <4 0 0>;\n};\n",
        }
        for name, board in mutants.items():
            with self.subTest(mutante=name):
                rc, out = run(board)
                self.assertNotEqual(rc, 0, f"{name} passou: {out}")


if __name__ == "__main__":
    unittest.main()
