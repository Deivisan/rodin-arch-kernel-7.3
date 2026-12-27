#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Lane 1885: foreign ISP/V4L2 must not escape fail-closed.

Distinct from 1762 (seninf/camisp nodes), 1863 (vcodec/videobuf2
infra) and 1871 (foreign sensors): foreign ISP platform symbols
(VIDEO_IPU3_*/INTEL_IPU6/RKISP1/QCOM_CAMSS/SUN6I_CSI/STM32_DCMIPP/
ATMEL_ISC/IMX_MEDIA/RCAR_VIN/TEGRA_VI/TI_CAL/XILINX_CSI2RXSS) had
no explicit-off pin in defconfig, seed-off or the camera fragment,
and IPU_BRIDGE / INTEL_SKL_INT3472 / V4L2_CCI[_I2C] did not even
match the checker's FAMILY_RE.  VIDEO_DEV/VIDEO_V4L2 were pinned
only in the fragment (no defconfig/seed mirror).  Foreign ISP
compatibles (intel,ipu6-isys, rockchip,rkisp1, qcom,*-camss, ...)
also escaped the board scan, with status "okay" or no status at
all (enabled by default), and the checker was never called by
scripts/ci/mini-build.sh.  Substring traps stay legitimate:
USB_ISP1760=y (USB host) and SCSI_* (contains "csi") and the
disp-pipeline compatible (contains "isp") must not false-positive.
NAO-FLASHABLE, HW=0: no ISP/sensor may be described or enabled.
"""
import importlib.util
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts/check-rodin-camera-disabled.py"

PINS = [
    "VIDEO_DEV", "VIDEO_V4L2",
    "VIDEO_IPU3_IMGU", "VIDEO_IPU3_CIO2", "VIDEO_INTEL_IPU6",
    "VIDEO_RKISP1", "VIDEO_QCOM_CAMSS", "VIDEO_SUN6I_CSI",
    "VIDEO_STM32_DCMIPP", "VIDEO_ATMEL_ISC", "VIDEO_IMX_MEDIA",
    "VIDEO_RCAR_VIN", "VIDEO_TEGRA_VI", "VIDEO_TI_CAL",
    "VIDEO_XILINX_CSI2RXSS", "IPU_BRIDGE", "INTEL_SKL_INT3472",
    "V4L2_CCI", "V4L2_CCI_I2C",
]
FOREIGN_COMPAT = [
    "intel,ipu6-isys", "rockchip,rkisp1", "qcom,sm8250-camss",
    "allwinner,sun6i-a31-csi", "renesas,rcar-gen3-vin",
    "nvidia,tegra210-vi", "st,stm32mp25-dcmipp",
    "atmel,sama5d2-isc", "ti,dra7-cal", "xlnx,csi2rxss",
    "mediatek,mt6899-cam-isp",
]
ALLOWED_COMPAT = [
    "mediatek,mt6899-sensorhub", "mediatek,mt6899-disp-pipeline",
    "mediatek,mt6899-mipi-tx", "xiaomi,rodin",
]


def load_checker():
    spec = importlib.util.spec_from_file_location("camchk", CHECKER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class ForeignIspTest(unittest.TestCase):
    def test_foreign_isp_compatibles_match(self):
        mod = load_checker()
        for compat in FOREIGN_COMPAT:
            line = f'compatible = "{compat}";'
            self.assertRegex(line, mod.SENSOR_COMPAT_RE, compat)
        for compat in ALLOWED_COMPAT:
            line = f'compatible = "{compat}";'
            self.assertNotRegex(line, mod.SENSOR_COMPAT_RE, compat)

    def test_family_and_hard_off_cover_pins_no_substring_fp(self):
        mod = load_checker()
        for sym in PINS:
            self.assertIn(sym, mod.HARD_OFF, sym)
            self.assertIn(sym, mod.EXPLICIT_OFF, sym)
            self.assertRegex(sym, mod.FAMILY_RE, sym)
        # Legitimate substring neighbours must stay enabled-able.
        for sym in ("USB_ISP1760", "SCSI_UFSHCD", "DRM_MEDIATEK"):
            self.assertNotIn(sym, mod.HARD_OFF, sym)
            self.assertNotRegex(sym, mod.FAMILY_RE, sym)

    def test_pins_mirrored_exactly_once(self):
        for rel in ("arch/arm64/configs/rodin_defconfig",
                    "arch/arm64/configs/seed-off.config",
                    "arch/arm64/configs/rodin-73-camera.config"):
            text = (ROOT / rel).read_text()
            for sym in PINS:
                self.assertEqual(
                    text.count(f"# CONFIG_{sym} is not set"), 1,
                    f"{rel}: {sym}")

    def test_checker_wired_in_mini_build(self):
        mini = (ROOT / "scripts/ci/mini-build.sh").read_text()
        self.assertEqual(mini.count(
            'python3 "$ROOT/scripts/check-rodin-camera-'
            'disabled.py" "$ROOT"'), 1)

    def test_mutation_isp_node_and_config_fail(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            for rel in ("arch/arm64/boot/dts/mediatek",
                        "arch/arm64/configs",
                        # backlog-2309 lane09: census de drivers exige
                        # o skeleton na fixture (ausente = fail-closed)
                        "drivers/media/platform/mediatek/"
                        "mt6899-rodin-camera"):
                shutil.copytree(ROOT / rel, root / rel)
            # integrador-1723: 2o skeleton camsys na fixture
            camsys = "drivers/media/platform/mediatek/rodin"
            (root / camsys).mkdir(parents=True)
            shutil.copy(ROOT / camsys / "rodin_camera.c",
                        root / camsys / "rodin_camera.c")
            (root / "scripts/ci").mkdir(parents=True)
            for rel in ("scripts/ci/mini-build.sh",
                        "scripts/ci/inject_mt6899_overlay.py"):
                shutil.copy(ROOT / rel, root / rel)

            def run():
                return subprocess.run(
                    [sys.executable, str(CHECKER), str(root)],
                    capture_output=True, text=True)

            clean = run()
            self.assertEqual(clean.returncode, 0, clean.stderr)
            board = (root / "arch/arm64/boot/dts/mediatek"
                     / "mt6899-i2c-spi.dtsi")
            orig = board.read_text()
            # No status: enabled by default, still a foreign ISP.
            board.write_text(
                orig + 'isp@0 { compatible = "rockchip,rkisp1";'
                ' reg = <0 0 0 0x1000>; };\n')
            bad = run()
            self.assertEqual(bad.returncode, 2, bad.stderr)
            board.write_text(orig)
            frag = (root / "arch/arm64/configs"
                    / "rodin-73-camera.config")
            for sym in ("VIDEO_RKISP1", "IPU_BRIDGE", "V4L2_CCI"):
                frag.write_text(
                    frag.read_text().replace(
                        f"# CONFIG_{sym} is not set",
                        f"CONFIG_{sym}=y"))
                bad = run()
                self.assertEqual(bad.returncode, 2, sym)
                frag.write_text(
                    frag.read_text().replace(
                        f"CONFIG_{sym}=y",
                        f"# CONFIG_{sym} is not set"))


if __name__ == "__main__":
    unittest.main()
