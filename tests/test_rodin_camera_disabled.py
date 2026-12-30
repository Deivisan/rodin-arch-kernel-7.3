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
USB_FRAG = "arch/arm64/configs/rodin-73-usb.config"


def mini_root(tmp):
    """Copy the files the checker reads into a temp root: the
    whole mt6899 DTS set and every config fragment, since the
    checker scans both sets (media in any fragment is a flip)."""
    root = pathlib.Path(tmp)
    dts = root / "arch/arm64/boot/dts/mediatek"
    cfg = root / "arch/arm64/configs"
    dts.mkdir(parents=True, exist_ok=True)
    cfg.mkdir(parents=True, exist_ok=True)
    for f in (ROOT / dts.relative_to(root)).glob("mt6899*.dts*"):
        shutil.copy(f, dts / f.name)
    for f in (ROOT / cfg.relative_to(root)).glob("*.config"):
        shutil.copy(f, cfg / f.name)
    shutil.copy(ROOT / DEFCONFIG, root / DEFCONFIG)
    # Lote 0358: checker segue includes angle/dtc-native e falha
    # fechado em unresolved; mt6899-pinmux.dtsi inclui
    # <dt-bindings/pinctrl/mt6899-pinfunc.h> (que inclui
    # "mt65xx.h" ao lado), entao a arvore dt-bindings inteira
    # precisa existir no mini_root p/ resolver como na real.
    shutil.copytree(ROOT / "include/dt-bindings",
                    root / "include/dt-bindings")
    skel = ("drivers/media/platform/mediatek/"
            "mt6899-rodin-camera")
    (root / skel).mkdir(parents=True, exist_ok=True)
    for name in ("rodin_camera.c", "rodin_camera_policy.h",
                 "Makefile", "Kconfig"):
        shutil.copy(ROOT / skel / name, root / skel / name)
    # integrador-1723: 2o skeleton camsys lido pelo checker
    # (SKELETON_CAMSYS); sem copia mini_root reprova.
    camsys = "drivers/media/platform/mediatek/rodin"
    (root / camsys).mkdir(parents=True, exist_ok=True)
    shutil.copy(ROOT / camsys / "rodin_camera.c",
                root / camsys / "rodin_camera.c")
    # Lane18: checker exige wiring compile-only (OBJECTS/inject/
    # assert) e checker direto 1x no mini-build.
    for rel in ("scripts/ci/mini-build.sh",
                "scripts/ci/inject_mt6899_overlay.py"):
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / rel, root / rel)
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

    def test_neg_override_endpoint_graph_child(self):
        # Graph/provider hidden in a child of a board override:
        # own-props blanking must not hide remote-endpoint/lanes.
        self.assert_reject(self.mutate(RODIN, lambda s: s +
            '\n&seninf_csi_0 {\n\tstatus = "disabled";\n'
            '\tport@0 {\n\t\tendpoint {\n'
            '\t\t\tremote-endpoint = <&panel_in1>;\n'
            '\t\t\tdata-lanes = <1 2 3 4>;\n'
            '\t\t\tlink-frequencies = /bits/ 64 <1248000000>;\n'
            '\t\t};\n\t};\n};\n'))

    def test_neg_override_child_provider(self):
        self.assert_reject(self.mutate(RODIN, lambda s: s +
            '\n&camisp {\n\tstatus = "disabled";\n'
            '\tfoo {\n\t\tclocks = <&panel_in1>;\n\t};\n};\n'))

    def test_neg_dtsi_unpaired_endpoint(self):
        # Unlabelled port/endpoint child, no remote-endpoint,
        # status or compatible for the exact-set scans to count.
        self.assert_reject(self.mutate(DTSI, lambda s: s.replace(
            'reg = <0 0x11c00000 0 0xf00>;',
            'reg = <0 0x11c00000 0 0xf00>;\n'
            '\t\t\tport@0 {\n\t\t\t\tendpoint {\n'
            '\t\t\t\t\tdata-lanes = <1 2 3 4>;\n'
            '\t\t\t\t\tlink-frequencies = /bits/ 64 '
            '<1248000000>;\n\t\t\t\t};\n\t\t\t};', 1)))

    def test_neg_dtsi_data_lanes_own_prop(self):
        # Binding defines only compatible/reg/status
        # (unevaluatedProperties: false); lanes are graph.
        self.assert_reject(self.mutate(DTSI, lambda s: s.replace(
            'reg = <0 0x11c08000 0 0xf00>;',
            'reg = <0 0x11c08000 0 0xf00>;\n'
            '\t\t\tdata-lanes = <1 2>;', 1)))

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

    # --- negative: lane28 bypasses (all passed the old checker) ---
    def test_neg_seninf_top_status_removed_child_poses(self):
        self.assert_reject(self.mutate(DTSI, lambda s: s.replace(
            '\t\t\tstatus = "disabled";\n\n\t\t\tseninf_csi_0:',
            '\n\t\t\tseninf_csi_0:', 1)))

    def test_neg_duplicate_status_disabled_okay(self):
        self.assert_reject(self.mutate(DTSI, lambda s: s.replace(
            'status = "disabled";\n\t\t};\n\n\t\tcam_raw_a:',
            'status = "disabled";\n\t\t\tstatus = "okay";'
            '\n\t\t};\n\n\t\tcam_raw_a:', 1)))

    def test_neg_delete_property_status(self):
        self.assert_reject(self.mutate(DTSI, lambda s: s.replace(
            'interrupts = <0 353 4>;\n\t\t\tstatus = "disabled";',
            'interrupts = <0 353 4>;\n\t\t\tstatus = "disabled";'
            '\n\t\t\t/delete-property/ status;', 1)))

    def test_neg_extra_seninf_csi_okay(self):
        self.assert_reject(self.mutate(DTSI, lambda s: s.replace(
            "\t};\n};\n",
            '\t\tseninf_csi_6: seninf-csi@11c30000 {\n'
            '\t\t\tcompatible = "mediatek,seninf-csi";\n'
            '\t\t\treg = <0 0x11c30000 0 0xf00>;\n'
            '\t\t\tstatus = "okay";\n\t\t};\n\t};\n};\n', 1)))

    def test_neg_invented_sensor_board(self):
        self.assert_reject(self.mutate(RODIN, lambda s: s +
            '\n&soc {\n\tsensor@10 {\n'
            '\t\tcompatible = "sony,imx882";\n'
            '\t\treg = <0x10>;\n\t\tstatus = "okay";'
            '\n\t};\n};\n'))

    def test_neg_path_override_okay(self):
        self.assert_reject(self.mutate(RODIN, lambda s: s +
            '\n&{/soc/camisp@1a000000} {\n'
            '\tstatus = "okay";\n};\n'))

    def test_neg_nested_override_disabled_okay(self):
        self.assert_reject(self.mutate(RODIN, lambda s: s +
            '\n&camisp {\n\tstatus = "disabled";\n'
            '\tport { reg = <0>; };\n'
            '\tstatus = "okay";\n};\n'))

    def test_neg_camera_include_dropped(self):
        self.assert_reject(self.mutate(RODIN, lambda s: s.replace(
            '#include "mt6899-camera.dtsi"\n', '', 1)))

    def test_neg_media_in_other_fragment(self):
        self.assert_reject(self.mutate(
            USB_FRAG, lambda s: s + "CONFIG_MEDIA_SUPPORT=y\n"))

    def test_neg_mtk_imgsensor_symbol(self):
        self.assert_reject(self.mutate(
            DEFCONFIG, lambda s: s + "CONFIG_MTK_IMGSENSOR=y\n"))

    def test_neg_assigned_clocks_pinctrl_provider(self):
        self.assert_reject(self.mutate(DTSI, lambda s: s.replace(
            'compatible = "mediatek,cam-raw";',
            'compatible = "mediatek,cam-raw";\n'
            '\t\t\tassigned-clocks = <&cam_clk 0>;\n'
            '\t\t\tpinctrl-0 = <&cam_pins>;', 1)))

    def test_neg_second_compatible_value(self):
        self.assert_reject(self.mutate(DTSI, lambda s: s.replace(
            'compatible = "mediatek,mt6899-camisp";',
            'compatible = "mediatek,mt6899-camisp", '
            '"mediatek,camisp-v2";', 1)))

    def test_neg_reg_drift(self):
        self.assert_reject(self.mutate(DTSI, lambda s: s.replace(
            'reg = <0 0x1a000000 0 0x1000>,',
            'reg = <0 0x1a000000 0 0x2000>,', 1)))

    def test_neg_eeprom_hyphen_vcm_upper_board(self):
        self.assert_reject(self.mutate(RODIN, lambda s: s +
            '\n&soc {\n'
            '\tcamera-eeprom@50 { compatible = '
            '"mediatek,camera-eeprom"; status = "okay"; };\n'
            '\tvcm@0c { compatible = "mediatek,VCM"; '
            'status = "okay"; };\n};\n'))
    # --- negative: onda23 bypasses (passed the old checker) ---
    def test_neg_node_redefinition_merge_okay(self):
        # &soc { camisp@... { status = "okay"; }; } merges into
        # the node: no &label/&{/path}/compatible to catch.
        self.assert_reject(self.mutate(RODIN, lambda s: s +
            '\n&soc {\n\tcamisp@1a000000 {\n'
            '\t\tstatus = "okay";\n\t};\n};\n'))

    def test_neg_node_redefinition_disabled_provider(self):
        # Redefinition is a flip at any status, providers or not.
        self.assert_reject(self.mutate(RODIN, lambda s: s +
            '\n&soc {\n\tseninf-csi@11c00000 {\n'
            '\t\tstatus = "disabled";\n'
            '\t\tclocks = <&cam_clk 0>;\n\t};\n};\n'))

    def test_neg_non_mt6899_include_override(self):
        # Include outside the old mt6899*.dts* glob was unscanned.
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        root = mini_root(tmp)
        dts = root / "arch/arm64/boot/dts/mediatek"
        (dts / "rodin-cam-on.dtsi").write_text(
            '&camisp {\n\tstatus = "okay";\n};\n')
        rodin = root / RODIN
        rodin.write_text(rodin.read_text()
                         + '\n#include "rodin-cam-on.dtsi"\n')
        self.assert_reject(root)

    # --- negative: lane09 bypasses (passed the old checker) ---
    def test_neg_skeleton_node_okay_board(self):
        # mediatek,mt6899-rodin-camera escaped SENSOR_COMPAT_RE.
        self.assert_reject(self.mutate(RODIN, lambda s: s +
            '\n&soc {\n\tcamera {\n'
            '\t\tcompatible = "mediatek,mt6899-rodin-camera";\n'
            '\t\tstatus = "okay";\n\t};\n};\n'))

    def test_neg_skeleton_node_no_status_board(self):
        self.assert_reject(self.mutate(RODIN, lambda s: s +
            '\n&soc {\n\tcamera {\n'
            '\t\tcompatible = "mediatek,mt6899-rodin-camera";\n'
            '\t};\n};\n'))

    def test_neg_driver_binds_camisp(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        root = mini_root(tmp)
        p = root / "drivers/media/camisp.c"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text('static const struct of_device_id ids[] = '
                     '{{ .compatible = "mediatek,mt6899-camisp" }};\n')
        self.assert_reject(root)

    def test_neg_second_skeleton_binder(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        root = mini_root(tmp)
        p = root / "drivers/media/rodin2.c"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text('/* .compatible = '
                     '"mediatek,mt6899-rodin-camera" */\n')
        self.assert_reject(root)

    def test_neg_probe_policy_success(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        root = mini_root(tmp)
        p = root / ("drivers/media/platform/mediatek/"
                    "mt6899-rodin-camera/rodin_camera_policy.h")
        p.write_text(p.read_text().replace(
            "return -ENODEV;", "return 0;", 1))
        self.assert_reject(root)

    def test_neg_skeleton_hardware_token(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        root = mini_root(tmp)
        p = root / ("drivers/media/platform/mediatek/"
                    "mt6899-rodin-camera/rodin_camera.c")
        p.write_text(p.read_text()
                     + "\n/* devm_ioremap */\n")
        self.assert_reject(root)

    def test_neg_rodin_camera_obj_flip_defconfig(self):
        self.assert_reject(self.mutate(DEFCONFIG, lambda s: s.replace(
            "# CONFIG_VIDEO_MT6899_RODIN_CAMERA is not set",
            "CONFIG_VIDEO_MT6899_RODIN_CAMERA=y", 1)))

    def test_neg_rodin_camera_obj_pin_removed_fragment(self):
        self.assert_reject(self.mutate(FRAG, lambda s: s.replace(
            "# CONFIG_VIDEO_MT6899_RODIN_CAMERA is not set\n",
            "", 1)))

    # --- negative: imgsys/cam-mux pipeline root (undescribed) ---
    def test_neg_imgsys_okay_no_larb_iommu_provider(self):
        # Invented imgsys okay with no larb/iommu provider at
        # all escaped every scan (no imgsys token anywhere).
        self.assert_reject(self.mutate(RODIN, lambda s: s +
            '\n&soc {\n\timgsys@1a400000 {\n'
            '\t\tcompatible = "mediatek,mt6899-imgsys";\n'
            '\t\treg = <0 0x1a400000 0 0x1000>;\n'
            '\t\tstatus = "okay";\n\t};\n};\n'))

    def test_neg_imgsys_invented_disabled_board(self):
        # Even disabled: no vendor reg census, do not invent.
        self.assert_reject(self.mutate(RODIN, lambda s: s +
            '\n&soc {\n\timgsys@1a400000 {\n'
            '\t\tcompatible = "mediatek,imgsys";\n'
            '\t\tstatus = "disabled";\n\t};\n};\n'))

    def test_neg_cam_mux_okay_board(self):
        self.assert_reject(self.mutate(RODIN, lambda s: s +
            '\n&soc {\n\tcam-mux@1a500000 {\n'
            '\t\tcompatible = "mediatek,cam-mux";\n'
            '\t\tstatus = "okay";\n\t};\n};\n'))

    def test_neg_larb_consumer_on_disabled_camisp(self):
        # mediatek,larb to a disabled SMI LARB, no IOMMU
        # provider ported: provider prop, even while disabled.
        self.assert_reject(self.mutate(RODIN, lambda s: s +
            '\n&camisp {\n\tmediatek,larb = <&smi_larb12 3>;\n'
            '\tstatus = "disabled";\n};\n'))

    def test_neg_driver_binds_imgsys(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        root = mini_root(tmp)
        p = root / "drivers/media/imgsys.c"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text('static const struct of_device_id ids[] = '
                     '{{ .compatible = '
                     '"mediatek,mt6899-imgsys" }};\n')
        self.assert_reject(root)

    def test_neg_imgsys_config_resurrected_fragment(self):
        self.assert_reject(self.mutate(FRAG, lambda s: s +
            "\nCONFIG_COMMON_CLK_MT6899_IMGSYS=y\n"))


    # --- negative: build gate skeleton (noite-1035 lane06) ---
    def test_neg_skeleton_makefile_obj_y_extra(self):
        skel = ("drivers/media/platform/mediatek/"
                "mt6899-rodin-camera/Makefile")
        self.assert_reject(self.mutate(skel, lambda s: s +
            "obj-y += rodin_camera.o\n"))

    def test_neg_skeleton_kconfig_default_y(self):
        skel = ("drivers/media/platform/mediatek/"
                "mt6899-rodin-camera/Kconfig")
        self.assert_reject(self.mutate(skel, lambda s: s.replace(
            "\tdefault n\n", "\tdefault y\n", 1)))

    # --- negative: guard de probe + objeto (lane18) ---
    def test_neg_probe_guard_sensor_removed(self):
        skel = ("drivers/media/platform/mediatek/"
                "mt6899-rodin-camera/rodin_camera.c")
        self.assert_reject(self.mutate(skel, lambda s: s.replace(
            "of_graph_get_remote_endpoint",
            "of_graph_get_remote_ep", 1)))

    def test_neg_camera_object_out_of_objects(self):
        self.assert_reject(self.mutate(
            "scripts/ci/mini-build.sh", lambda s: s.replace(
                "mt6899-rodin-camera/rodin_camera.o\n",
                "", 1)))

    def test_neg_skeleton_kconfig_depends_drop(self):
        skel = ("drivers/media/platform/mediatek/"
                "mt6899-rodin-camera/Kconfig")
        self.assert_reject(self.mutate(skel, lambda s: s.replace(
            "\tdepends on VIDEO_DEV\n", "", 1)))

    # --- negative: exact DT shape (lane4; all passed before) ---
    # Bindings are unevaluatedProperties: false, but offline
    # nothing ran dt-schema: reg-names order, cam-id, cells,
    # ranges, extra/duplicate props and shape-merging board
    # overrides escaped while every node stayed disabled.
    def test_neg_exact_shape_drift(self):
        cases = [
            ("reg-names-swap", DTSI, lambda s: s.replace(
                '"base", "adlwr", "adlrd"',
                '"base", "adlrd", "adlwr"', 1)),
            ("irq-names-swap", DTSI, lambda s: s.replace(
                '"adlrd_rdone", "adlrd"',
                '"adlrd", "adlrd_rdone"', 1)),
            ("cam-id-1", DTSI, lambda s: s.replace(
                "mediatek,cam-id = <0>;",
                "mediatek,cam-id = <1>;", 1)),
            ("addr-cells-1", DTSI, lambda s: s.replace(
                "#address-cells = <2>;",
                "#address-cells = <1>;", 1)),
            ("ranges-drop", DTSI, lambda s: s.replace(
                "\t\t\tranges;\n", "", 1)),
            ("interrupt-parent", DTSI, lambda s: s.replace(
                'compatible = "mediatek,cam-raw";',
                'compatible = "mediatek,cam-raw";\n'
                "\t\t\tinterrupt-parent = <&gic>;", 1)),
            ("extra-prop", DTSI, lambda s: s.replace(
                'compatible = "mediatek,seninf-csi";',
                'compatible = "mediatek,seninf-csi";\n'
                "\t\t\t\tdma-coherent;", 1)),
            ("dup-reg-names", DTSI, lambda s: s.replace(
                'status = "disabled";\n\t\t};\n\n\t\tcam_raw_a:',
                'reg-names = "a", "b", "c", "d";\n'
                '\t\t\tstatus = "disabled";\n\t\t};\n'
                "\n\t\tcam_raw_a:", 1)),
            ("soc-interrupt-parent", DTSI, lambda s: s.replace(
                "\tsoc {\n",
                "\tsoc {\n\t\tinterrupt-parent = <&gic>;\n", 1)),
            ("root-prop", DTSI, lambda s: s.replace(
                "/ {\n\tsoc {",
                "/ {\n\tfoo = <1>;\n\tsoc {", 1)),
            ("override-reg-names", RODIN, lambda s: s +
                '\n&camisp {\n\tstatus = "disabled";\n'
                '\treg-names = "x", "y", "z", "w";\n};\n'),
            ("override-cam-id-irqparent", RODIN, lambda s: s +
                '\n&cam_raw_a {\n\tstatus = "disabled";\n'
                "\tinterrupt-parent = <&gic>;\n"
                "\tmediatek,cam-id = <7>;\n};\n"),
        ]
        for name, rel, fn in cases:
            with self.subTest(mutant=name):
                self.assert_reject(self.mutate(rel, fn))

    def test_pos_bare_disabled_override_and_prop_reorder(self):
        # Consumers antigos: a bare disabled override and a
        # property reorder (order is not semantic) still pass.
        root = self.mutate(RODIN, lambda s: s +
                           '\n&camisp {\n\tstatus = "disabled";\n};\n')
        self.assertEqual(self.run_checker(root).returncode, 0)
        root = self.mutate(DTSI, lambda s: s.replace(
            '\t\t\tinterrupt-names = "adlrd_rdone", "adlrd", '
            '"qoftop";\n\t\t\tstatus = "disabled";',
            '\t\t\tstatus = "disabled";\n'
            '\t\t\tinterrupt-names = "adlrd_rdone", "adlrd", '
            '"qoftop";', 1))
        self.assertEqual(self.run_checker(root).returncode, 0)


if __name__ == "__main__":
    unittest.main()
