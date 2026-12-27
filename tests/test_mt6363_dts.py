#!/usr/bin/env python3
"""Lane 11 integrada: positivo + mutacoes (stdlib)."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from check_mt6363_dts import check

D = ROOT / "arch/arm64/boot/dts/mediatek"


class Mt6363Dts(unittest.TestCase):
    def mutated(self, fname, old, new):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        for f in ("mt6899.dtsi", "mt6899-mt6363.dtsi"):
            shutil.copyfile(D / f, tmp / f)
        p = tmp / fname
        t = p.read_text()
        self.assertIn(old, t)
        p.write_text(t.replace(old, new, 1))
        return check(tmp)

    def test_positivo(self):
        self.assertEqual(check(D), [])

    def test_cli_positivo(self):
        r = subprocess.run(
            [sys.executable,
             str(ROOT / "scripts/check_mt6363_dts.py")],
            capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_mt6363_1cell_fails(self):
        self.assertTrue(self.mutated("mt6899-mt6363.dtsi",
                                     "interrupts = <4 0 4>;",
                                     "interrupts = <4>;"))

    def test_mt6368_sem_correcao_fails(self):  # fragmento so junto
        self.assertTrue(self.mutated("mt6899.dtsi",
                                     "interrupts = <5 0 4>;",
                                     "interrupts = <5>;"))

    def test_spmi_sem_controller_fails(self):
        self.assertTrue(self.mutated("mt6899.dtsi",
                                     "interrupt-controller;\n\t		#interrupt-cells = <3>;",
                                     "interrupt-controller;\n\t		#interrupt-cells = <1>;"))

    def test_always_on_e_okay_fail(self):
        self.assertTrue(self.mutated("mt6899-mt6363.dtsi",
                                     'regulator-name = "mt6363_vemc";',
                                     'regulator-name = "mt6363_vemc";\n'
                                     "\t\t\t\tregulator-always-on;"))
        self.assertTrue(self.mutated("mt6899-mt6363.dtsi",
                                     'status = "disabled";',
                                     'status = "okay";'))


if __name__ == "__main__":
    unittest.main(verbosity=2)
