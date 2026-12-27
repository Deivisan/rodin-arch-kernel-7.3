#!/usr/bin/env python3
"""MT6363 SPMI/regulator skeleton: checker PASS, mutants FAIL,
host-compiled gate logic (probe/rail-uV) fail-closed. HW=0."""
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts/check-rodin-mt6363-spmi-regulator-driver.py"
NEEDED = [
    "drivers/mfd/mt6363-rodin.h", "drivers/mfd/mt6363-rodin.c",
    "drivers/mfd/Kconfig.mt6363-rodin",
    "drivers/mfd/Makefile.mt6363-rodin",
    "arch/arm64/boot/dts/mediatek/mt6899-mt6363.dtsi",
    "arch/arm64/configs/rodin_defconfig",
    "scripts/ci/mini-build.sh", "scripts/ci/inject_mt6899_overlay.py",
]

HOST_C = r"""
#include <assert.h>
#include <stdio.h>
#include "mt6363-rodin.h"
int main(void) {
    struct mt6363_rodin_contract ok = { .reg_cells = 2, .irq_cells = 3,
        .child_count = 1, .regulators_child_count = 1,
        .regulators_reg_cells = 1, .usid = 4, .irq_usid = 4,
        .irq_flags = 4, .has_regulators_child = true,
        .regulators_reg = 0x30, .rail_count = 36 };
    struct mt6363_rodin_contract bad = ok;
    assert(mt6363_rodin_validate(&ok) == 0);
    assert(mt6363_rodin_probe_gate() == -19); /* perfeito recusa */
    bad.usid = 5; assert(mt6363_rodin_validate(&bad) == -22);
    bad = ok; bad.has_always_on = true;
    assert(mt6363_rodin_validate(&bad) == -22);
    bad = ok; bad.child_count = 2;
    assert(mt6363_rodin_validate(&bad) == -22);
    bad = ok; bad.rail_count = 35;
    assert(mt6363_rodin_validate(&bad) == -19);
    /* vemc idx 17: 1200000..3500000 */
    assert(mt6363_rodin_rail_uv_gate(17, 1800000, false, true) == -19);
    assert(mt6363_rodin_rail_uv_gate(17, 1800000, true, false) == -95);
    assert(mt6363_rodin_rail_uv_gate(17, 900000, true, true) == -34);
    assert(mt6363_rodin_rail_uv_gate(17, 1800000, true, true) == 0);
    /* isink_load idx 35: sem faixa vendor */
    assert(mt6363_rodin_rail_uv_gate(35, 1000000, true, true) == -95);
    assert(mt6363_rodin_rail_uv_gate(36, 1000000, true, true) == -22);
    puts("host gate OK");
    return 0;
}
"""


def run_checker(root):
    return subprocess.run([sys.executable, str(CHECKER), "--root",
                           str(root)], capture_output=True, text=True)


class Mt6363SpmiRegulatorDriver(unittest.TestCase):
    def mutant(self, rel, old, new):
        tmp = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        for f in NEEDED:
            dst = tmp / f
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ROOT / f, dst)
        p = tmp / rel
        text = p.read_text()
        self.assertIn(old, text)
        p.write_text(text.replace(old, new, 1))
        return run_checker(tmp)

    def test_checker_passes_on_tree(self):
        r = run_checker(ROOT)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_mutant_rail_range_drift_fails(self):
        r = self.mutant("drivers/mfd/mt6363-rodin.h",
                        '"mt6363_vemc", 1200000U', '"mt6363_vemc", 900000U')
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_mutant_spmi_write_fails(self):
        r = self.mutant("drivers/mfd/mt6363-rodin.c",
                        "module_spmi_driver(mt6363_driver);",
                        "module_spmi_driver(mt6363_driver);\n"
                        "/*x*/ int f(void){return spmi_ext_register_write(0,0,0,0);}")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_mutant_symbol_armed_fails(self):
        r = self.mutant("arch/arm64/configs/rodin_defconfig",
                        "# CONFIG_MFD_MT6363_RODIN is not set",
                        "CONFIG_MFD_MT6363_RODIN=y")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_host_gate_logic(self):
        cc = shutil.which("cc") or shutil.which("gcc")
        if not cc:
            self.skipTest("sem cc host")
        with tempfile.TemporaryDirectory() as td:
            td = pathlib.Path(td)
            shutil.copy(ROOT / "drivers/mfd/mt6363-rodin.h", td)
            (td / "host.c").write_text(HOST_C)
            subprocess.run([cc, "-std=c11", "-Wall", "-Wextra",
                            "-Werror", "-o", str(td / "host"),
                            str(td / "host.c")], check=True)
            r = subprocess.run([str(td / "host")], capture_output=True,
                               text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("host gate OK", r.stdout)


if __name__ == "__main__":
    unittest.main()
