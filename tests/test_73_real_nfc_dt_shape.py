#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Lane2: forma DT exata do NFC MT6899, fail-closed offline.

NAO-FLASHABLE, HW=0, sem flip/credito.  O binding define so
compatible/reg/status (unevaluatedProperties: false), mas o
gate runtime era denylist de familias: prop desconhecida
("nxp,ven-pin", "label", "phandle", "supply") nao gerava drift,
segunda string de compatible (claim de chip atras da vendor),
segunda celula de reg e status ausente/"fail" (indisponivel p/
of_device_is_available, igual a "disabled") passavam como
identidade exata -ENODEV.  Agora: allowlist de props + prova
positiva dt_shape_exact (3 props, 0 filhos, 1 compatible exata,
reg 1 celula 0x28, status exatamente "disabled"); sem prova e
drift -EINVAL.  Mutantes do header sao compilados e rodados:
cada um tem que reprovar o snippet host.
Roda no CI pelo glob tests/test_73_real_*.py
(scripts/ci/run-lane-tests.sh, shards testes-a/testes-b).
Run: python3 -m unittest tests.test_73_real_nfc_dt_shape
"""
import pathlib
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
GATE = ROOT / "drivers/nfc/nfc-mt6899-rodin-gate.h"
DRIVER = ROOT / "drivers/nfc/nfc-mt6899-rodin.c"
DTS = ROOT / "arch/arm64/boot/dts/mediatek/mt6899-nfc.dtsi"
BINDING = (ROOT / "Documentation/devicetree/bindings/nfc/"
           "qcom,nq-nci.yaml")

SRC = r"""
#include <assert.h>
#include <stdio.h>
#define RODIN_NFC_COMPAT "qcom,nq-nci"
#include "gate.h"

static struct rodin_nfc_dt_shape exact_shape(void)
{
	struct rodin_nfc_dt_shape s = {
		.prop_count = 3, .child_count = 0,
		.compatible_count = 1, .compatible_exact = true,
		.reg_cells = 1, .reg_value = RODIN_NFC_I2C_ADDR,
		.status = "disabled",
	};
	return s;
}

int main(void)
{
	struct rodin_nfc_dt_shape s = exact_shape();
	struct rodin_nfc_gate_data d = {
		.compatible = RODIN_NFC_COMPAT,
		.i2c_addr = RODIN_NFC_I2C_ADDR,
		.transport = RODIN_NFC_TRANSPORT_I2C,
	};

	/* Sem prova positiva de forma: drift, nunca exato. */
	assert(rodin_nfc_drift_mask(&d) == RODIN_NFC_DRIFT_DT_SHAPE);
	assert(rodin_nfc_identity_gate(&d) == -EINVAL);
	d.dt_shape_exact = true;
	assert(rodin_nfc_drift_mask(&d) == 0);
	assert(rodin_nfc_identity_gate(&d) == -ENODEV);

	/* Forma exata e cada desvio dela. */
	assert(rodin_nfc_dt_shape_exact(&s));
	assert(!rodin_nfc_dt_shape_exact(NULL));
	s.prop_count = 2; assert(!rodin_nfc_dt_shape_exact(&s));
	s.prop_count = 4; assert(!rodin_nfc_dt_shape_exact(&s));
	s = exact_shape(); s.child_count = 1;
	assert(!rodin_nfc_dt_shape_exact(&s));
	s = exact_shape(); s.compatible_count = 0;
	assert(!rodin_nfc_dt_shape_exact(&s));
	s = exact_shape(); s.compatible_count = 2;
	assert(!rodin_nfc_dt_shape_exact(&s));
	s = exact_shape(); s.compatible_exact = false;
	assert(!rodin_nfc_dt_shape_exact(&s));
	s = exact_shape(); s.reg_cells = 0;
	assert(!rodin_nfc_dt_shape_exact(&s));
	s = exact_shape(); s.reg_cells = 2;
	assert(!rodin_nfc_dt_shape_exact(&s));
	s = exact_shape(); s.reg_value = 0x29;
	assert(!rodin_nfc_dt_shape_exact(&s));
	s = exact_shape(); s.status = NULL;
	assert(!rodin_nfc_dt_shape_exact(&s));
	s = exact_shape(); s.status = "okay";
	assert(!rodin_nfc_dt_shape_exact(&s));
	s = exact_shape(); s.status = "ok";
	assert(!rodin_nfc_dt_shape_exact(&s));
	s = exact_shape(); s.status = "fail";
	assert(!rodin_nfc_dt_shape_exact(&s));
	s = exact_shape(); s.status = "reserved";
	assert(!rodin_nfc_dt_shape_exact(&s));
	s = exact_shape(); s.status = "disabled ";
	assert(!rodin_nfc_dt_shape_exact(&s));

	/* Allowlist: so as 3 props do binding sao benignas. */
	assert(rodin_nfc_prop_drift_mask("compatible") == 0);
	assert(rodin_nfc_prop_drift_mask("reg") == 0);
	assert(rodin_nfc_prop_drift_mask("status") == 0);
	assert(rodin_nfc_prop_drift_mask("nxp,ven-pin") ==
	       RODIN_NFC_DRIFT_WIRING);
	assert(rodin_nfc_prop_drift_mask("qcom,clk-src") ==
	       RODIN_NFC_DRIFT_WIRING);
	assert(rodin_nfc_prop_drift_mask("label") ==
	       RODIN_NFC_DRIFT_WIRING);
	assert(rodin_nfc_prop_drift_mask("phandle") ==
	       RODIN_NFC_DRIFT_WIRING);
	assert(rodin_nfc_prop_drift_mask("#address-cells") ==
	       RODIN_NFC_DRIFT_WIRING);
	assert(rodin_nfc_prop_drift_mask("supply") ==
	       RODIN_NFC_DRIFT_WIRING);
	assert(rodin_nfc_prop_drift_mask("gpios") ==
	       RODIN_NFC_DRIFT_GPIO);
	assert(rodin_nfc_prop_drift_mask("avdd-supply") ==
	       RODIN_NFC_DRIFT_SUPPLY);
	assert(rodin_nfc_prop_drift_mask(NULL) ==
	       RODIN_NFC_DRIFT_WIRING);
	puts("PASS nfc dt shape");
	return 0;
}
"""

MUTANTS = (
    ("prop_count 3->4", "shape->prop_count == 3U",
     "shape->prop_count == 4U"),
    ("status disabled->okay", 'strcmp(shape->status, "disabled")',
     'strcmp(shape->status, "okay")'),
    ("allowlist fallback removido", "mask = RODIN_NFC_DRIFT_WIRING;",
     "mask = 0U;"),
    ("prova de forma ignorada", "if (!data->dt_shape_exact)",
     "if (0)"),
    ("compatible_count 1->2", "shape->compatible_count == 1U",
     "shape->compatible_count == 2U"),
    ("reg_cells 1->2", "shape->reg_cells == 1U",
     "shape->reg_cells == 2U"),
)


def compile_run(gate_text):
    cc = shutil.which("cc") or shutil.which("gcc")
    assert cc, "cc ausente: host gate nao provado (sem skip)"
    with tempfile.TemporaryDirectory() as td:
        td = pathlib.Path(td)
        (td / "gate.h").write_text(gate_text)
        (td / "main.c").write_text(SRC)
        exe = td / "t"
        r = subprocess.run(
            [cc, "-std=c11", "-Wall", "-Wextra", "-Werror",
             str(td / "main.c"), "-o", str(exe)],
            capture_output=True, text=True)
        if r.returncode != 0:
            return r.returncode, r.stderr
        r = subprocess.run([str(exe)], capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr


class NfcDtShape(unittest.TestCase):
    def test_gate_host_exato_e_mutantes_reprovam(self):
        gate = GATE.read_text()
        rc, out = compile_run(gate)
        self.assertEqual(rc, 0, out)
        self.assertIn("PASS nfc dt shape", out)
        for name, old, new in MUTANTS:
            with self.subTest(mutante=name):
                self.assertEqual(gate.count(old), 1, name)
                rc, out = compile_run(gate.replace(old, new, 1))
                self.assertNotEqual(rc, 0,
                                    f"mutante aceito: {name}\n{out}")

    def test_driver_alimenta_prova_sem_tocar_bus(self):
        drv = DRIVER.read_text()
        for token in ("of_property_count_strings",
                      "of_property_count_u32_elems",
                      ".dt_shape_exact = mt6899_nfc_shape_exact(node,",
                      "rodin_nfc_dt_shape_exact(&shape)"):
            self.assertIn(token, drv)
        probe = drv[drv.index("mt6899_nfc_probe"):]
        self.assertEqual(probe.count("return "), 1)
        self.assertIn("return rodin_nfc_identity_gate(&data);", probe)

    def test_dts_e_binding_na_forma_exata(self):
        dts = re.sub(r"/\*.*?\*/", "", DTS.read_text(), flags=re.S)
        m = re.search(r"nfc_nxp: nxp@28 \{(.*?)\n\t\};", dts, re.S)
        self.assertTrue(m, "no NFCC ausente")
        props = re.findall(r"^\t\t([\w#,-]+)\s*=", m.group(1), re.M)
        self.assertEqual(props, ["compatible", "reg", "status"])
        self.assertIn('compatible = "qcom,nq-nci";', m.group(1))
        self.assertIn("reg = <0x28>;", m.group(1))
        self.assertIn('status = "disabled";', m.group(1))
        binding = BINDING.read_text()
        self.assertIn("unevaluatedProperties: false", binding)
        for req in ("compatible", "status", "reg"):
            self.assertRegex(binding, rf"(?m)^  - {req}$")


if __name__ == "__main__":
    unittest.main()
