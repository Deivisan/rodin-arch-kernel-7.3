#!/usr/bin/env python3
"""MT6363 SPMI/regulator skeleton + ops contract: checker PASS,
mutants FAIL, host-compiled gates (probe/rail-uV/set_voltage
window/mode/set_load/ramp/irq-spec) fail-closed. HW=0."""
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
    "Documentation/devicetree/bindings/mfd/mediatek,mt6363.yaml",
]

HOST_C = r"""
#include <assert.h>
#include <stdio.h>
#include "mt6363-rodin.h"
int main(void) {
    struct mt6363_rodin_contract ok = { .reg_cells = 2, .irq_cells = 3,
        .child_count = 2, .regulators_child_count = 1,
        .auxadc_child_count = 1, .auxadc_ok = true,
        .regulators_reg_cells = 1, .usid = 4, .irq_usid = 4,
        .irq_flags = 4, .has_regulators_child = true,
        .regulators_reg = 0x30, .rail_count = 36,
        .regulators_name_ok = true, .regulators_disabled = true,
        .irq_shape_ok = true };
    struct mt6363_rodin_contract bad = ok;
    assert(mt6363_rodin_validate(&ok) == 0);
    assert(mt6363_rodin_probe_gate() == -19); /* perfeito recusa */
    bad.usid = 5; assert(mt6363_rodin_validate(&bad) == -22);
    bad = ok; bad.has_always_on = true;
    assert(mt6363_rodin_validate(&bad) == -22);
    bad = ok; bad.regulators_name_ok = false;
    assert(mt6363_rodin_validate(&bad) == -22);
    bad = ok; bad.regulators_disabled = false;
    assert(mt6363_rodin_validate(&bad) == -22);
    bad = ok; bad.irq_shape_ok = false;
    assert(mt6363_rodin_validate(&bad) == -22);
    bad = ok; bad.rail_mismatch_count = 1;
    assert(mt6363_rodin_validate(&bad) == -22);
    bad = ok; bad.child_count = 1; /* sem o adc do binding */
    assert(mt6363_rodin_validate(&bad) == -22);
    bad = ok; bad.auxadc_ok = false;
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

    /* ops: janela set_voltage do vemc (idx 17) */
    { u32 lo = 9, hi = 9;
      assert(mt6363_rodin_rail_set_voltage_window(
          17, 1800000, 1900000, true, true, &lo, &hi) == 0);
      assert(lo == 1800000 && hi == 1900000);
      assert(mt6363_rodin_rail_set_voltage_window(
          17, 900000, 1800000, true, true, &lo, &hi) == 0);
      assert(lo == 1200000 && hi == 1800000); /* clamp so p/ dentro */
      assert(mt6363_rodin_rail_set_voltage_window(
          17, 3000000, 5000000, true, true, &lo, &hi) == 0);
      assert(lo == 3000000 && hi == 3500000);
      assert(mt6363_rodin_rail_set_voltage_window(
          17, 2000000, 1000000, true, true, &lo, &hi) == -22);
      assert(lo == 0 && hi == 0); /* invertido: janela zerada */
      assert(mt6363_rodin_rail_set_voltage_window(
          17, 0, 1000000, true, true, &lo, &hi) == -34);
      assert(mt6363_rodin_rail_set_voltage_window(
          17, 3600000, 4000000, true, true, &lo, &hi) == -34);
      assert(mt6363_rodin_rail_set_voltage_window(
          17, 1800000, 1900000, false, true, &lo, &hi) == -19);
      assert(mt6363_rodin_rail_set_voltage_window(
          17, 1800000, 1900000, true, false, &lo, &hi) == -95);
      assert(mt6363_rodin_rail_set_voltage_window(
          35, 1000000, 1000000, true, true, &lo, &hi) == -95);
      assert(mt6363_rodin_rail_set_voltage_window(
          36, 1000000, 1000000, true, true, &lo, &hi) == -22);
      assert(mt6363_rodin_rail_set_voltage_window(
          17, 1800000, 1900000, true, true, NULL, &hi) == -22);
    }
    /* ops: mode (vbuck1 idx1 <0 1 2>; vsram_apu idx16 <0 2>) */
    assert(mt6363_rodin_rail_mode_gate(1, 1, true, true) == 0);
    assert(mt6363_rodin_rail_mode_gate(1, 3, true, true) == -22);
    assert(mt6363_rodin_rail_mode_gate(16, 1, true, true) == -22);
    assert(mt6363_rodin_rail_mode_gate(16, 2, true, true) == 0);
    assert(mt6363_rodin_rail_mode_gate(35, 0, true, true) == -95);
    assert(mt6363_rodin_rail_mode_gate(1, 0, false, true) == -19);
    /* ops: set_load (vemc permite; vbuck1 nao) */
    assert(mt6363_rodin_rail_set_load_gate(17, 100000, true, true) == 0);
    assert(mt6363_rodin_rail_set_load_gate(1, 100000, true, true) == -95);
    assert(mt6363_rodin_rail_set_load_gate(17, -1, true, true) == -22);
    assert(mt6363_rodin_rail_set_load_gate(17, 0, true, false) == -95);
    /* ops: ramp vendor (vemc 680us, vio075 idx28 3000us) */
    { u32 d = 9;
      assert(mt6363_rodin_rail_ramp_delay_us(17, &d) == 0 && d == 680);
      assert(mt6363_rodin_rail_ramp_delay_us(28, &d) == 0 && d == 3000);
      assert(mt6363_rodin_rail_ramp_delay_us(35, &d) == -95 && d == 0);
      assert(mt6363_rodin_rail_ramp_delay_us(36, &d) == -22);
    }
    /* irq spec gate: so <4 0 4> de 3 celulas, dominio provado */
    assert(mt6363_rodin_irq_spec_gate(3, 4, 0, 4, true, true) == 0);
    assert(mt6363_rodin_irq_spec_gate(3, 4, 0, 4, false, true) == -19);
    assert(mt6363_rodin_irq_spec_gate(3, 4, 0, 4, true, false) == -95);
    assert(mt6363_rodin_irq_spec_gate(2, 4, 0, 4, true, true) == -22);
    assert(mt6363_rodin_irq_spec_gate(3, 5, 0, 4, true, true) == -22);
    assert(mt6363_rodin_irq_spec_gate(3, 4, 1, 4, true, true) == -22);
    assert(mt6363_rodin_irq_spec_gate(3, 4, 0, 1, true, true) == -22);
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


    def test_mutant_rail_range_inverted_fails(self):
        r = self.mutant("drivers/mfd/mt6363-rodin.h",
                        '"mt6363_vemc", 1200000U, 3500000U',
                        '"mt6363_vemc", 3500000U, 1200000U')
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_mutant_ramp_drift_fails(self):
        r = self.mutant("drivers/mfd/mt6363-rodin.h",
                        '"mt6363_vemc", 1200000U, 3500000U, 680U',
                        '"mt6363_vemc", 1200000U, 3500000U, 180U')
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_mutant_modes_drift_fails(self):
        r = self.mutant("drivers/mfd/mt6363-rodin.h",
                        '"mt6363_vsram_apu", 400000U, 1193750U, 180U, 5U',
                        '"mt6363_vsram_apu", 400000U, 1193750U, 180U, 7U')
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_mutant_set_load_flip_fails(self):
        r = self.mutant("drivers/mfd/mt6363-rodin.h",
                        '"mt6363_vbuck1", 300000U, 1193750U, 180U, 7U, false',
                        '"mt6363_vbuck1", 300000U, 1193750U, 180U, 7U, true')
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_mutant_dts_limit_wrong_fails(self):
        r = self.mutant(
            "arch/arm64/boot/dts/mediatek/mt6899-mt6363.dtsi",
            "regulator-max-microvolt = <3500000>;",
            "regulator-max-microvolt = <3000000>;")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_mutant_irq_binding_cells_fails(self):
        r = self.mutant(
            "Documentation/devicetree/bindings/mfd/mediatek,mt6363.yaml",
            '"#interrupt-cells":\n    const: 3',
            '"#interrupt-cells":\n    const: 2')
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_mutant_irq_dts_spec_fails(self):
        r = self.mutant(
            "arch/arm64/boot/dts/mediatek/mt6899-mt6363.dtsi",
            "interrupts = <4 0 4>;", "interrupts = <4 1 4>;")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_mutant_irq_header_flags_fails(self):
        r = self.mutant("drivers/mfd/mt6363-rodin.h",
                        "#define MT6363_RODIN_IRQ_FLAGS\t\t4U",
                        "#define MT6363_RODIN_IRQ_FLAGS\t\t1U")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_mutant_binding_reg_usid_fails(self):
        r = self.mutant(
            "Documentation/devicetree/bindings/mfd/mediatek,mt6363.yaml",
            "  reg:\n    items:\n      - items:\n"
            "          - const: 4\n",
            "  reg:\n    items:\n      - items:\n"
            "          - const: 5\n")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_mutant_binding_irq_usid_fails(self):
        r = self.mutant(
            "Documentation/devicetree/bindings/mfd/mediatek,mt6363.yaml",
            "  interrupts:\n    items:\n      - items:\n"
            "          - const: 4\n",
            "  interrupts:\n    items:\n      - items:\n"
            "          - const: 5\n")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_mutant_header_usid_fails(self):
        r = self.mutant("drivers/mfd/mt6363-rodin.h",
                        "#define MT6363_RODIN_USID\t\t4U",
                        "#define MT6363_RODIN_USID\t\t5U")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_mutant_probe_gate_return_zero_fails(self):
        r = self.mutant(
            "drivers/mfd/mt6363-rodin.h",
            "static inline int mt6363_rodin_probe_gate(void)\n{\n"
            "\treturn -MT6363_RODIN_ENODEV;",
            "static inline int mt6363_rodin_probe_gate(void)\n{\n"
            "\treturn 0;\n\treturn -MT6363_RODIN_ENODEV;")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_mutant_probe_gate_trocado_por_zero_fails(self):
        r = self.mutant("drivers/mfd/mt6363-rodin.c",
                        "mt6363_rodin_probe_gate()", "0")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_mutant_compatible_extra_via_macro_fails(self):
        r = self.mutant(
            "drivers/mfd/mt6363-rodin.c",
            '{ .compatible = "mediatek,mt6363" },',
            '{ .compatible = "mediatek,mt6363" },\n'
            '\t{ .compatible = MT6363_EXTRA_COMPAT },')
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_mutant_adc_compatible_drift_fails(self):
        r = self.mutant(
            "arch/arm64/boot/dts/mediatek/mt6899-mt6363.dtsi",
            'compatible = "mediatek,mt6363-auxadc";',
            'compatible = "mediatek,mt6363-auxadc-x";')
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
