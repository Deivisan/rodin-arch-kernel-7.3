import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
CHECK = ROOT / "scripts/check-rodin-camera-disabled.py"
sys.path.insert(0, str(ROOT / "scripts"))
import importlib.util
spec = importlib.util.spec_from_file_location("camchk", CHECK)
camchk = importlib.util.module_from_spec(spec)
spec.loader.exec_module(camchk)

DTSI = "arch/arm64/boot/dts/mediatek/mt6899-camera.dtsi"
RODIN = "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts"
DEFCONFIG = "arch/arm64/configs/rodin_defconfig"
FRAG = "arch/arm64/configs/rodin-73-camera.config"
KEEP = [DTSI, RODIN, DEFCONFIG, FRAG]


def mini_root(tmp):
    """Copy only the files the checker reads into a temp root."""
    root = pathlib.Path(tmp)
    for rel in KEEP:
        dst = root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / rel, dst)
    return root


class CameraDisabled(unittest.TestCase):
    def run_checker(self, root):
        return subprocess.run([sys.executable, "-B", str(CHECK),
                               str(root)], capture_output=True,
                              text=True)

    def mutate(self, rel, fn):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        root = mini_root(tmp)
        p = root / rel
        p.write_text(fn(p.read_text()))
        return root

    def assert_reject(self, root):
        r = self.run_checker(root)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("FAIL:", r.stderr)

    def test_tree_passes(self):
        r = self.run_checker(ROOT)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("PASS:", r.stdout)

    def test_mini_root_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(
                self.run_checker(mini_root(tmp)).returncode, 0)

    def test_nine_nodes_disabled(self):
        text = camchk.strip_comments((ROOT / DTSI).read_text())
        self.assertEqual(len(camchk.EXPECTED_NODES), 9)
        self.assertEqual(text.count('status = "disabled"'), 9)
        self.assertNotIn('status = "okay"', text)

    # --- negative: flips, with and without providers ---
    def test_neg_flip_camisp_okay(self):
        self.assert_reject(self.mutate(DTSI, lambda s: s.replace(
            'interrupt-names = "adlrd_rdone", "adlrd", "qoftop";\n'
            '\t\t\tstatus = "disabled";',
            'interrupt-names = "adlrd_rdone", "adlrd", "qoftop";\n'
            '\t\t\tstatus = "okay";', 1)))

    def test_neg_flip_seninf_with_clocks_power_iommu(self):
        # Even a "complete-looking" flip fails: no driver to bind.
        self.assert_reject(self.mutate(DTSI, lambda s: s.replace(
            '\t\t\tstatus = "disabled";\n\n\t\t\tseninf_csi_0:',
            '\t\t\tclocks = <&cam_clk 0>;\n'
            '\t\t\tpower-domains = <&scpsys 10>;\n'
            '\t\t\tiommus = <&disp_iommu 0>;\n'
            '\t\t\tstatus = "okay";\n\n\t\t\tseninf_csi_0:', 1)))

    def test_neg_status_removed_implicit_okay(self):
        self.assert_reject(self.mutate(DTSI, lambda s: s.replace(
            '\t\t\tmediatek,cam-id = <0>;\n'
            '\t\t\tinterrupts = <0 353 4>;\n'
            '\t\t\tstatus = "disabled";',
            '\t\t\tmediatek,cam-id = <0>;\n'
            '\t\t\tinterrupts = <0 353 4>;', 1)))

    def test_neg_provider_prop_while_disabled(self):
        self.assert_reject(self.mutate(DTSI, lambda s: s.replace(
            'compatible = "mediatek,cam-raw";',
            'compatible = "mediatek,cam-raw";\n'
            '\t\t\tpower-domains = <&scpsys 10>;', 1)))

    def test_neg_node_deleted(self):
        self.assert_reject(self.mutate(DTSI, lambda s: s.replace(
            "cam_raw_a: cam-raw-a@1a800000", "cam_raw_b: cam-raw-b@1a800000", 1)))

    def test_neg_board_override_okay(self):
        self.assert_reject(self.mutate(
            RODIN, lambda s: s + '\n&camisp {\n\tstatus = "okay";\n};\n'))

    def test_neg_board_override_no_status(self):
        self.assert_reject(self.mutate(
            RODIN, lambda s: s + '\n&seninf_top {\n};\n'))

    # --- negative: invented sensor / pipeline ---
    def test_neg_imgsensor_node_invented(self):
        self.assert_reject(self.mutate(DTSI, lambda s: s.replace(
            "\t};\n};\n",
            '\t\tsensor@10 {\n'
            '\t\t\tcompatible = "mediatek,imgsensor";\n'
            '\t\t\tstatus = "disabled";\n\t\t};\n\t};\n};\n', 1)))

    def test_neg_remote_endpoint_pipeline(self):
        self.assert_reject(self.mutate(DTSI, lambda s: s.replace(
            'compatible = "mediatek,seninf-csi";',
            'compatible = "mediatek,seninf-csi";\n'
            '\t\t\t\tremote-endpoint = <&sensor_out>;', 1)))

    # --- negative: config ---
    def test_neg_media_support_m(self):
        self.assert_reject(self.mutate(DEFCONFIG, lambda s: s.replace(
            "# CONFIG_MEDIA_SUPPORT is not set",
            "CONFIG_MEDIA_SUPPORT=m", 1)))

    def test_neg_camsys_y(self):
        self.assert_reject(self.mutate(DEFCONFIG, lambda s: s.replace(
            "# CONFIG_VIDEO_MTK_CAMSYS is not set",
            "CONFIG_VIDEO_MTK_CAMSYS=y", 1)))

    def test_neg_generic_sensor_back(self):
        self.assert_reject(self.mutate(
            DEFCONFIG, lambda s: s + "CONFIG_VIDEO_IMX219=m\n"))

    def test_neg_future_sensor_family(self):
        self.assert_reject(self.mutate(
            DEFCONFIG, lambda s: s + "CONFIG_VIDEO_IMX882=m\n"))

    def test_neg_explicit_off_dropped(self):
        self.assert_reject(self.mutate(DEFCONFIG, lambda s: s.replace(
            "# CONFIG_MTK_SENINF is not set\n", "", 1)))

    def test_neg_fragment_resurrects(self):
        self.assert_reject(self.mutate(FRAG, lambda s: s.replace(
            "# CONFIG_MTK_SENINF is not set", "CONFIG_MTK_SENINF=y", 1)))

    def test_neg_config_bool_string(self):
        self.assert_reject(self.mutate(
            DEFCONFIG, lambda s: s + 'CONFIG_MEDIA_SUPPORT="false"\n'))

    def test_neg_missing_file_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assert_reject(pathlib.Path(tmp))


if __name__ == "__main__":
    unittest.main()
