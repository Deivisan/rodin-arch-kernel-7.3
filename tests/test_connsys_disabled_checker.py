#!/usr/bin/env python3
"""Negative tests for scripts/check-rodin-connsys-disabled.py.

NAO-FLASHABLE, HW=0: every mutation below is applied to a throwaway
copy of the files the checker reads; the real tree is never touched.
A flip of any connsys/wifi/bt/connfem node (dtsi, rodin.dts override
or FEM child) or of a combo/wifi/bt config symbol must be rejected
while providers/firmware are absent, and the data invariants (25 reg
windows, EMI sums, distinct IRQs, FEM ids) must hold regardless.
"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKER = ROOT / "scripts/check-rodin-connsys-disabled.py"
FILES = [
    "arch/arm64/boot/dts/mediatek/mt6899-connsys.dtsi",
    "arch/arm64/boot/dts/mediatek/mt6899.dtsi",
    "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts",
    "arch/arm64/boot/dts/mediatek/mt6899-scpsys.dtsi",
    "drivers/misc/mediatek/connectivity/mtk-connsys-mt6899.c",
    "arch/arm64/configs/rodin_defconfig",
    "arch/arm64/configs/seed-off.config",
    "arch/arm64/configs/rodin-73-connsys.config",
    "arch/arm64/configs/rodin-73-connsys-driver.config",
    "arch/arm64/configs/rodin-73-power-failclosed.config",
    "drivers/misc/mediatek/connectivity/mtk-connsys-mt6899.h",
    "drivers/misc/mediatek/connectivity/Kconfig.mt6899-connsys",
    "drivers/misc/mediatek/connectivity/Makefile.mt6899-connsys",
]
(DTSI, SOC_DTSI, RODIN, SCPSYS, C_SRC, DEFCONFIG, SEED_OFF, FRAG, FRAG_DRV,
 FRAG_PWR, H_SRC, KCONFIG_FRAG, MAKEFILE_FRAG) = FILES


class ConnsysDisabledChecker(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="connsys-check-"))
        for rel in FILES:
            dst = self.tmp / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / rel, dst)
        # lote0387: o checker segue o grafo de #include do rodin.dts
        # e falha fechado em include nao resolvido; a fixture precisa
        # da arvore DTS inteira (fragmentos + dt-bindings), nao so
        # dos 4 arquivos nomeados.
        for src_dir, rel_dir in (
                (ROOT / "arch/arm64/boot/dts/mediatek",
                 "arch/arm64/boot/dts/mediatek"),
                (ROOT / "include/dt-bindings", "include/dt-bindings")):
            if src_dir.is_dir():
                shutil.copytree(src_dir, self.tmp / rel_dir,
                                dirs_exist_ok=True)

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

    def assert_rejected(self, needle):
        r = self.run_checker()
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn(needle, r.stdout)

    def test_real_tree_passes(self):
        r = self.run_checker(ROOT)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("PASS", r.stdout)

    def test_pristine_copy_passes(self):
        r = self.run_checker()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    # -- flips without providers/firmware ------------------------------
    def test_flip_consys_in_dtsi_rejected(self):
        self.mutate(DTSI, 'ppb-emi-offset = <0x0089fff0>;\n'
                    '\t#address-cells = <2>;\n\t#size-cells = <2>;\n'
                    '\tstatus = "disabled";',
                    'ppb-emi-offset = <0x0089fff0>;\n'
                    '\t#address-cells = <2>;\n\t#size-cells = <2>;\n'
                    '\tstatus = "okay";')
        self.assert_rejected("flip without providers/firmware")

    def test_flip_wifi_override_in_rodin_rejected(self):
        self.mutate(RODIN, '&wifi {\n\tstatus = "disabled";',
                    '&wifi {\n\tstatus = "okay";')
        self.assert_rejected("&wifi")

    def test_drop_bt_override_pin_rejected(self):
        self.mutate(RODIN, '&bt {\n\tstatus = "disabled";\n};\n', '')
        self.assert_rejected("&bt override missing")

    def test_flip_fem_child_rejected(self):
        self.mutate(DTSI, 'pid = <4>;\n\t\t\tstatus = "disabled";',
                    'pid = <4>;\n\t\t\tstatus = "okay";')
        self.assert_rejected("connfem child wlan7207h")

    def test_fem_child_without_status_rejected(self):
        self.mutate(DTSI, 'pid = <1>;\n\t\t\tstatus = "disabled";',
                    'pid = <1>;')
        self.assert_rejected("explicitly disabled")

    def test_enable_combo_config_rejected(self):
        self.mutate(FRAG, "# CONFIG_MTK_COMBO is not set",
                    "CONFIG_MTK_COMBO=y")
        self.assert_rejected("CONFIG_MTK_COMBO enabled")

    def test_enable_chip_config_rejected(self):
        self.mutate(FRAG, "# CONFIG_MTK_COMBO_CHIP_CONSYS_6899 is not set",
                    "CONFIG_MTK_COMBO_CHIP_CONSYS_6899=y")
        self.assert_rejected("CONFIG_MTK_COMBO_CHIP_CONSYS_6899 enabled")

    def test_enable_bt_in_defconfig_rejected(self):
        self.mutate(DEFCONFIG, "# CONFIG_BT is not set", "CONFIG_BT=m")
        self.assert_rejected("CONFIG_BT enabled")

    def test_enable_cfg80211_rejected(self):
        self.mutate(DEFCONFIG, "# CONFIG_CFG80211 is not set",
                    "CONFIG_CFG80211=y")
        self.assert_rejected("CONFIG_CFG80211 enabled")

    def test_enable_skeleton_driver_rejected(self):
        self.mutate(FRAG_DRV, "# CONFIG_MTK_CONNSYS_MT6899 is not set",
                    "CONFIG_MTK_CONNSYS_MT6899=y")
        self.assert_rejected("CONFIG_MTK_CONNSYS_MT6899 enabled")

    def test_unpin_wlan_vendor_rejected(self):
        self.mutate(DEFCONFIG,
                    "# CONFIG_WLAN_VENDOR_MEDIATEK is not set\n", "")
        self.assert_rejected("CONFIG_WLAN_VENDOR_MEDIATEK not pinned off")

    def test_flip_with_only_power_domains_still_rejected(self):
        self.mutate(DTSI, 'ppb-emi-offset = <0x0089fff0>;\n'
                    '\t#address-cells = <2>;\n\t#size-cells = <2>;\n'
                    '\tstatus = "disabled";',
                    'ppb-emi-offset = <0x0089fff0>;\n'
                    '\t#address-cells = <2>;\n\t#size-cells = <2>;\n'
                    '\tstatus = "okay";')
        self.mutate(DTSI, "\temi-addr = <0>;",
                    "\tpower-domains = <&scpsys 1>;\n\temi-addr = <0>;")
        r = self.run_checker()
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("firmware-name", r.stdout)
        self.assertIn("clocks on consys", r.stdout)
        self.assertNotIn("power-domains (scpsys CONN) on consys;",
                         r.stdout.split("missing:")[1])

    def test_flip_with_all_providers_passes_gate(self):
        # Synthetic complete provider set: the gate is about missing
        # providers/firmware, not a permanent ban.  Still NAO-FLASHABLE
        # in reality -- HW=0, nothing here was measured on hardware.
        self.mutate(DTSI, 'ppb-emi-offset = <0x0089fff0>;\n'
                    '\t#address-cells = <2>;\n\t#size-cells = <2>;\n'
                    '\tstatus = "disabled";',
                    'ppb-emi-offset = <0x0089fff0>;\n'
                    '\t#address-cells = <2>;\n\t#size-cells = <2>;\n'
                    '\tstatus = "okay";')
        self.mutate(DTSI, "\temi-addr = <0>;",
                    "\tpower-domains = <&scpsys 1>;\n"
                    "\tclocks = <&topckgen 1>;\n"
                    "\tresets = <&infracfg 1>;\n"
                    '\tfirmware-name = "mt6899/connsys.bin";\n'
                    "\tmemory-region = <&consys_emi>;\n"
                    "\temi-addr = <0>;")
        self.mutate(DTSI, "connfem: connfem {\n\t\tcompatible",
                    "connfem: connfem {\n\t\tpinctrl-0 = <&antsel>;\n"
                    "\t\tcompatible")
        self.mutate(SCPSYS,
                    '\tstatus = "disabled";\n\n\tpower-domain@0 {',
                    '\tstatus = "okay";\n\n\tpower-domain@0 {')
        self.mutate(C_SRC,
                    "refusing to bind\\n\",\n\t\tdata->combo_name, "
                    "data->num_regs, data->emi.emi_size / 1024);\n"
                    "\treturn -EOPNOTSUPP;",
                    "refusing to bind\\n\",\n\t\tdata->combo_name, "
                    "data->num_regs, data->emi.emi_size / 1024);\n"
                    "\treturn 0;")
        r = self.run_checker()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    # lote0373: a forma provider auditada nao abre a allowlist --
    # prop fora do conjunto (dmas no consys, *-supply no connfem)
    # segue rejeitada mesmo com status disabled.
    def test_consys_dmas_rejected(self):
        self.mutate(DTSI, "\temi-addr = <0>;",
                    "\tdmas = <&apdma 1>;\n\temi-addr = <0>;")
        self.assert_rejected("exact allowlist")

    def test_connfem_supply_rejected(self):
        self.mutate(DTSI, "connfem: connfem {\n\t\tcompatible",
                    "connfem: connfem {\n\t\tvdd-supply = <&reg1>;\n"
                    "\t\tcompatible")
        self.assert_rejected("connfem: top-level properties")

    # -- data invariants -------------------------------------------------
    def test_drop_reg_window_rejected(self):
        self.mutate(DTSI, "\t      <0 0x1803e000 0 0x34>;\t"
                    "/* 24. ccif bgf2ap swirq */",
                    "\t      <0 0x1803c000 0 0x34>;")
        self.assert_rejected("reg windows")

    def test_overlap_reg_window_rejected(self):
        self.mutate(DTSI, "<0 0x18012000 0 0x98>", "<0 0x18011000 0 0x98>")
        self.assert_rejected("overlap")

    def test_emi_sum_break_rejected(self):
        self.mutate(DTSI, "rw-emi-size = <0x480000>;",
                    "rw-emi-size = <0x470000>;")
        self.assert_rejected("EMI")

    def test_emi_ro_part_break_rejected(self):
        self.mutate(DTSI, "ro-gps-emi-size = <0x0a0000>;",
                    "ro-gps-emi-size = <0x0b0000>;")
        self.assert_rejected("ro parts")

    def test_duplicate_irq_rejected(self):
        self.mutate(DTSI, "GIC_SPI 441", "GIC_SPI 437")
        self.assert_rejected("IRQ")

    def test_fem_id_drift_rejected(self):
        self.mutate(DTSI, "vid = <5>;", "vid = <6>;")
        self.assert_rejected("FEM")

    def test_probe_refusal_removed_rejected(self):
        self.mutate(C_SRC,
                    "refusing to bind\\n\",\n\t\tdata->combo_name, "
                    "data->num_regs, data->emi.emi_size / 1024);\n"
                    "\treturn -EOPNOTSUPP;",
                    "refusing to bind\\n\",\n\t\tdata->combo_name, "
                    "data->num_regs, data->emi.emi_size / 1024);\n"
                    "\treturn 0;")
        self.assert_rejected("-EOPNOTSUPP")

    # noite-1109-c3 lane09: recusa presente mas inalcancavel
    def test_probe_early_return_0_rejected(self):
        self.mutate(C_SRC,
                    "data->emi.emi_size / 1024);\n"
                    "\treturn -EOPNOTSUPP;",
                    "data->emi.emi_size / 1024);\n"
                    "\treturn 0;\n\treturn -EOPNOTSUPP;")
        self.assert_rejected("probe returns")

    def test_probe_ret_0_rejected(self):
        self.mutate(C_SRC,
                    "data->emi.emi_size / 1024);\n"
                    "\treturn -EOPNOTSUPP;",
                    "data->emi.emi_size / 1024);\n"
                    "\tret = 0;\n\treturn ret;\n"
                    "\treturn -EOPNOTSUPP;")
        self.assert_rejected("probe returns")

    def test_banned_call_rejected(self):
        self.mutate(C_SRC, "return -EOPNOTSUPP;",
                    "request_firmware(NULL, NULL, NULL);\n"
                    "\treturn -EOPNOTSUPP;")
        self.assert_rejected("request_firmware")

    def test_missing_file_rejected(self):
        (self.tmp / DTSI).unlink()
        self.assert_rejected("missing file")

    # -- lane19: bypasses of the first gate, now rejected ---------------
    def test_second_rodin_override_okay_rejected(self):
        # DTS merging: the last &wifi block wins, pin or no pin.
        self.mutate(RODIN, '&wifi {\n\tstatus = "disabled";\n};',
                    '&wifi {\n\tstatus = "disabled";\n};\n'
                    '&wifi {\n\tstatus = "okay";\n};')
        self.assert_rejected("&wifi override")

    def test_rodin_delete_property_status_rejected(self):
        self.mutate(RODIN, '&bt {\n\tstatus = "disabled";\n};',
                    '&bt {\n\tstatus = "disabled";\n};\n'
                    '&bt {\n\t/delete-property/ status;\n};')
        self.assert_rejected("&bt override")

    def test_duplicate_status_in_dtsi_rejected(self):
        self.mutate(DTSI, '\tstatus = "disabled";\n\n\twifi:',
                    '\tstatus = "disabled";\n\tstatus = "okay";'
                    '\n\n\twifi:')
        self.assert_rejected("exactly one")

    def test_extra_fem_child_pid_first_rejected(self):
        self.mutate(DTSI, "\t\tvc536411: vc536411 {",
                    "\t\tevil: evil {\n\t\t\tpid = <9>;\n"
                    "\t\t\tvid = <9>;\n"
                    '\t\t\tstatus = "okay";\n\t\t};\n'
                    "\t\tvc536411: vc536411 {")
        self.assert_rejected("FEM")

    # lane2-2246: exact wifi shape; wiring on wifi itself and
    # flavor-bin after status passed the denylist before.
    def test_wifi_clocks_power_resets_rejected(self):
        self.mutate(DTSI, '\t\temi-max-addr = <0xc0000000>;\n'
                    '\t\tstatus = "disabled";',
                    '\t\temi-max-addr = <0xc0000000>;\n'
                    '\t\tclocks = <&topckgen 1>;\n'
                    '\t\tpower-domains = <&scpsys 1>;\n'
                    '\t\tresets = <&topckgen 2>;\n'
                    '\t\tstatus = "disabled";')
        self.assert_rejected("wifi forma exata")

    def test_wifi_flavor_bin_after_status_rejected(self):
        self.mutate(DTSI, '\t\temi-max-addr = <0xc0000000>;\n'
                    '\t\tstatus = "disabled";',
                    '\t\temi-max-addr = <0xc0000000>;\n'
                    '\t\tstatus = "disabled";\n'
                    '\t\tmediatek,flavor-bin = "dx3";')
        self.assert_rejected("wifi forma exata")

    def test_nonzero_wifi_emi_addr_rejected(self):
        self.mutate(DTSI, "\t\temi-addr = <0>;\n"
                    "\t\temi-size = <0x1400000>;",
                    "\t\temi-addr = <0x80000000>;\n"
                    "\t\temi-size = <0x1400000>;")
        self.assert_rejected("nonzero wifi emi-addr")

    def test_nonzero_consys_emi_addr_alone_rejected(self):
        self.mutate(DTSI, "\temi-addr = <0>;\n"
                    "\temi-size = <0x0c00000>;",
                    "\temi-addr = <0x80000000>;\n"
                    "\temi-size = <0x0c00000>;")
        self.assert_rejected("nonzero consys emi-addr")

    def test_c_emi_drift_rejected(self):
        self.mutate(C_SRC, ".rw_size = 0x480000,",
                    ".rw_size = 0x470000,")
        self.assert_rejected("drifts from C table")

    def test_bt_enabled_in_other_fragment_rejected(self):
        self.mutate(FRAG_PWR, "# CONFIG_BT is not set", "CONFIG_BT=y")
        self.assert_rejected("CONFIG_BT enabled")

    def test_bt_mtk_enabled_in_seed_off_rejected(self):
        # seed-off e espelho do defconfig: sem ele na fixture o
        # checker morria em "missing file" e mascarava o flip real.
        self.mutate(SEED_OFF, "# CONFIG_BT_MTK is not set",
                    "CONFIG_BT_MTK=y")
        self.assert_rejected("CONFIG_BT_MTK enabled")

    def test_banned_call_variants_rejected(self):
        self.mutate(C_SRC, "return -EOPNOTSUPP;",
                    "clk_prepare_enable(NULL);\n"
                    "\twritel_relaxed(0, NULL);\n"
                    "\treturn -EOPNOTSUPP;")
        self.assert_rejected("clk_prepare_enable")

    def test_of_platform_populate_rejected(self):
        self.mutate(C_SRC, "return -EOPNOTSUPP;",
                    "of_platform_populate(NULL, NULL, NULL, NULL);\n"
                    "\treturn -EOPNOTSUPP;")
        self.assert_rejected("of_platform_populate")

    def test_providers_in_comment_do_not_count(self):
        self.mutate(DTSI, '\tstatus = "disabled";\n\n\twifi:',
                    '\tstatus = "okay";\n'
                    "\t/* power-domains = <&x>; clocks = <&x>; "
                    "resets = <&x>; firmware-name = \"x\"; "
                    "memory-region = <&x>; */\n\n\twifi:")
        self.mutate(DTSI, "connfem: connfem {\n\t\tcompatible",
                    "connfem: connfem {\n"
                    "\t\t/* pinctrl-0 = <&antsel>; */\n"
                    "\t\tcompatible")
        self.mutate(SCPSYS,
                    '\tstatus = "disabled";\n\n\tpower-domain@0 {',
                    '\tstatus = "okay";\n\n\tpower-domain@0 {')
        self.mutate(C_SRC,
                    "refusing to bind\\n\",\n\t\tdata->combo_name, "
                    "data->num_regs, data->emi.emi_size / 1024);\n"
                    "\treturn -EOPNOTSUPP;",
                    "refusing to bind\\n\",\n\t\tdata->combo_name, "
                    "data->num_regs, data->emi.emi_size / 1024);\n"
                    "\treturn 0;")
        r = self.run_checker()
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("power-domains (scpsys CONN) on consys",
                      r.stdout.split("missing:")[1])

    def test_provider_wiring_alone_is_flip(self):
        # Clocks wired while nodes stay "disabled" still needs the
        # full provider set; piecemeal wiring is not silent data.
        self.mutate(DTSI, "\temi-addr = <0>;",
                    "\tclocks = <&topckgen 1>;\n\temi-addr = <0>;")
        self.assert_rejected("provider wiring: clocks on consys")

    def test_kconfig_default_y_rejected(self):
        self.mutate(KCONFIG_FRAG, "\tdepends on OF\n",
                    "\tdepends on OF\n\tdefault y\n")
        self.assert_rejected("default y/m")

    def test_makefile_unconditional_obj_rejected(self):
        self.mutate(MAKEFILE_FRAG,
                    "obj-$(CONFIG_MTK_CONNSYS_MT6899) "
                    "+= mtk-connsys-mt6899.o",
                    "obj-y += mtk-connsys-mt6899.o")
        self.assert_rejected("builds outside")

    # -- produtividade-1941/lane3: no inventado/provider/build parcial --
    def append(self, rel, text):
        p = self.tmp / rel
        p.write_text(p.read_text() + text)

    def test_invented_gps_node_in_rodin_rejected(self):
        # GPS vive no combo: no gps@ okay em rodin.dts era invisivel
        # p/ os dois checkers (PASS rc=0 demonstrado).
        self.append(RODIN, '\n&soc {\n\tgps: gps@18810000 {\n'
                    '\t\tcompatible = "mediatek,mt6899-gps";\n'
                    '\t\tstatus = "okay";\n\t};\n};\n')
        self.assert_rejected("invented gps/gnss node")

    def test_invented_gnss_sibling_in_dtsi_rejected(self):
        self.append(DTSI, '\ngnss: gnss@18810000 {\n'
                    '\tcompatible = "mediatek,mt6899-gnss";\n'
                    '\tstatus = "okay";\n};\n')
        self.assert_rejected("invented gps/gnss node")

    def test_invented_gps_node_in_soc_dtsi_rejected(self):
        self.mutate(SOC_DTSI, '#include "mt6899-connsys.dtsi"',
                    '#include "mt6899-connsys.dtsi"\n'
                    '\tgps: gps@18810000 { status = "okay"; };')
        self.assert_rejected("invented gps/gnss node")

    def test_delete_node_of_pinned_label_rejected(self):
        self.append(RODIN, "\n/delete-node/ &wifi;\n")
        self.assert_rejected("/delete-node/")

    def test_scpsys_provider_armed_alone_rejected(self):
        # Provider ligado sozinho = armamento parcial: flip sem o
        # conjunto completo de providers/firmware.
        self.mutate(SCPSYS,
                    '\tstatus = "disabled";\n\n\tpower-domain@0 {',
                    '\tstatus = "okay";\n\n\tpower-domain@0 {')
        self.assert_rejected("provider armed alone")

    def test_gnss_foreign_in_other_fragment_rejected(self):
        # Fora dos 3 espelhos do checker gps: familia GNSS_* em
        # qualquer config e flip.
        self.append(FRAG_PWR, "\nCONFIG_GNSS_UBX_SERIAL=m\n")
        self.assert_rejected("CONFIG_GNSS_UBX_SERIAL enabled")

    def test_rodin_gps_skeletons_enabled_rejected(self):
        # Cada simbolo isolado tambem reprova (mutantes na prova da
        # lane); aqui os tres juntos no fragmento connsys.
        self.append(FRAG, "\nCONFIG_RODIN_GPS_GATE=y\n"
                    "CONFIG_RODIN_GNSS=y\n"
                    "CONFIG_RODIN_CONNSYS_NMEA=y\n")
        self.assert_rejected("CONFIG_RODIN_GPS_GATE enabled")

    def test_duplicate_emi_property_rejected(self):
        # Checker lia a 1a, DTS merging fica com a ultima.
        self.mutate(DTSI, "ro-gps-emi-size = <0x0a0000>;",
                    "ro-gps-emi-size = <0x0a0000>;\n"
                    "\tro-gps-emi-size = <0>;")
        self.assert_rejected("duplicate property decoy")

    def test_swapped_compatible_rejected(self):
        self.mutate(DTSI, 'compatible = "mediatek,wifi";',
                    'compatible = "mediatek,mt7921";')
        self.assert_rejected("compatible")

    # -- vigia-2003 lane7: flip-scan recursivo + anti-contrabando --
    def write_config(self, rel, text):
        p = self.tmp / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)

    def test_flip_in_suffixless_config_rejected(self):
        # extra sem sufixo nunca era lido pelo scan antigo.
        self.write_config("arch/arm64/configs/extra-sem-sufixo",
                          "CONFIG_GNSS_UBX_SERIAL=m\nCONFIG_WLAN=y\n")
        self.assert_rejected("CONFIG_GNSS_UBX_SERIAL enabled")

    def test_flip_in_bak_config_rejected(self):
        self.write_config("arch/arm64/configs/x.config.bak",
                          "CONFIG_BT_MTKUART=y\n")
        self.assert_rejected("CONFIG_BT_MTKUART enabled")

    def test_flip_in_subdir_config_rejected(self):
        self.write_config("arch/arm64/configs/sub/y.config",
                          "CONFIG_CFG80211=y\n")
        self.assert_rejected("CONFIG_CFG80211 enabled")

    def test_smuggled_flip_forms_rejected(self):
        # Cada forma isolada passava rc=0 no regex ancorado antigo.
        forms = [
            (" CONFIG_GNSS=m\n", "CONFIG_GNSS enabled"),
            ("\tCONFIG_BT=m\n", "CONFIG_BT enabled"),
            ("export CONFIG_WLAN_VENDOR_MEDIATEK=y\n",
             "CONFIG_WLAN_VENDOR_MEDIATEK enabled"),
            ('CONFIG_BT="y"\n', "CONFIG_BT enabled"),
            ("CONFIG_BT='m'\n", "CONFIG_BT enabled"),
            ("CONFIG_MAC80211=y;\n", "CONFIG_MAC80211 enabled"),
            ("CONFIG_MTK_COMBO=y#x\n", "CONFIG_MTK_COMBO enabled"),
            ("CONFIG_RODIN_GPS_GATE=Y\n",
             "CONFIG_RODIN_GPS_GATE enabled"),
            ("CONFIG_WLAN=M\n", "CONFIG_WLAN enabled"),
        ]
        for line, needle in forms:
            with self.subTest(line=line.strip()):
                self.tearDown()
                self.setUp()
                self.append(FRAG_PWR, "\n" + line)
                self.assert_rejected(needle)

    def test_unreadable_config_rejected(self):
        # Binario/ilegivel em configs/ = FAIL, nunca skip silencioso.
        p = self.tmp / "arch/arm64/configs/extra-bin"
        p.write_bytes(b"\xff\xfeCONFIG_BT=y\n")
        self.assert_rejected("config ilegivel")

    def test_broken_symlink_config_rejected(self):
        p = self.tmp / "arch/arm64/configs/link-quebrado.config"
        p.symlink_to(self.tmp / "nao-existe")
        self.assert_rejected("config ilegivel")

    def test_flip_scan_no_false_positives(self):
        # Comentario e simbolos parecidos nao sao flip.
        self.append(FRAG_PWR,
                    "\n# CONFIG_BT=y\n# CONFIG_WLAN=y\n"
                    "CONFIG_BTRFS_FS=y\nCONFIG_BLK_WBT=y\n"
                    "CONFIG_GNSSX=y\nCONFIG_WLANX=y\n")
        r = self.run_checker()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    # -- bt exact shape (drivers-offline-2246 lane3) ---------------------
    # Base 2abcc0a: all five mutants below passed PASS rc=0 (bt was a
    # denylist; reg-names unpinned; &bt override child invisible).
    def test_bt_extra_props_rejected(self):
        text = (self.tmp / DTSI).read_text()
        anchor = '\tstatus = "disabled";\n};\n'
        i = text.rfind(anchor)
        self.assertGreaterEqual(i, 0)
        (self.tmp / DTSI).write_text(
            text[:i] + '\tresets = <&scpsys 1>;\n'
            '\tvdd-supply = <&mt6368_vbuck1>;\n'
            '\tmediatek,bt-flavor = "dx3";\n' + text[i:])
        self.assert_rejected("bt: top-level properties")

    def test_bt_reg_names_drift_rejected(self):
        self.mutate(DTSI, '"conn_host_csr_top", "bgfsys_hw_info"',
                    '"conn_host_csr_top", "bgfsys_hw_info_x"')
        self.assert_rejected("bt reg-names")

    def test_bt_duplicate_reg_names_rejected(self):
        self.mutate(DTSI, "\tinterrupts = <GIC_SPI 431",
                    '\treg-names = "bgfsys";\n'
                    "\tinterrupts = <GIC_SPI 431")
        self.assert_rejected("bt: top-level properties")

    def test_bt_override_child_okay_rejected(self):
        self.mutate(RODIN, '&bt {\n\tstatus = "disabled";\n};',
                    '&bt {\n\tstatus = "disabled";\n'
                    '\thci@0 {\n'
                    '\t\tcompatible = "mediatek,bt-hci";\n'
                    '\t\tstatus = "okay";\n\t};\n};')
        self.assert_rejected("&bt override properties")

    def test_bt_override_extra_prop_rejected(self):
        self.mutate(RODIN, '&bt {\n\tstatus = "disabled";\n};',
                    '&bt {\n\tstatus = "disabled";\n'
                    '\tmediatek,bt-flavor = "dx3";\n};')
        self.assert_rejected("&bt override properties")

    # -- probe hardening pinned in source --------------------------------
    def test_probe_validates_full_emi_and_extra_reg(self):
        c = (ROOT / C_SRC).read_text()
        for prop in ("emi-size", "ro-bt-emi-size", "ro-gps-emi-size",
                     "ro-wifi-emi-size", "ro-emi-size", "rw-emi-size",
                     "emi-alignment", "emi-max-addr", "ppb-emi-offset",
                     "emi-addr"):
            self.assertIn(f'"{prop}"', c, prop)
        self.assertIn("IORESOURCE_MEM, data->num_regs", c)


if __name__ == "__main__":
    unittest.main()
