#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Tests for check_fingerprint_disabled.py (fail-closed, no enroll).

Positive: the real consolidated DTS passes; prohibition comments
mentioning enroll/okay/TEE do not trip the checker.
Negative: every mutation is applied to a throwaway copy of the DTS
tree in a temp dir and must be rejected (rc != 0 with FAIL).
RODIN_73_SRC overrides the source tree (staging runs); by default
the repo layout (tests/ sibling of arch/, scripts/, include/) is used.
Run: python3 -m unittest -v test_check_fingerprint_disabled
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
CHECKER = HERE.parent / "scripts" / "check_fingerprint_disabled.py"
SRC = Path(os.environ.get("RODIN_73_SRC", HERE.parent))
MEDIATEK = SRC / "arch" / "arm64" / "boot" / "dts" / "mediatek"
PINFUNC = SRC / "include" / "dt-bindings" / "pinctrl" / "mt6899-pinfunc.h"


def run_checker(dts=None):
    cmd = [sys.executable, str(CHECKER)] + ([str(dts)] if dts else [])
    return subprocess.run(cmd, capture_output=True, text=True, timeout=60)


class CheckerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="orch73-06-fprint-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.dst = self.tmp / "arch" / "arm64" / "boot" / "dts" / "mediatek"
        self.dst.mkdir(parents=True)
        for f in MEDIATEK.iterdir():
            if f.suffix in (".dts", ".dtsi"):
                shutil.copy2(f, self.dst / f.name)
        hdr = self.tmp / "include" / "dt-bindings" / "pinctrl"
        hdr.mkdir(parents=True)
        shutil.copy2(PINFUNC, hdr / PINFUNC.name)
        # Rule 6: checker proves only the fail-closed skeleton
        # driver exists and no fingerprint config is enabled, so
        # the throwaway tree needs the real skeleton + real configs.
        skel = self.tmp / "drivers" / "input"
        skel.mkdir(parents=True)
        for name in ("rodin-fingerprint.c",
                     "rodin-fingerprint-gate.h",
                     "Kconfig.rodin-fingerprint",
                     "Makefile.rodin-fingerprint"):
            shutil.copy2(SRC / "drivers" / "input" / name,
                         skel / name)
        self.skeleton = skel / "rodin-fingerprint.c"
        cfg = self.tmp / "arch" / "arm64" / "configs"
        cfg.mkdir(parents=True)
        for f in (SRC / "arch" / "arm64" / "configs").iterdir():
            if f.is_file():
                shutil.copy2(f, cfg / f.name)
        self.rodin = self.dst / "mt6899-rodin.dts"
        self.fprint = self.dst / "mt6899-fingerprint.dtsi"

    def append_rodin(self, text):
        self.rodin.write_text(self.rodin.read_text() + text)

    def mutate(self, path, old, new, count=1):
        text = path.read_text()
        self.assertIn(old, text, f"mutation anchor missing in {path.name}")
        path.write_text(text.replace(old, new, count))

    def assert_rejected(self, why):
        r = run_checker(self.rodin)
        self.assertNotEqual(r.returncode, 0,
                            f"{why}: checker passed\n{r.stdout}{r.stderr}")
        self.assertIn("FAIL", r.stdout, f"{why}: no FAIL line\n{r.stdout}")

    # ---- positive -------------------------------------------------
    def test_real_consolidated_dts_passes(self):
        r = run_checker(self.rodin)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("PASS", r.stdout)
        for label in ("xiaomi_fingerprint", "goodix_fp", "spi2"):
            self.assertIn(f"{label} (", r.stdout)

    def test_prohibition_comments_do_not_trip(self):
        self.append_rodin("\n/* never enroll, never okay, no mitee/TEE, "
                          "no DL0 for fingerprint */\n")
        r = run_checker(self.rodin)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    # ---- flip to okay / ok, each node, both layers ----------------
    def test_flip_board_override_okay_rejected(self):
        for label in ("xiaomi_fingerprint", "goodix_fp", "spi2"):
            with self.subTest(label=label):
                self.setUp()
                self.append_rodin(f'\n&{label} {{\n\tstatus = "okay";\n}};\n')
                self.assert_rejected(f"&{label} okay")

    def test_flip_ok_alias_rejected(self):
        # DT alias "ok" enables the node but a naive okay-counter
        # (build-rodin-dtb.sh before this lane) would not count it.
        self.append_rodin('\n&goodix_fp {\n\tstatus = "ok";\n};\n')
        self.assert_rejected('status = "ok" alias')

    def test_flip_definition_okay_rejected(self):
        self.mutate(self.fprint,
                    'compatible = "xiaomi,xiaomi-fp";',
                    'compatible = "xiaomi,xiaomi-fp";\n\t\t\tstatus = "okay";')
        self.assert_rejected("definition-layer okay")

    def test_missing_board_override_rejected(self):
        self.mutate(self.rodin,
                    '&spi2 {\n\tstatus = "disabled";\n};', "")
        self.assert_rejected("board override deleted (defence in depth)")

    def test_missing_status_rejected(self):
        # No status at all = enabled by DT default.
        self.mutate(self.fprint,
                    'goodix_fp: fingerprint {\n\t\tcompatible = '
                    '"mediatek,goodix-fp";\n\t\t/* No enroll, no probe: '
                    'see header. */\n\t\tstatus = "disabled";',
                    'goodix_fp: fingerprint {\n\t\tcompatible = '
                    '"mediatek,goodix-fp";')
        self.mutate(self.rodin,
                    '&goodix_fp {\n\tstatus = "disabled";\n};',
                    '&goodix_fp {\n};')
        self.assert_rejected("status removed everywhere")

    def test_uart_swap_rejected(self):
        # Fingerprint okay + uart0 disabled keeps a naive okay-count
        # at 1; the sole-okay-must-be-uart0 rule must catch it.
        self.append_rodin('\n&uart0 {\n\tstatus = "disabled";\n};\n'
                          '&spi2 {\n\tstatus = "okay";\n};\n')
        self.assert_rejected("uart0/fingerprint okay swap")

    # ---- duplicates ------------------------------------------------
    def test_duplicate_sensor_node_rejected(self):
        self.append_rodin(
            '\n/ {\n\tfp2: fingerprint2 {\n'
            '\t\tcompatible = "mediatek,goodix-fp";\n'
            '\t\tstatus = "disabled";\n\t};\n};\n')
        self.assert_rejected("second goodix-fp node, even disabled")

    def test_duplicate_spi_bus_rejected(self):
        self.append_rodin(
            '\n/ {\n\tsoc {\n\t\tspi@11012800 {\n'
            '\t\t\tcompatible = "mediatek,mt6899-spi";\n'
            '\t\t\treg = <0 0x11012800 0 0x100>;\n'
            '\t\t\tstatus = "disabled";\n\t\t};\n\t};\n};\n')
        self.assert_rejected("second spi@11012800 alias of spi2")

    def test_spi_child_sensor_rejected(self):
        self.append_rodin(
            '\n&spi2 {\n\tsensor@0 {\n'
            '\t\tcompatible = "goodix,goodix-fp";\n'
            '\t\treg = <0>;\n\t\tstatus = "disabled";\n\t};\n};\n')
        self.assert_rejected("sensor child under &spi2 duplicates &odm node")

    def test_fingerprint_include_deleted_rejected(self):
        self.mutate(self.rodin, '#include "mt6899-fingerprint.dtsi"\n', "")
        self.assert_rejected("fingerprint nodes deleted entirely")

    # ---- enroll / TEE / wiring -------------------------------------
    def test_enroll_token_rejected(self):
        self.append_rodin(
            '\n&xiaomi_fingerprint {\n\txiaomi,enroll-enable = <1>;\n};\n')
        self.assert_rejected("enroll property")

    def test_mitee_tee_node_rejected(self):
        self.append_rodin(
            '\n/ {\n\tmitee: mitee {\n'
            '\t\tcompatible = "mediatek,mitee";\n'
            '\t\tstatus = "disabled";\n\t};\n};\n')
        self.assert_rejected("mitee/TEE node before TEE lane")

    def test_supply_wiring_rejected(self):
        self.append_rodin(
            '\n&xiaomi_fingerprint {\n\tvfp-supply = <&spi2>;\n};\n')
        self.assert_rejected("regulator wiring before driver+TEE")

    def test_pinctrl_wiring_rejected(self):
        self.append_rodin(
            '\n&spi2 {\n\tpinctrl-names = "default";\n'
            '\tpinctrl-0 = <&spi2_fingerprint_pins>;\n};\n')
        self.assert_rejected("pinctrl wiring before driver+TEE")

    def test_delete_node_rejected(self):
        self.append_rodin("\n/delete-node/ &goodix_fp;\n")
        self.assert_rejected("/delete-node/ unmodelled")

    # ---- rule 6: TEE generic, override smuggling, drift ----------
    def test_generic_tee_and_ffa_nodes_rejected(self):
        for compat in ("mediatek,tee", "arm,ffa"):
            with self.subTest(compat=compat):
                self.setUp()
                self.append_rodin(
                    f'\n/ {{\n\ttee: tee {{\n\t\tcompatible = '
                    f'"{compat}";\n\t\tstatus = "disabled";\n'
                    '\t};\n};\n')
                self.assert_rejected(f"generic TEE node {compat}")

    def test_override_compatible_and_reg_smuggling_rejected(self):
        for prop in ('compatible = "mediatek,mt6899-spi", "arm,pl022";',
                     "reg = <0 0x11012000 0 0x100>;"):
            with self.subTest(prop=prop):
                self.setUp()
                self.append_rodin(f"\n&spi2 {{\n\t{prop}\n}};\n")
                self.assert_rejected(f"&spi2 override {prop}")

    def test_child_under_sensor_and_second_odm_child_rejected(self):
        self.append_rodin(
            '\n&xiaomi_fingerprint {\n\tsensor@0 {\n'
            '\t\tcompatible = "vendor,fp-sensor";\n\t\treg = <0>;\n'
            '\t\tstatus = "disabled";\n\t};\n};\n')
        self.assert_rejected("child under &xiaomi_fingerprint")
        self.setUp()
        self.append_rodin(
            '\n&odm {\n\tfp@1 {\n\t\tcompatible = "vendor,fp";\n'
            '\t\treg = <1>;\n\t\tstatus = "disabled";\n\t};\n};\n')
        self.assert_rejected("second innocuous sensor under &odm")

    def test_power_domain_dma_and_enrol_wiring_rejected(self):
        for frag in ("&xiaomi_fingerprint {\n\tpower-domains = <&spi2>;",
                     "&spi2 {\n\tdmas = <&spi2 0>;",
                     "&xiaomi_fingerprint {\n\txiaomi,enrol-enable = <1>;",
                     "&goodix_fp {\n\twakeup-source;"):
            with self.subTest(frag=frag):
                self.setUp()
                self.append_rodin(f"\n{frag}\n}};\n")
                self.assert_rejected(frag)

    def test_vendor_fact_drift_rejected(self):
        self.mutate(self.fprint, "interrupts = <GIC_SPI 754",
                    "interrupts = <GIC_SPI 753")
        self.assert_rejected("spi2 IRQ drift 754 -> 753 (touch IRQ)")
        self.setUp()
        self.mutate(self.fprint, "spi-max-frequency = <8000000>",
                    "spi-max-frequency = <24000000>")
        self.assert_rejected("xiaomi spi-max-frequency drift")

    def test_fingerprint_driver_and_config_rejected(self):
        drv = self.tmp / "drivers" / "input" / "fp.c"
        drv.parent.mkdir(parents=True, exist_ok=True)
        drv.write_text('static const struct of_device_id ids[] = {\n'
                       '\t{ .compatible = "xiaomi,xiaomi-fp" }, { } };\n')
        self.assert_rejected("fingerprint driver compatible in drivers/")
        self.setUp()
        cfg = self.tmp / "arch" / "arm64" / "configs" / "rodin_defconfig"
        cfg.write_text(cfg.read_text() + "CONFIG_FINGERPRINT_GOODIX=y\n")
        self.assert_rejected("CONFIG_FINGERPRINT_*=y")
        for sym in ("CONFIG_TEE=y", "CONFIG_OPTEE=m",
                    "CONFIG_ARM_FFA_TRANSPORT=y"):
            self.setUp()
            cfg = self.tmp / "arch" / "arm64" / "configs" / "rodin_defconfig"
            cfg.write_text(cfg.read_text() + sym + "\n")
            self.assert_rejected(f"{sym} arma TEE sem lane/OK")
        self.setUp()
        shutil.rmtree(self.tmp / "drivers")
        self.assert_rejected("drivers/ missing = unprovable, fail closed")

    def test_vendor_alias_sensor_driver_config_rejected(self):
        # Same sensor class under vendor/model or short names must
        # not slip past as an innocuous disabled node/driver/config.
        for compat in ("goodix,gf3626", "egistec,et713",
                       "silead,slfp", "xiaomi,fp"):
            with self.subTest(compat=compat):
                self.setUp()
                self.append_rodin(
                    f'\n/ {{\n\tsensor@0 {{\n\t\tcompatible = '
                    f'"{compat}";\n\t\tstatus = "disabled";'
                    '\n\t};\n};\n')
                self.assert_rejected(f"alias sensor {compat}")
        for name, text in (("fp.c", '{ .compatible = "goodix,gf3626" }'),
                           ("fp.rs", 'compatible = "egistec,et713"')):
            with self.subTest(driver=name):
                self.setUp()
                drv = self.tmp / "drivers" / "input" / name
                drv.parent.mkdir(parents=True, exist_ok=True)
                drv.write_text(text + "\n")
                self.assert_rejected(f"alias driver {name}")
        for sym in ("CONFIG_GOODIX_FP=y", "CONFIG_XIAOMI_FP=m",
                    "CONFIG_MITEE=y", "CONFIG_TEE_DRIVERS=y"):
            with self.subTest(sym=sym):
                self.setUp()
                cfg = (self.tmp / "arch" / "arm64" / "configs"
                       / "rodin_defconfig")
                cfg.write_text(cfg.read_text() + sym + "\n")
                self.assert_rejected(sym)

    def test_xiaomi_spi_tee_rejected(self):
        # Vendor xiaomi_spi_tee liga por spi_device_id sem
        # compatible e CONFIG_XIAOMI_SPI_TEE esconde TEE atras de
        # prefixo: ambos passavam no checker (HW=0, sem enroll).
        drv = self.tmp / "drivers" / "input" / "spi.c"
        drv.write_text('static const struct spi_device_id ids[] = '
                       '{ { "xiaomi_spi_tee", 0 }, { } };\n')
        self.assert_rejected("xiaomi_spi_tee spi_device_id driver")
        self.setUp()
        (self.tmp / "drivers" / "input"
         / "xiaomi_spi_tee.c").write_text("")
        self.assert_rejected("empty xiaomi_spi_tee.c filename")
        for sym in ("CONFIG_XIAOMI_SPI_TEE=y", "CONFIG_SPI_TEE=m",
                    "CONFIG_XIAOMI_SPI_TEE_DRV=y"):
            with self.subTest(sym=sym):
                self.setUp()
                cfg = (self.tmp / "arch" / "arm64" / "configs"
                       / "rodin_defconfig")
                cfg.write_text(cfg.read_text() + sym + "\n")
                self.assert_rejected(sym)
        self.setUp()
        self.append_rodin(
            '\n/ {\n\txiaomi_spi_tee: xiaomi_spi_tee@0 {\n'
            '\t\tcompatible = "xiaomi,spi_tee";\n\t\treg = <0>;\n'
            '\t\tstatus = "disabled";\n\t};\n};\n')
        self.assert_rejected("disabled xiaomi_spi_tee DT node")

    def test_skeleton_mutations_rejected(self):
        # D-FP: allowlist estreita -- skeleton adulterado/ausente ou
        # simbolo ligado = FAIL (fail-closed, HW0).
        self.skeleton.write_text(
            self.skeleton.read_text() + "\n\treturn 0;\n")
        self.assert_rejected("skeleton success return")
        self.setUp()
        self.skeleton.write_text(
            self.skeleton.read_text()
            + "\n\trequest_irq(8, h, 0, n, d);\n")
        self.assert_rejected("skeleton request_irq")
        # SPI async/netlink armam o barramento/ABI vendor (spi2
        # 8 MHz, netlink-event 29) mesmo sem spi_sync/write/read.
        for token in ("\tspi_async(spi, &msg);",
                      "\tnetlink_kernel_create(&init_net, 29, &cfg);",
                      "module_spi_driver(rodin_fp_spi_driver);"):
            self.setUp()
            self.skeleton.write_text(
                self.skeleton.read_text() + "\n" + token + "\n")
            self.assert_rejected(f"skeleton {token.strip()}")
        self.setUp()
        cfg = (self.tmp / "arch" / "arm64" / "configs"
               / "rodin-73-fingerprint.config")
        cfg.write_text("CONFIG_INPUT_RODIN_FINGERPRINT=y\n")
        self.assert_rejected("CONFIG_INPUT_RODIN_FINGERPRINT=y")
        self.setUp()
        self.skeleton.unlink()
        self.assert_rejected("skeleton missing")

    def test_alias_label_odm_and_override_exact_rejected(self):
        # Extra alias label: &evil override wiring/filho escapava
        # dos checks &xiaomi_fingerprint (provado antes do patch).
        self.mutate(self.fprint,
                    "xiaomi_fingerprint: xiaomi-fingerprint@0",
                    "evil: xiaomi_fingerprint: xiaomi-fingerprint@0")
        self.append_rodin(
            '\n&evil {\n\tvfp-supply = <&spi2>;\n'
            '\tthing@0 {\n\t\tcompatible = "vendor,thing";\n'
            '\t\treg = <0>;\n\t\tstatus = "disabled";\n'
            '\t};\n};\n')
        self.assert_rejected("alias label + &evil wiring/child")
        for old, new, why in (
                ('compatible = "simple-bus";',
                 'compatible = "vendor,evil-bus";\n\t\tranges;',
                 "odm compatible/ranges drift"),
                ("odm: odm {", "evil: odm: odm {",
                 "odm alias label")):
            self.setUp()
            self.mutate(self.fprint, old, new)
            self.assert_rejected(why)
        self.setUp()
        self.append_rodin('\n&odm {\n\tranges;\n};\n')
        self.assert_rejected("&odm override")
        self.setUp()
        self.append_rodin(
            '\n&spi2 {\n\tstatus = "disabled";\n};\n')
        self.assert_rejected("second board override, even disabled")
        self.setUp()
        self.mutate(self.rodin,
                    '&spi2 {\n\tstatus = "disabled";\n};',
                    '&spi2 {\n\tstatus = "disabled";\n'
                    '\tstatus = "disabled";\n};')
        self.assert_rejected("duplicate status in board override")

    def test_empty_and_missing_input_rejected(self):
        empty = self.tmp / "empty.dts"
        empty.write_text("")
        r = run_checker(empty)
        self.assertNotEqual(r.returncode, 0)
        r = run_checker(self.tmp / "does-not-exist.dts")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("FAIL", r.stdout)


if __name__ == "__main__":
    unittest.main()
