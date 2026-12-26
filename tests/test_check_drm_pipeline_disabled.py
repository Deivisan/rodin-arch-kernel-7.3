#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Tests lane orch3-08: DRM pipeline checker, fail-closed, sem push.

Positivo: DTS consolidada real passa; nos vendor 0119/0120 disabled
verbatim passam.  Negativo: toda mutacao em copia temporaria da
arvore DTS (ou do data JSON) tem de ser rejeitada rc!=0 com FAIL.
Run: python3 -m unittest discover -s tests -v
"""
import copy
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
LANE = HERE.parent
CHECKER = LANE / "scripts" / "check_drm_pipeline_disabled.py"
DATA = LANE / "data" / "drm-pipeline-mt6899.json"
BASE_REPO = LANE
MEDIATEK = BASE_REPO / "arch" / "arm64" / "boot" / "dts" / "mediatek"
PINFUNC = (BASE_REPO / "include" / "dt-bindings" / "pinctrl"
           / "mt6899-pinfunc.h")

VENDOR_0120 = """
/ {
	soc {
		disp_ovl0_2l: disp-ovl0-2l@14402000 {
			compatible = "mediatek,mt6899-disp-ovl";
			reg = <0x0 0x14402000 0x0 0x1000>;
			interrupts = <0 679 4>;
			status = "disabled";
		};
		disp1_mutex0: disp1-mutex0@14201000 {
			compatible = "mediatek,mt6899-disp-mutex";
			reg = <0x0 0x14201000 0x0 0x1000>;
			status = "disabled";
		};
	};
};
"""


def run(dts=None, data=None):
    cmd = [sys.executable, str(CHECKER)]
    if data:
        cmd += ["--data", str(data)]
    if dts:
        cmd.append(str(dts))
    return subprocess.run(cmd, capture_output=True, text=True, timeout=60)


class DrmPipelineTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="orch3-08-drm-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        dst = self.tmp / "arch" / "arm64" / "boot" / "dts" / "mediatek"
        dst.mkdir(parents=True)
        for f in MEDIATEK.iterdir():
            if f.suffix in (".dts", ".dtsi"):
                shutil.copy2(f, dst / f.name)
        hdr = self.tmp / "include" / "dt-bindings" / "pinctrl"
        hdr.mkdir(parents=True)
        shutil.copy2(PINFUNC, hdr / PINFUNC.name)
        self.rodin = dst / "mt6899-rodin.dts"

    def append(self, text):
        self.rodin.write_text(self.rodin.read_text() + text)

    def assert_rejected(self, why, **kw):
        r = run(self.rodin, **kw)
        self.assertNotEqual(r.returncode, 0, f"{why}: passou\n{r.stdout}")
        self.assertIn("FAIL", r.stdout, f"{why}: sem FAIL\n{r.stdout}")

    def mutated_data(self, fn):
        data = json.loads(DATA.read_text())
        fn(data)
        p = self.tmp / "data.json"
        p.write_text(json.dumps(data))
        return p

    # ---- positivo -------------------------------------------------
    def test_real_consolidated_passes(self):
        r = run()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("NAO-FLASHABLE", r.stdout)

    def test_vendor_0120_disabled_passes(self):
        self.append(VENDOR_0120)
        r = run(self.rodin)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    # ---- negativo DTS ---------------------------------------------
    def test_ovl_okay_rejected(self):
        self.append(VENDOR_0120.replace('"disabled"', '"okay"', 1))
        self.assert_rejected("ovl flip okay")

    def test_ovl_no_status_rejected(self):
        self.append(VENDOR_0120.replace('\t\t\tstatus = "disabled";\n', "", 1))
        self.assert_rejected("ovl sem status (default enabled)")

    def test_ovl_override_okay_rejected(self):
        self.append(VENDOR_0120 + '\n&disp_ovl0_2l { status = "okay"; };\n')
        self.assert_rejected("ovl override okay")

    def test_rdma_node_rejected_even_disabled(self):
        self.append('\n/ { soc { disp_rdma0: disp-rdma0@14403000 {'
                    ' compatible = "mediatek,mt6899-disp-rdma";'
                    ' reg = <0 0x14403000 0 0x1000>;'
                    ' status = "disabled"; }; }; };\n')
        self.assert_rejected("rdma inventado")

    def test_color_node_rejected_even_disabled(self):
        self.append('\n/ { soc { disp_color0: disp-color0@14003000 {'
                    ' compatible = "mediatek,mt6899-disp-color";'
                    ' status = "disabled"; }; }; };\n')
        self.assert_rejected("color inventado")

    def test_mml_node_rejected_even_disabled(self):
        self.append('\n/ { soc { mml0: mml@14004000 {'
                    ' compatible = "mediatek,mt6899-mml";'
                    ' status = "disabled"; }; }; };\n')
        self.assert_rejected("mml inventado (so power domains 19/20)")

    def test_ovl_wrong_compatible_rejected(self):
        self.append(VENDOR_0120.replace("mt6899-disp-ovl", "mt6899-disp-ovlx"))
        self.assert_rejected("ovl compatible divergente do 0120")

    def test_dl0_token_rejected(self):
        self.append('\n/ { soc { ovl_dl0: ovl@1 { status = "disabled";'
                    ' dl0 = <1>; }; }; };\n')
        self.assert_rejected("DL0")

    def test_empty_dts_rejected(self):
        self.rodin.write_text("")
        self.assert_rejected("DTS vazio")

    # ---- negativo data --------------------------------------------
    def test_data_flip_allowed_rejected(self):
        p = self.mutated_data(lambda d: d.update(flip_allowed=True))
        self.assert_rejected("flip_allowed true", data=p)

    def test_data_bool_as_int_rejected(self):
        p = self.mutated_data(
            lambda d: d["blocks"]["ovl"].update(irq_spi=True))
        self.assert_rejected("bool como int", data=p)

    def test_data_negative_irq_rejected(self):
        p = self.mutated_data(
            lambda d: d["blocks"]["ovl"].update(irq_spi=-1))
        self.assert_rejected("irq negativo", data=p)

    def test_data_rdma_invented_reg_rejected(self):
        p = self.mutated_data(
            lambda d: d["blocks"]["rdma"].update(reg="0x14403000"))
        self.assert_rejected("rdma reg inventado", data=p)

    def test_data_mml_invented_node_rejected(self):
        p = self.mutated_data(
            lambda d: d["blocks"]["mml"].update(node="mml@14004000"))
        self.assert_rejected("mml node inventado", data=p)

    def test_data_ovl_drift_rejected(self):
        p = self.mutated_data(
            lambda d: d["blocks"]["ovl"].update(reg="0x14403000"))
        self.assert_rejected("ovl reg drift vs 0120", data=p)

    def test_data_missing_block_rejected(self):
        p = self.mutated_data(lambda d: d["blocks"].pop("color"))
        self.assert_rejected("bloco color sumiu", data=p)

    def test_data_source_stripped_rejected(self):
        p = self.mutated_data(
            lambda d: d["blocks"]["ovl"].update(source=""))
        self.assert_rejected("fato sem fonte", data=p)

    def test_data_not_json_rejected(self):
        p = self.tmp / "bad.json"
        p.write_text("false")
        self.assert_rejected("data nao-objeto", data=p)


if __name__ == "__main__":
    unittest.main()
