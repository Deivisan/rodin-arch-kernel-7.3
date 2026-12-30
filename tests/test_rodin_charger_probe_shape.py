#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Mutantes do checker charger-probe-shape + gate host (HW=0).

Forma DT inventada/fora do pin tem de reprovar: prop extra no
binding, flip de status aceito no probe, allowlist alargada
p/ gpios, denylist de volta, filho aceito, compatible com
fallback, escrita I2C/regmap, wiring CI removido.
"""
import pathlib, shutil, subprocess, tempfile, unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts/check-rodin-charger-probe-shape.py"
FILES = (
    "drivers/power/supply/mt6363-charger-rodin.c",
    "drivers/power/supply/mt6363-charger-gate.h",
    "Documentation/devicetree/bindings/power/supply/"
    "mediatek,mt6363-charger.yaml",
    ".github/workflows/ci-guardas.yml",
)
DRV, GATE, BIND, CI = FILES


def run(root):
    return subprocess.run(
        ["python3", str(CHECKER), "--root", str(root)],
        capture_output=True, text=True, timeout=30)


class ChargerProbeShape(unittest.TestCase):
    def fixture(self, td):
        for rel in FILES:
            dst = td / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / rel, dst)

    def test_pristine_e_mutantes(self):
        muts = [
            ("allowlist removida", DRV,
             "for_each_property_of_node(np, prop)", "if (0)"),
            ("flip okay aceito", DRV,
             'strcmp(status, "disabled")', 'strcmp(status, "okay")'),
            ("allowlist alargada gpios", DRV,
             'strcmp(prop->name, "phandle")',
             'strcmp(prop->name, "gpios")'),
            ("denylist de volta", DRV, ".limits_validated = 0",
             '.limits_validated = of_property_present(np, "reg")'),
            ("filho aceito", DRV,
             "for_each_child_of_node(np, child)", "if (0)"),
            ("compatible fallback aceito", DRV,
             'of_property_count_strings(np, "compatible") != 1',
             'of_property_count_strings(np, "compatible") < 1'),
            ("escrita regmap", DRV, "return -EOPNOTSUPP;",
             "regmap_write(r, 0, 1); return -EOPNOTSUPP;"),
            ("limits validados", DRV, ".limits_validated = 0",
             ".limits_validated = 1"),
            ("gate sem recusa forma", GATE,
             "if (in->has_unaudited_props)", "if (0)"),
            ("binding prop inventada", BIND, "  status:\n",
             "  rodin,charge-enable:\n    type: boolean\n  status:\n"),
            ("binding sem required status", BIND, "  - status\n", ""),
            ("binding unevaluated true", BIND,
             "unevaluatedProperties: false",
             "unevaluatedProperties: true"),
            ("binding status okay", BIND, "const: disabled",
             "const: okay"),
            ("ci sem wiring checker", CI,
             "python3 scripts/check-rodin-charger-probe-shape.py",
             "true # removido"),
            ("ci sem wiring teste", CI,
             "python3 tests/test_rodin_charger_probe_shape.py",
             "true # removido"),
        ]
        with tempfile.TemporaryDirectory() as td:
            td = pathlib.Path(td)
            self.fixture(td)
            r = run(td)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            for name, rel, old, new in muts:
                with self.subTest(mutante=name):
                    p = td / rel
                    orig = p.read_text()
                    self.assertIn(old, orig, name)
                    p.write_text(orig.replace(old, new, 1))
                    r = run(td)
                    self.assertNotEqual(r.returncode, 0,
                                        f"{name} passou: {r.stdout}")
                    p.write_text(orig)
            r = run(td)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_gate_forma_fora_do_pin_recusa_host(self):
        harness = r"""
#include <errno.h>
#include <stdio.h>
#include "mt6363-charger-gate.h"
int main(void) {
    /* Tudo "validado" menos a forma: ainda -ENODEV. */
    struct mt6363_charger_gate_in in = { 1, 1, 1, 1, 1, 1 };
    if (mt6363_charger_gate(&in) != -ENODEV) return 1;
    in.has_unaudited_props = 0;
    in.limits_validated = 0;
    if (mt6363_charger_gate(&in) != -EOPNOTSUPP) return 2;
    printf("GATE-SHAPE PASS\n");
    return 0;
}
"""
        with tempfile.TemporaryDirectory() as td:
            td = pathlib.Path(td)
            (td / "h.c").write_text(harness)
            ps = ROOT / "drivers/power/supply"
            r = subprocess.run(
                ["cc", "-std=c11", "-Wall", "-Wextra", "-Werror",
                 f"-I{ps}", str(td / "h.c"), "-o", str(td / "h")],
                capture_output=True, text=True, timeout=30)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r = subprocess.run([str(td / "h")], capture_output=True,
                               text=True, timeout=30)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("GATE-SHAPE PASS", r.stdout)


if __name__ == "__main__":
    unittest.main()
