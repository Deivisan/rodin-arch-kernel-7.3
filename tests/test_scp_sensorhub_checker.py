#!/usr/bin/env python3
"""Negative tests for scripts/check-rodin-scp-sensorhub.py.

NAO-FLASHABLE, HW=0: mutations run on a throwaway copy of the
files the checker reads; the real tree is never touched.  The
8 bypasses that passed the old check-scp-mt6899.sh (DTS flip,
rodin override flip, nonzero host_to_scp_reg, /*x*/ writel,
mbox/rproc calls, config enable in another fragment, provider
props, Kconfig default y) must all be rejected here.
"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKER = ROOT / "scripts/check-rodin-scp-sensorhub.py"
DTSI = "arch/arm64/boot/dts/mediatek/mt6899-scp-sensorhub.dtsi"
SENSORS = "arch/arm64/boot/dts/mediatek/mt6899-sensors.dtsi"
RODIN = "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts"
C = "drivers/remoteproc/mtk_scp_mt6899.c"
H = "drivers/remoteproc/mtk_scp_mt6899.h"
KCONFIG = "drivers/remoteproc/Kconfig.mt6899-scp"
MAKEFILE = "drivers/remoteproc/Makefile.mt6899-scp"
FRAG = "arch/arm64/configs/rodin-73-scp-sensorhub.config"
FRAG_DRV = "arch/arm64/configs/rodin-73-scp-driver.config"
FRAG_POWER = "arch/arm64/configs/rodin-73-power-fonte-unica.config"
DEFCONFIG = "arch/arm64/configs/rodin_defconfig"
IIO_C = "drivers/iio/sensors/rodin-mt6899-sensors.c"
IIO_KCONFIG = "drivers/iio/sensors/Kconfig.fragment"
IIO_MAKEFILE = "drivers/iio/sensors/Makefile.fragment"
FAILCLOSED_H = "include/rodin/failclosed_probe.h"
FILES = [DTSI, SENSORS, RODIN, C, H, KCONFIG, MAKEFILE,
         IIO_C, IIO_KCONFIG, IIO_MAKEFILE, FAILCLOSED_H]


class ScpSensorhubChecker(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="scp-check-"))
        for rel in FILES:
            dst = self.tmp / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / rel, dst)
        cfg = ROOT / "arch/arm64/configs"
        for p in list(cfg.glob("*.config")) + [cfg / "rodin_defconfig"]:
            dst = self.tmp / "arch/arm64/configs" / p.name
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(p, dst)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def run_checker(self, root=None):
        return subprocess.run(
            [sys.executable, str(CHECKER), str(root or self.tmp)],
            capture_output=True, text=True, timeout=30)

    def mutate(self, rel, old, new, count=1):
        p = self.tmp / rel
        text = p.read_text()
        self.assertIn(old, text, f"{rel}: mutation anchor missing")
        p.write_text(text.replace(old, new, count))

    def append(self, rel, text):
        p = self.tmp / rel
        p.write_text(p.read_text() + text)

    def assert_rejected(self, needle):
        r = self.run_checker()
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn(needle, r.stdout + r.stderr)

    def test_real_tree_passes(self):
        r = self.run_checker(ROOT)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("PASS", r.stdout)

    def test_pristine_copy_passes(self):
        self.assertEqual(self.run_checker().returncode, 0)

    # -- the 8 bypasses of the old shell checker -------------------
    def test_flip_dtsi_rejected(self):
        self.mutate(DTSI, 'status = "disabled"', 'status = "okay"', 2)
        self.assert_rejected("status")

    def test_flip_rodin_override_rejected(self):
        self.append(RODIN, '\n&scp { status = "okay"; };\n'
                           '&sensorhub { status = "okay"; };\n')
        self.assert_rejected("rodin &scp")

    def test_host_reg_nonzero_rejected(self):
        self.mutate(C, ".host_to_scp_reg = 0",
                    ".host_to_scp_reg = 0x1234")
        self.assert_rejected("host_to_scp_reg")

    def test_comment_then_writel_rejected(self):
        self.append(C, "\nstatic void x(void){ /*x*/ writel(1,0); }\n")
        self.assert_rejected("banned call")

    def test_mbox_rproc_rejected(self):
        self.append(C, "\nstatic int y(void){ return "
                       "mbox_send_message(0,0)+rproc_boot(0); }\n")
        self.assert_rejected("banned call")

    def test_config_enable_other_fragment_rejected(self):
        self.append(FRAG, "CONFIG_MTK_SCP=y\nCONFIG_REMOTEPROC=y\n"
                          "CONFIG_MAILBOX=y\n")
        self.assert_rejected("flip")

    def test_provider_props_rejected(self):
        self.mutate(DTSI, "mediatek,mbox-count = <5>;",
                    "mediatek,mbox-count = <5>;\n"
                    "\t\t\tclocks = <&topckgen 1>;\n"
                    "\t\t\tpower-domains = <&scpsys 2>;\n"
                    '\t\t\tfirmware-name = "scp.img";\n'
                    "\t\t\tmemory-region = <&scp_dram>;")
        self.assert_rejected("provider prop")

    def test_kconfig_default_y_rejected(self):
        self.append(KCONFIG, "\n\tdefault y\n")
        self.assert_rejected("default y/m")

    # -- more flip shapes -------------------------------------------
    def test_delete_status_rejected(self):
        self.append(RODIN, "\n&scp { /delete-property/ status; };\n")
        self.assert_rejected("rodin &scp")

    def test_duplicate_status_rejected(self):
        self.mutate(DTSI, 'status = "disabled";',
                    'status = "disabled";\n\t\t\tstatus = "okay";')
        self.assert_rejected("status")

    def test_sensorhub_reg_rejected(self):
        self.mutate(DTSI, 'compatible = "mediatek,mt6899-sensorhub";',
                    'compatible = "mediatek,mt6899-sensorhub";\n'
                    "\t\treg = <0x0 0x1c500000 0x0 0x1000>;")
        self.assert_rejected("sensorhub: unexpected prop reg")

    def test_sensorhub_child_rejected(self):
        self.mutate(DTSI, 'compatible = "mediatek,mt6899-sensorhub";',
                    'compatible = "mediatek,mt6899-sensorhub";\n'
                    '\t\taccel { status = "okay"; };')
        self.assert_rejected("sensorhub")

    def test_reg_drift_rejected(self):
        self.mutate(DTSI, "0x1cb24000", "0x1cb25000")
        self.assert_rejected("scp: reg")

    def test_irq_drift_rejected(self):
        self.mutate(DTSI, "GIC_SPI 841", "GIC_SPI 842")
        self.assert_rejected("interrupts")

    def test_mbox_count_drift_rejected(self):
        self.mutate(DTSI, "mediatek,mbox-count = <5>;",
                    "mediatek,mbox-count = <4>;")
        self.assert_rejected("mbox-count")

    def test_define_drift_rejected(self):
        self.mutate(H, "#define MT6899_SCP_NUM_MBOX\t\t5U",
                    "#define MT6899_SCP_NUM_MBOX\t\t4U")
        self.assert_rejected("MT6899_SCP_NUM_MBOX")

    def test_ipi_offset_nonzero_rejected(self):
        self.mutate(C, ".ipi_buf_offset = 0", ".ipi_buf_offset = 0x40")
        self.assert_rejected("ipi_buf_offset")

    def test_probe_return_zero_rejected(self):
        self.mutate(C, "\t/* Unreachable until host_to_scp_reg/"
                       "ipi_buf_offset land. */\n\treturn -ENODEV;",
                    "\treturn 0;")
        self.assert_rejected("probe")

    def test_banned_in_header_rejected(self):
        self.append(H, "\nstatic inline void z(void){ "
                       "__raw_writel(1,0); }\n")
        self.assert_rejected("banned call")

    def test_firmware_request_rejected(self):
        self.append(C, "\nstatic int w(void){ return "
                       "request_firmware_nowait(0,0,0,0,0,0,0); }\n")
        self.assert_rejected("banned call")

    def test_builtin_config_rejected(self):
        self.mutate(FRAG_DRV, "# CONFIG_MTK_SCP_MT6899 is not set",
                    "CONFIG_MTK_SCP_MT6899=y")
        self.assert_rejected("flip")

    def test_unpinned_off_rejected(self):
        self.mutate(FRAG, "# CONFIG_REMOTEPROC is not set\n", "")
        self.assert_rejected("must pin off")

    def test_makefile_obj_y_rejected(self):
        self.mutate(MAKEFILE, "obj-$(CONFIG_MTK_SCP_MT6899)",
                    "obj-y")
        self.assert_rejected("makefile")

    def test_include_removed_rejected(self):
        self.mutate(RODIN, '#include "mt6899-scp-sensorhub.dtsi"\n',
                    "")
        self.assert_rejected("include count")

    # -- lane1919: IIO/sensor pin sem espelho + checker orfao -----
    # Each mutation below returned rc=0 on base 7f75f7f (proven),
    # except the power-seed mirror, whose absence from the checker
    # made the real tree rc=1 undetected outside CI.
    def test_iio_enable_other_fragment_rejected(self):
        self.append(FRAG_DRV, "CONFIG_IIO=y\n"
                              "CONFIG_IIO_ST_LSM6DSX=y\n"
                              "CONFIG_IIO_ST_MAGN_3AXIS=m\n"
                              "CONFIG_IIO_CROS_EC_SENSORS=y\n")
        self.assert_rejected("CONFIG_IIO=y")

    def test_iio_enable_defconfig_rejected(self):
        self.mutate(DEFCONFIG, "# CONFIG_IIO is not set",
                    "CONFIG_IIO=y")
        self.assert_rejected("CONFIG_IIO=y")

    def test_iio_buffer_unpin_rejected(self):
        self.mutate(FRAG, "# CONFIG_IIO_BUFFER is not set\n", "")
        self.mutate(FRAG, "# CONFIG_IIO_KFIFO_BUF is not set\n", "")
        self.assert_rejected("must pin off")

    def test_scp_m_third_fragment_rejected(self):
        self.append(FRAG, "CONFIG_MTK_SCP_MT6899=m\n")
        self.assert_rejected("flip")

    def test_scp_pin_missing_rejected(self):
        self.mutate(FRAG_DRV, "# CONFIG_MTK_SCP_MT6899 is not set\n", "")
        self.assert_rejected("must pin off")

    def test_rodin_status_mirror_missing_rejected(self):
        self.mutate(RODIN, '&scp {\n\tstatus = "disabled";\n};\n',
                    "")
        self.assert_rejected("status mirrors")

    def test_sensor_pin_drift_rejected(self):
        self.mutate(SENSORS, "scl-gpio-id = <159>",
                    "scl-gpio-id = <3>")
        self.assert_rejected("pin mirror drift")

    def test_sensor_reset_gpio_wiring_rejected(self):
        self.mutate(SENSORS, "sda-gpio-id = <160>;",
                    "sda-gpio-id = <160>;\n"
                    "\t\t\treset-gpios = <&pio 3 0>;")
        self.assert_rejected("reset-gpios wiring")

    # -- caca8/04: esqueleto IIO orfao fora do checker --------
    # Cada mutacao abaixo retornava rc=0 na base (provado).
    def test_rodin_sensors_config_enable_rejected(self):
        self.append(DEFCONFIG, "CONFIG_RODIN_MT6899_SENSORS=y\n"
                               "CONFIG_QMC6308=y\n"
                               "CONFIG_TSL2772=m\n")
        self.assert_rejected("CONFIG_RODIN_MT6899_SENSORS=y")

    def test_rodin_sensors_unpin_rejected(self):
        self.mutate(FRAG, "# CONFIG_RODIN_MT6899_SENSORS is "
                          "not set\n", "")
        self.assert_rejected("must pin off")

    def test_orphan_sensor_node_rejected(self):
        self.append(SENSORS, '\n/ { sensors { compatible = '
                    '"mediatek,mt6899-rodin-sensors"; '
                    'wakeup-source; status = "okay"; }; };\n')
        self.assert_rejected("no AP orfao")

    def test_iio_skeleton_writel_rejected(self):
        self.append(IIO_C, "\nstatic void x(void)"
                           "{ writel(1, 0); }\n")
        self.assert_rejected("banned call")

    def test_sensors_decide_return_zero_rejected(self):
        # 1a ocorrencia de return -ENODEV e a dos sensores.
        self.mutate(FAILCLOSED_H, "return -ENODEV;", "return 0;")
        self.assert_rejected("sensors decide")

    def test_iio_probe_return_zero_rejected(self):
        # Furo reposicao-1126/03: return 0 antes do decide era
        # invisivel p/ o checker (so SCP/decide tinham guarda).
        self.mutate(
            IIO_C,
            "\tint ret = rodin_sensors_probe_decide(enabled, foreign, false, false);",
            "\tif (enabled)\n\t\treturn 0;\n"
            "\tint ret = rodin_sensors_probe_decide(enabled, foreign, false, false);")
        self.assert_rejected("iio: probe returns")

    def test_iio_kconfig_without_iio_dep_rejected(self):
        self.mutate(IIO_KCONFIG, "\tdepends on IIO\n", "")
        self.assert_rejected("depends on IIO")

    def test_provider_in_comment_passes(self):
        # Commented-out wiring is not wiring: must not false-fail.
        self.append(RODIN, "\n/* &scp { status = \"okay\"; "
                           "clocks = <&x>; }; */\n")
        self.assertEqual(self.run_checker().returncode, 0)

    def test_sensor_flip_qmc_tsl_lsm_iface_rejected(self):
        for sym in ("QMC6308", "TSL2772", "IIO_ST_LSM6DSX_I2C",
                    "IIO_ST_LSM6DSX_SPI", "IIO_ST_LSM6DSX_I3C"):
            self.append(FRAG, f"CONFIG_{sym}=y\n")
            self.assert_rejected("flip")
            self.mutate(FRAG, f"CONFIG_{sym}=y\n", "")

    def test_sensor_pin_removed_rejected(self):
        self.mutate(FRAG, "# CONFIG_QMC6308 is not set\n", "")
        self.assert_rejected("must pin off")

    # -- noite-0453/07: sensors.dtsi inventory (rc=0 antes) ------
    def test_sensors_flip_okay_rejected(self):
        self.mutate(SENSORS, 'status = "disabled"',
                    'status = "okay"', 3)
        self.assert_rejected("sensors i2c11: status")

    def test_invented_ap_accel_node_rejected(self):
        self.append(SENSORS, '\n&i2c11 { accel@6a { compatible = '
                             '"st,lsm6dsvq"; reg = <0x6a>; '
                             'status = "okay"; }; };\n')
        self.assert_rejected("compatible inventory")

    def test_rodin_led_irtx_override_okay_rejected(self):
        self.append(RODIN, '\n&aw21024_led { status = "okay"; };\n'
                           '&irtx_pwm { status = "okay"; };\n')
        self.assert_rejected("rodin &aw21024_led")

    # -- noite-0829/08: child/fallback/board-file bypass (rc=0) --
    def test_inline_dup_addr_child_no_compatible_rejected(self):
        self.mutate(SENSORS, "aw21024_led: led@30 {",
                    'accel@30 { reg = <0x30>; status = "okay"; };\n'
                    "\t\t\taw21024_led: led@30 {")
        self.assert_rejected("sensors i2c11: children")

    def test_fallback_compatible_second_string_rejected(self):
        self.mutate(SENSORS, 'compatible = "awinic,aw21024_led";',
                    'compatible = "awinic,aw21024_led", '
                    '"st,lsm6dsvq";')
        self.assert_rejected("compatible inventory")

    def test_rodin_root_accel_node_rejected(self):
        self.append(RODIN, '\n/ { accel@6a { compatible = '
                           '"st,lsm6dsvq"; reg = <0x6a>; '
                           'status = "okay"; }; };\n')
        self.assert_rejected("rodin: AP sensor compatible")

    def test_led_reg_unit_addr_drift_rejected(self):
        self.mutate(SENSORS, "reg = <0x30>;", "reg = <0x31>;")
        self.assert_rejected("aw21024_led: reg")

    def test_child_inside_irtx_rejected(self):
        self.mutate(SENSORS, "pwm-ch = <0>;",
                    'pwm-ch = <0>;\n\t\tals { status = "okay"; };')
        self.assert_rejected("sensors irtx_pwm: children")

    def test_sensors_include_removed_rejected(self):
        self.mutate(RODIN, '#include "mt6899-sensors.dtsi"',
                    "/* removed */")
        self.assert_rejected("sensors include count")

    def test_i2c11_irq_drift_rejected(self):
        self.mutate(SENSORS, "interrupts = <GIC_SPI 575",
                    "interrupts = <GIC_SPI 576")
        self.assert_rejected("sensors i2c11: interrupts")

    # -- vigia-1833 lane7: scp denylist -> allowlist (rc=0 antes) --
    def test_scp_fallback_compatible_rejected(self):
        self.mutate(DTSI, 'compatible = "mediatek,mt6899-scp";',
                    'compatible = "mediatek,mt6899-scp", '
                    '"mediatek,scp";')
        self.assert_rejected("scp: compatible")

    def test_scp_ipi_id_mbox_cells_rejected(self):
        self.mutate(DTSI, "mediatek,mbox-count = <5>;",
                    "mediatek,mbox-count = <5>;\n"
                    "\t\t\tmediatek,ipi-id = <3>;\n"
                    "\t\t\t#mbox-cells = <1>;")
        self.assert_rejected("scp: props")

    def test_scp_interrupts_extended_rejected(self):
        self.mutate(DTSI, "mediatek,mbox-count = <5>;",
                    "mediatek,mbox-count = <5>;\n"
                    "\t\t\tinterrupts-extended = <&gic 0 900 4>;")
        self.assert_rejected("scp: props")

    def test_scp_duplicate_reg_names_rejected(self):
        self.mutate(DTSI, 'reg-names = "sram", "cfg", "clk";',
                    'reg-names = "sram", "cfg", "clk";\n'
                    '\t\t\treg-names = "cfg", "sram", "clk";')
        self.assert_rejected("scp: props")

    def test_sensorhub_fallback_compatible_rejected(self):
        self.mutate(DTSI,
                    'compatible = "mediatek,mt6899-sensorhub";',
                    'compatible = "mediatek,mt6899-sensorhub", '
                    '"mediatek,scp";')
        self.assert_rejected("sensorhub: compatible")

    def test_rodin_sensors_skeleton_enable_rejected(self):
        self.append(FRAG_DRV, "CONFIG_RODIN_MT6899_SENSORS=y\n")
        self.assert_rejected("CONFIG_RODIN_MT6899_SENSORS=y")


    # -- produtividade-1941 lane4: decoy nao conta (rc=0 antes) --
    # -ENODEV/disabled dentro de string, prop parecida ou corpo
    # truncado por "}" literal satisfaziam os needles substring
    # enquanto o caminho real retornava 0 / o no ficava sem
    # status (default okay).  Cada mutante abaixo passava.
    def test_foo_status_decoy_rejected(self):
        self.mutate(DTSI, '\t\t\tstatus = "disabled";',
                    '\t\t\tfoo-status = "disabled";')
        self.assert_rejected("scp: status []")

    def test_vendor_status_decoy_rejected(self):
        self.mutate(DTSI, '\t\t\tstatus = "disabled";',
                    '\t\t\tmediatek,status = "disabled";')
        self.assert_rejected("scp: status []")

    def test_scp_probe_string_decoy_rejected(self):
        self.mutate(C, "\treturn -ENODEV;\n}\n\nstatic const "
                       "struct of_device_id mt6899_scp_of_match",
                    '\t{ int x = 0; (void)"return -ENODEV;"; '
                    "return x; }\n}\n\nstatic const struct "
                    "of_device_id mt6899_scp_of_match")
        self.assert_rejected("c: probe returns")

    def test_scp_probe_brace_string_hides_return0_rejected(self):
        self.mutate(C, "\treturn -ENODEV;\n}\n\nstatic const "
                       "struct of_device_id mt6899_scp_of_match",
                    "\tif (0)\n\t\treturn -ENODEV;\n"
                    '\tdev_info(&pdev->dev, "}");\n\treturn 0;'
                    "\n}\n\nstatic const struct of_device_id "
                    "mt6899_scp_of_match")
        self.assert_rejected("c: probe returns")

    def test_validate_early_return0_rejected(self):
        self.mutate(C, "\tu32 core_nums, twohart, mbox_count;",
                    "\treturn 0;\n\tu32 core_nums, twohart, "
                    "mbox_count;")
        self.assert_rejected("c: validate returns")

    def test_decide_string_decoy_rejected(self):
        # 1a ocorrencia de return -ENODEV e a dos sensores.
        self.mutate(FAILCLOSED_H, "\treturn -ENODEV;",
                    "\t{ int r = enabled ? 0 : -ENODEV; "
                    '(void)"return -ENODEV;"; return r; }')
        self.assert_rejected("sensors decide")

    def test_iio_decide_call_string_decoy_rejected(self):
        self.mutate(IIO_C,
                    "\tint ret = rodin_sensors_probe_decide"
                    "(enabled, foreign, false, false);",
                    '\t(void)"rodin_sensors_probe_decide'
                    '(enabled, foreign, false, false)";\n\tint ret = 0;')
        self.assert_rejected("iio: probe returns")


    def test_sensorhub_layer_config_flip_rejected(self):
        self.append(FRAG, "CONFIG_RODIN_MT6899_SENSORHUB=y\n")
        self.assert_rejected("CONFIG_RODIN_MT6899_SENSORHUB=y")


if __name__ == "__main__":
    unittest.main()
