#!/usr/bin/env python3
"""Lane6 display+nfc hardening (host, HW=0, NAO-FLASHABLE).

Display: measured-without-described was mere -EPERM
incompleteness; it is a mutated state and must be -EINVAL.
Probe must refuse a smuggled second reg block / second IRQ
instead of ignoring everything past index 0.

NFC: the finite property-name lists in the .c were a hole --
an unlisted "avdd-supply" or singular "ven-gpio" described
real wiring while the gate still reported the exact disabled
identity.  The generic suffix/prefix classifier in the gate
header plus the probe sweep over every property (and child
nodes) close it.  Lane2: only compatible/reg/status are
drift-free; every other name (near-miss included) drifts.
"""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DSI_H = ROOT / "drivers/gpu/drm/mediatek/mtk_dsi_mt6899.h"
DSI_C = ROOT / "drivers/gpu/drm/mediatek/mtk_dsi_mt6899.c"
NFC_H = ROOT / "drivers/nfc/nfc-mt6899-rodin-gate.h"
NFC_C = ROOT / "drivers/nfc/nfc-mt6899-rodin.c"

SRC = r"""
#include <assert.h>
#include <errno.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
typedef uint32_t u32;
#include "mtk_dsi_mt6899.h"
#define RODIN_NFC_COMPAT "qcom,nq-nci"
#include "nfc-mt6899-rodin-gate.h"

int main(void)
{
	struct rodin_disp_pipeline_state s = {
		.stages_described = RODIN_DISP_STAGE_DSI |
				    RODIN_DISP_STAGE_PANEL,
		.panel_width = RODIN_DISP_PANEL_WIDTH,
		.panel_height = RODIN_DISP_PANEL_HEIGHT,
	};

	/* Real state today: incomplete, not mutated. */
	assert(rodin_disp_pipeline_gate(&s) == -EPERM);
	/* Measured but never described: mutated, -EINVAL. */
	s.stages_measured = RODIN_DISP_STAGE_OVL;
	assert(rodin_disp_pipeline_gate(&s) == -EINVAL);
	s.stages_measured = RODIN_DISP_STAGE_DSI;
	assert(rodin_disp_pipeline_gate(&s) == -EPERM);
	/* Measured superset even with everything else complete. */
	s.stages_described = RODIN_DISP_STAGE_ALL & ~RODIN_DISP_STAGE_OVL;
	s.stages_measured = RODIN_DISP_STAGE_ALL;
	s.stages_enabled = s.stages_described;
	s.hw_authorized = true;
	assert(rodin_disp_pipeline_gate(&s) == -EINVAL);

	/* NFC classifier: unlisted wiring names must drift. */
	assert(rodin_nfc_prop_drift_mask("avdd-supply") ==
	       RODIN_NFC_DRIFT_SUPPLY);
	assert(rodin_nfc_prop_drift_mask("vddio-supply") ==
	       RODIN_NFC_DRIFT_SUPPLY);
	assert(rodin_nfc_prop_drift_mask("ven-gpio") ==
	       RODIN_NFC_DRIFT_GPIO);
	assert(rodin_nfc_prop_drift_mask("dwld-gpios") ==
	       RODIN_NFC_DRIFT_GPIO);
	assert(rodin_nfc_prop_drift_mask("pinctrl-1") ==
	       RODIN_NFC_DRIFT_PINCTRL);
	assert(rodin_nfc_prop_drift_mask("assigned-clock-parents") ==
	       RODIN_NFC_DRIFT_CLOCK);
	assert(rodin_nfc_prop_drift_mask("interrupt-names") ==
	       RODIN_NFC_DRIFT_IRQ);
	assert(rodin_nfc_prop_drift_mask("ese-reset-gpios") ==
	       (RODIN_NFC_DRIFT_ESE | RODIN_NFC_DRIFT_GPIO));
	assert(rodin_nfc_prop_drift_mask("secure-element") ==
	       RODIN_NFC_DRIFT_ESE);
	assert(rodin_nfc_prop_drift_mask("spi-max-frequency") ==
	       RODIN_NFC_DRIFT_WIRING);
	assert(rodin_nfc_prop_drift_mask("firmware-name") ==
	       RODIN_NFC_DRIFT_FIRMWARE);
	/* Benign identity props: no drift. */
	assert(rodin_nfc_prop_drift_mask("compatible") == 0);
	assert(rodin_nfc_prop_drift_mask("reg") == 0);
	assert(rodin_nfc_prop_drift_mask("status") == 0);
	/* Lane2 exact shape: no near-miss is benign any more.
	 * Only compatible/reg/status are drift-free (the binding
	 * defines nothing else); a bare "supply"/"gpios" or any
	 * vendor/unknown name is described state, hence drift.
	 */
	assert(rodin_nfc_prop_drift_mask("supply") ==
	       RODIN_NFC_DRIFT_WIRING);
	assert(rodin_nfc_prop_drift_mask("gpios") ==
	       RODIN_NFC_DRIFT_GPIO);
	assert(rodin_nfc_prop_drift_mask("nxp,ven-pin") ==
	       RODIN_NFC_DRIFT_WIRING);
	assert(rodin_nfc_prop_drift_mask("label") ==
	       RODIN_NFC_DRIFT_WIRING);
	assert(rodin_nfc_prop_drift_mask("phandle") ==
	       RODIN_NFC_DRIFT_WIRING);
	/* NULL/empty is drift, never benign. */
	assert(rodin_nfc_prop_drift_mask(NULL) ==
	       RODIN_NFC_DRIFT_WIRING);
	assert(rodin_nfc_prop_drift_mask("") ==
	       RODIN_NFC_DRIFT_WIRING);
	return 0;
}
"""


class Lane6DisplayNfc(unittest.TestCase):
    def test_host_logic(self):
        self.assertIsNotNone(shutil.which("cc"),
                             "cc ausente no host (sem skip)")
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            (td / "linux").mkdir()
            (td / "linux/types.h").write_text(
                "#pragma once\n#include <stdbool.h>\n"
                "#include <stdint.h>\ntypedef uint32_t u32;\n")
            (td / "linux/errno.h").write_text(
                "#pragma once\n#define EPERM 1\n#define EINVAL 22\n"
                "#define ENODEV 19\n")
            shutil.copy(DSI_H, td)
            shutil.copy(NFC_H, td)
            (td / "main.c").write_text(SRC)
            r = subprocess.run(
                ["cc", "-std=c11", "-Wall", "-Wextra", "-Werror",
                 "-I", str(td), str(td / "main.c"), "-o", str(td / "t")],
                capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            subprocess.run([str(td / "t")], check=True)

    def test_probe_wiring(self):
        dsi = DSI_C.read_text()
        self.assertIn("platform_get_resource(pdev, IORESOURCE_MEM, 1)",
                      dsi)
        self.assertIn("platform_irq_count(pdev) != 1", dsi)
        nfc = NFC_C.read_text()
        self.assertIn("for_each_property_of_node(node, prop)", nfc)
        self.assertIn("rodin_nfc_prop_drift_mask(prop->name)", nfc)
        self.assertIn("of_get_child_count(node)", nfc)
        # Probe keeps exactly one return: the gate refusal.
        probe = nfc[nfc.index("mt6899_nfc_probe"):]
        self.assertEqual(probe.count("return "), 1)
        self.assertIn("return rodin_nfc_identity_gate(&data);", probe)


if __name__ == "__main__":
    unittest.main()
